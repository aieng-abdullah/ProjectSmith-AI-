# Architecture

ProjectSmith AI is a single-service agent app: a FastAPI backend runs one LangGraph supervisor graph, a Next.js frontend talks to it over authenticated HTTP, and Supabase provides auth plus long-term memory.

```
Browser (Next.js)
   │  Supabase session cookie / access token
   │  POST /chat, /chat/stream, /plan, /plan/stream, /memory, ...
   ▼
FastAPI (src/api)
   │  require_user → JWT sub
   ▼
Supervisor graph (src/agents/supervisor)
   ├─ intent router (deterministic triggers, else LLM classify)
   ├─ chat path ──────────────► ChatAgent → chat_node → Groq
   └─ plan path ──────────────► PlannerAgent
                                 ├─ parallel: CostAgent + EdgeCaseAgent
                                 └─ DocAgent (PRD)
   ▼
Memory: STM (Postgres checkpointer) + LTM (Supabase Postgres)
LLM:    Groq via LangChain ChatGroq
```

## Layers

| Layer | Path | Owns |
|-------|------|------|
| HTTP | `src/api/` | Routes, auth deps, CORS, rate limits, PDF export |
| Graph | `src/agents/` | Supervisor, router, sub-agents, node prompts wiring |
| LLM | `src/llms/` | Settings, model wrapper, prompts |
| Memory | `src/memory/` | STM checkpointer, Supabase LTM |
| UI | `frontend/` | Next.js App Router, Supabase SSR, chat shell |
| Archived UI | `legacy/streamlit/` | Old Streamlit app — do not extend |

Rules:

- No cross-layer imports downward (`agents/` must not import `api/`).
- New config goes in `src/llms/config.py` with a placeholder in `.env.example`.
- Shared types (`AgentState`, `SupervisorState`, `SubAgentResult`) live in `src/agents/` — grep the repo before changing them.

## Supervisor graph

Entry: `src/agents/supervisor/supervisor.py` — compiled `StateGraph(SupervisorState)` with STM checkpointer.

```
supervisor (classify intent)
   ├─ intent == "plan"  → planner → [cost ∥ edge_case] → doc → END
   └─ intent == other   → chat → END
```

- **Router** (`src/agents/supervisor/router.py`): exact phrase triggers (`plan it`, `build it`, `go`, …) skip the LLM. Unknown text is classified `plan` or `validate`; failure defaults to `validate` (chat mode).
- **Streaming**: planning nodes are wrapped with `_with_progress`, which emits `{"node","status":"started"|"done","data"}` via LangGraph `get_stream_writer` (`stream_mode="custom"` → NDJSON).
- **Chat streaming**: `chat_node` emits `{"node":"chat","status":"delta","data":{"text": token}}` per LLM chunk; `/chat/stream` appends a final `done` event with the full text.
- **Fault tolerance**: every sub-agent inherits `BaseSubAgent` and returns `SubAgentResult(success: bool)` from `_safe_run`. One failed parallel agent does not 500 the API — `DocAgent` still builds a PRD from whatever arrived.

## State types

| Type | File | Role |
|------|------|------|
| `SupervisorState` | `src/agents/supervisor_state.py` | Graph state: `idea`, `intent`, per-agent `SubAgentResult` slots, `plan`/`cost`/`edges`/`prd` |
| `AgentState` | `src/agents/state.py` | Node-level: `messages`, `user_input`, `ready_to_plan`, plan fields |
| `SubAgentResult` | `src/agents/supervisor_state.py` | `{agent_name, output, success, error, latency_ms}` — used by all sub-agents |

`success` = non-empty output and no exception (runtime header validators were removed; structure is checked offline by DeepEval fixtures in `tests/eval/`). `latency_ms` is filled by `BaseSubAgent._safe_run` for the `/plan` `agents` scorecard.

## HTTP surface

All data endpoints require `Authorization: Bearer <Supabase access token>`. Identity is the JWT `sub` (`require_user` in `src/api/auth.py`).

| Method | Path | Behavior |
|--------|------|----------|
| GET | `/` | Health |
| POST | `/chat` | Blocking chat → `{"response"}` |
| POST | `/chat/stream` | NDJSON token deltas + final `done` |
| POST | `/plan` | Blocking 4-section plan + `agents` scorecard + `timing` |
| POST | `/plan/stream` | NDJSON per-node progress events |
| POST | `/plan/export` | PDF download |
| GET/POST | `/memory`, `/memory/save` | LTM read/write for JWT sub only |
| GET | `/me` | JWT sub + optional profile row |

Rate limits (slowapi): default `60/minute` per key (JWT sub, else IP); chat/plan/export endpoints `10/minute`. Over-limit returns **429**, never 500.

## Memory

- **STM** (`src/memory/stm.py`): LangGraph `MemorySaver` backed by `POSTGRES_URL`. Lost on restart unless Postgres persists volume.
- **LTM** (`src/memory/ltm.py`): Supabase Postgres via service key. Missing `SUPABASE_URL`/`SUPABASE_KEY` → client disabled, logs warning, empty memories (no crash). `init_ltm()` runs in API lifespan.
- Per-turn LTM is loaded in `make_config()` and injected as `configurable.ltm_context`. Chat does **not** put user text into the LTM context field — that is reserved for stored memories.

## Frontend

- App Router under `frontend/src/app/`: `/` landing, `/login`, `/app` (chat shell), `/auth/callback`.
- `middleware.ts` uses `@supabase/ssr` `getUser()`; unauthenticated `/app` → `/login`, authenticated `/login` → `/app`.
- `lib/api.ts` and `lib/stream.ts` attach `session.access_token` as Bearer. Stream readers parse NDJSON lines.
- Chat path: optimistic empty assistant bubble → `streamChat` deltas update it → on stream failure falls back to blocking `/chat`.
- Local thread history: `localStorage` key `ps_threads_<email>` (not server-persisted).

## LLM

- `src/llms/model.py` — `LLMService(prompt_type, streaming)` builds `ChatGroq | prompt | StrOutputParser`.
- `generate()` yields tokens; on failure logs and yields `[Error: Model response interrupted.]` (never raises into the graph).
- Default model `openai/gpt-oss-120b` (`.env.example`). The Groq key must have access to whatever `MODEL_NAME` is set — unavailable IDs return 404 from Groq.
- Prompts live in `src/llms/prompts.py`.

## Config

Loaded once in `src/llms/config.py` (`Settings.load()`). Values are `.strip()`ed (Windows CRLF `.env` safe). `SUPABASE_URL` also rstrips `/`.

Required in production: `GROQ_API_KEY`, `POSTGRES_URL`, `SUPABASE_URL`, `SUPABASE_KEY`, `FRONTEND_URL`, `SELF_URL`, `FAST_API` (frontend), `NEXT_PUBLIC_SUPABASE_*` (frontend).

See `.env.example` for the full list — never commit `.env`.

## Deploy topology

- **Local**: `docker-compose` → `postgres` + `backend`; frontend via `npm run dev` (`:3000`), API `:8000`.
- **Render** (`render.yaml`): API Docker (`Dockerfile.api`, non-root `appuser`, honors `$PORT`) + frontend Node. Secrets set in dashboard (`sync: false`).
- Keep-alive task pings `SELF_URL` every 10 minutes so free-tier does not sleep mid-request.
- CI (`.github/workflows/ci.yml`): `ruff check src/`, pytest with Postgres service + `PYTHONPATH=src`; frontend `npm ci && npm run lint && npm run build`.

## Testing

| Suite | Location | Notes |
|-------|----------|-------|
| Unit | `tests/unit/` | Mocked LLM/agents, no network; includes `test_security.py` |
| Integration | `tests/integration/test_api_contract.py` | Real graph wiring, auth dependency overridden to `test-user` |
| Eval | `tests/eval/` | DeepEval **stock** `PatternMatchMetric` + `fixtures.json` only — offline, no Groq, no custom metrics |
| Bench | `scripts/bench_langsmith.py` | Manual one-shot: completion + p50/p95 latency → `bench_results/` (gitignored); optional LangSmith upload |
| Agent eval | `scripts/agent_eval.py` | Manual: pass@1 (structure + judge ≥16/20), routing accuracy, Tavily tool success, tokens/reasoning share, hallucination rate → `bench_results/agent_eval_*` (gitignored). `--llm-provider google` runs judge + pipeline on Gemini free tier; never in CI |
| Root | `tests/test_*.py` | config, model, prompts |

Always: `PYTHONPATH=src python -m pytest tests/ -v`. Coverage target 80% on `agents/`. There is no e2e suite — OAuth + live LLM must be smoke-tested manually after deploy. No LLM-as-judge in CI eval. `/plan` returns `timing` (`total_ms`, `parallel_ms`, `sequential_est_ms`, `overhead_ms`); `/chat/stream` `done` event may include `ttft_ms`.

### Latest live bench (2026-12-26, 10 scenarios + 1 aborted retry)

| Metric | Value |
|--------|-------|
| completion_rate | 1.0 (10/10 structure-complete) |
| p50 total | 46.5 s |
| p95 total | 52.8 s |
| mean parallel speedup (cost∥edge) | 25.5 % |
| partial_fail | 0 → `fallback_recovery_rate` = `null` (untested by this run) |

Interpretation:

- **doc agent dominates** — median 33.9 s ≈ 73 % of p50; planner ~2.7 s, cost/edge med 2–3 s. Serial chain is planner → max(cost, edge) → doc; graph overhead ≈ 0.
- **Speedup metric only covers the cost∥edge slice** (~6 s of ~46 s) — bounded at ~50 % by construction; 25.5 % means cost/edge latencies are unequal (one ~3× the other).
- **Latency variance is Groq free-tier congestion**, not app code: identical live calls measured 3.4 s and 31.9 s back-to-back. Cost/edge 4–6× spikes come from the same source.
- **`REASONING_EFFORT=low`** (added after this run, now default) measured ~25 % faster per LLM call vs Groq's default reasoning — re-run bench to refresh these numbers.

## Related docs

- [security.md](./security.md) — auth, tenancy, secrets, limits
- [contribution.md](./contribution.md) — branch, commit, test, PR rules
- `AGENTS.md` — agent-facing quick commands and guardrails
- `plan.md` — historical decision log and remaining tasks
