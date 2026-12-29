# AGENTS.md — ProjectSmith AI

## Quick commands

```bash
# Run tests (always set PYTHONPATH)
PYTHONPATH=src python -m pytest tests/ -v

# Run only unit tests
PYTHONPATH=src python -m pytest tests/unit/ -v

# Run only integration tests
PYTHONPATH=src python -m pytest tests/integration/ -v

# Run locally without Docker (two terminals, from repo root)
cd src && uvicorn api.main:app --reload --port 8000
cd frontend && npm run dev

# Docker (backend + postgres; frontend runs via npm)
docker-compose up --build
```

## Engineering guardrails

### Code
- **Reuse first**: search existing utils/helpers/patterns before writing new ones. Match local idioms. Docstring style: file-level module docstring, one-line docstring on every class/function (references: `src/api/main.py`, `src/llms/config.py`).
- **No new packages** unless explicitly approved. Stick to `requirements.txt` (pinned `>=X,<Y`). `ruff` is enforced via CI.
- **No silent failures**: never empty `except`/`pass` or silent fallback — `logger.exception` + explicit return/raise. `str(e)` never reaches API responses (generic 500 detail + server log).
- **No hardcoded URLs/paths/secrets** in `src/`. Env vars only. New vars get placeholder keys in `.env.example` — never edit real `.env`.
- **Layer ownership**: `agents/` = graph logic, `api/` = HTTP, `memory/` = persistence, `llms/` = prompts/model, `frontend/` = Next.js UI, `legacy/streamlit/` = archived UI (untouched). No cross-layer imports downward.
- **Check downstream impact**: before changing shared types (`AgentState`, `SupervisorState`, `SubAgentResult`) or schemas, grep the whole repo for references.
- **Small surgical changes**: single responsibility, no refactors beyond task scope, no debug prints left behind.
- **Docs in sync**: update README/docstrings when behavior or config changes.

### Git
- Work on feature branches; never force-push or `reset --hard` shared history.
- Atomic conventional commits (`feat:`, `fix:`, `chore:`) explaining **why**, not just what.
- Never stage build artifacts or secrets (`.env`, `__pycache__/`, `.venv/`, `.pytest_cache/`, scratch dirs). Check `git status` before finishing.

### Dependencies & config
- Never hand-edit lockfiles; respect pinned runtime versions.
- New config vars → placeholder in `.env.example`, real `.env` untouched.
- DB schema changes → reversible migration (up + down), not ad-hoc edits.

### Testing
- New behavior/bug fix → matching unit or integration test in existing layout. Never delete assertions, skip tests, or mock away broken logic to get green.
- Workspace clean at end: no untracked junk, no running dev servers.

### Docker
- New build contexts need `.dockerignore`. Non-root `USER`. No secrets in compose beyond `${VAR}` passthrough.

## Architecture — one LangGraph supervisor graph

Single state machine: **supervisor + parallel fan-out**.

| Graph | Entry point | State type | Used by |
|-------|-------------|------------|---------|
| Supervisor + parallel fan-out | `src/agents/supervisor/supervisor.py` | `SupervisorState` | API (`src/api/main.py`) |

(The old sequential graph + `src/cli.py` were removed in plan.md G1.1.)

- **API path**: `api/main.py` → `supervisor.py` → `PlannerAgent` first → parallel `CostAgent` + `EdgeCaseAgent` (both see the real plan) → `DocAgent`
- Supervisor router (`src/agents/supervisor/router.py`) handles plan triggers.
- All data endpoints require `Authorization: Bearer <supabase JWT>`; identity comes from the token `sub` (`src/api/auth.py`).
- `agents/node/{chat_node,planner,cost,edge_case,doc_node}.py` **stay** — sub-agents import them.

## PYTHONPATH is mandatory

All imports assume `src/` as the root. Every test run and the CI pipeline must set `PYTHONPATH=src`. Without it, imports like `from agents.supervisor.supervisor import supervisor` will fail.

## Two state TypedDicts

- `AgentState` (`src/agents/state.py`): has `ready_to_plan`, `plan`, `cost`, `edges`, `prd`
- `SupervisorState` (`src/agents/supervisor_state.py`): has `idea`, `context`, `intent`, `planner_result`, `cost_result`, etc.

`SubAgentResult` is defined in `supervisor_state.py` — used by all sub-agents.

## Sub-agents and fault tolerance

Every sub-agent inherits from `BaseSubAgent` (`src/agents/sub_agents/base.py`) and wraps output in `SubAgentResult(success: bool)`. The `_safe_run` method catches all exceptions. If one parallel agent fails, `DocAgent` still generates a PRD from whatever arrived. The API never returns 500 on sub-agent failure.

## Plan trigger

Known triggers: `plan it`, `plan this`, `build it`, `let's plan`, `lets plan`, `go`, `start planning`.

Deterministic routing skips the LLM for these exact phrases. Unknown messages fall back to LLM classification, defaulting to `validate` (chat mode).

## Memory system

- **STM** (`src/memory/stm.py`): In-memory `MemorySaver` — lost on restart. Not persisted.
- **LTM** (`src/memory/ltm.py`): Supabase PostgreSQL. Gracefully degrades if `SUPABASE_URL`/`SUPABASE_KEY` are missing — no crash, just empty memories.
- `init_ltm()` must be called at startup (API lifespan does this).

## Environment variables

Required (from `.env` or environment):
- `GROQ_API_KEY` — Groq API for LLM
- `POSTGRES_URL` — local Postgres for STM (Docker Compose provides this)
- `SUPABASE_URL`, `SUPABASE_KEY` — for LTM (optional for local dev)

Optional with defaults:
- `MODEL_NAME` → `openai/gpt-oss-120b`
- `TEMPERATURE` → `0.7`
- `REASONING_EFFORT` → `low` (gpt-oss reasoning; `""` = Groq default; `low` ~25% faster)
- `LLM_TIMEOUT_S` → `60` (per-request LLM timeout, seconds)
- `LLM_MAX_TOKENS` → `8192` (output cap per LLM call)
- `USER_DAILY_TOKEN_BUDGET` → `500000` (per-user tokens/day, UTC; over → 429)
- `FAST_API` → `http://localhost:8000`
- `SELF_URL` → `http://localhost:8000` (keep-alive ping target)
- `SUPABASE_JWT_SECRET` → `""` (HS256 auth; empty → JWKS via `SUPABASE_URL`)
- `FRONTEND_URL` → `http://localhost:3000` (CORS allowlist, comma-separated ok)
- `TAVILY_API_KEY` → `""` (web search; empty = Tavily keyless mode, still works)
- `TAVILY_API_URL` → `https://api.tavily.com/search`
- `LLM_PROVIDER` → `groq` (`google` = Google AI Studio free tier, agent eval runs)
- `GEMINI_API_KEY` → `""` (required only when `LLM_PROVIDER=google`)
- `GEMINI_MODEL` → `gemini-3.5-flash` (eval on free tier: `gemini-3.5-flash-lite` — flash RPD=20, lite bucket fits full run)

All vars are documented in `.env.example` — copy it, fill values, never commit `.env`.

## Testing notes

- **Unit tests**: Mocked LLM, no DB or network calls. Fast. Security regression suite lives in `tests/unit/test_security.py`.
- **Integration tests**: Mocked LLM, real graph execution. Tests API contracts.
- **Eval tests**: `tests/eval/` — DeepEval **stock** `PatternMatchMetric` only over `fixtures.json` (~100 scenarios). No custom `BaseMetric`. Never call Groq from eval; no LLM-as-judge in CI. Threshold 1.0 (sanity, chat style, plan/cost/edge/PRD structure).
- **Live bench** (manual): `PYTHONPATH=src python scripts/bench_langsmith.py` — completion %, p50/p95, parallel speedup → `bench_results/` (gitignored). Not run in CI. Optional `LANGSMITH_API_KEY`.
- **Agent eval** (manual): `PYTHONPATH=src python scripts/agent_eval.py --limit 10` — first-attempt pass@1 (structure + judge ≥16/20), routing accuracy, tool success, tokens, hallucination rate → `bench_results/agent_eval_*` (gitignored). LLM judge never in CI. Flags: `--no-judge`, `--skip-routing`, `--cooldown`, `--llm-provider google` (Google AI Studio free tier; lite models only hold full-run quota). Latest results recorded in `plan.md` (Plan 3) and `eval_.md`.
- **No e2e test directory.** E2E requires real LLM + real Supabase + Google OAuth; smoke it manually after deploy.
- CI (`.github/workflows/ci.yml`) runs with `PYTHONPATH: src`, a Postgres service container, and a PR-diff secret scan (Groq/JWT/private keys).
- Coverage target: 80% across `agents/` module.
- The `conftest.py` adds `src/` to `sys.path` as a fallback, but `PYTHONPATH=src` is the correct approach.

## Dead code

Runtime output validators (`src/llms/validate.py`: header/risk gates + one retry) removed — structure checks live in `tests/eval/` DeepEval stock metrics. Custom eval `metrics.py` removed — stock `PatternMatchMetric` only. `success` on `SubAgentResult` = non-empty output, no exception.

## Docker details

- `Dockerfile.api` — FastAPI backend, respects `$PORT` env var, defaults to 8000, non-root `appuser`
- `legacy/streamlit/Dockerfile` — archived Streamlit image, not built by compose
- Docker Compose runs two services: `postgres`, `backend`
- The API keep-alive pings `SELF_URL` env to prevent Render free-tier sleeping
- Deploy blueprint: `render.yaml` (api Docker + frontend Node)

## CI / PR conventions

- CI triggers on push/PR to `main` or `develop`
- Conventional commits: `feat:`, `fix:`, etc.
- Linting: `ruff` — `ruff check src/` runs in CI (fails build on findings).
- Frontend: `npm run lint` + `npm run build` run in CI (`frontend` job, Node 22).
