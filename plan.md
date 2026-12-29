# ProjectSmith AI → Enterprise Plan

## Decisions
- Frontend: Next.js (FluvoSoft design)
- Auth: Supabase Auth + Google provider + JWT
- Deploy: Everything Render
- Scope: Auth + secure API, rate limiting, profiles table

## Design tokens (from fluvosoft.com)
- BG `#0a0a0a`, text white, Poppins body, Instrument Serif headings
- Accent gradient `#ff6b3e → #fb923c`, teal `#2A9D9F`
- Sticky header, `border-white/10` sections, rounded-2xl cards, radial orange glow hero

---

## Tasks

### Phase G — Guardrails & harness (land first)
- [x] G1.1 Remove CLI path: delete `src/cli.py`, `src/agents/graph.py`, `src/agents/node/router.py`, root `main.py`, `pre-deploy.py` (only CLI consumes them; tests import neither)
- [x] G1.2 Strip token-streaming `print()` from `agents/node/{chat_node,planner,cost,edge_case,doc_node}.py` — keep chunk accumulation + return values (API behavior unchanged)
- [x] G1.3 Update docs after CLI removal: AGENTS.md two-graph section, README structure block
- [x] G2 Docstrings: file-level docstring on every module; single-line docstring on every class/function. Style references: `src/api/main.py`, `src/llms/config.py`. Deep pass on `src/chatbot/app.py` skipped (archived Phase 4) — header only
- [x] G3 No silent failures: empty `except: pass` → `logger.exception` + explicit return/raise (`supervisor/router.py:43`, `api/main.py:30`); `str(e)` out of HTTP 500s → generic detail + server log (`api/main.py:163,186,229`); `_safe_run` fault-tolerance pattern stays (documented design, not silent)
- [x] G4 No hardcoded: keep-alive URL → `SELF_URL` env (`api/main.py:29`, merges with T1.8); create `.env.example` with placeholder keys (never edit real `.env`)
- [x] G5 Git hygiene: expand `.gitignore` (`.venv/`, `.pytest_cache/`, `*.log`, `.scatc/`); delete `scatc/` scratch dir; commit `plan.md`; atomic conventional commits; `git status` clean before each commit
- [x] G6 Docker hygiene: add `.dockerignore` (`.git`, `.venv`, `tests`, `scatc`, `.env`); non-root `USER` in both Dockerfiles; fix `Dockerfile` `EXPOSE 7860` → `8501`; drop unused `GROQ_API_KEY` from frontend service; remove obsolete `version:` key
- [x] G7 Harness: add `ruff` to `requirements.txt` + CI step `ruff check src/` (approved exception to no-new-packages); pin requirements `package>=X,<Y` format
- [x] G8 Verify gate: `PYTHONPATH=src pytest` green · `ruff check src/` green · grep gates (no empty except, no `str(e)` in HTTPException, no hardcoded URL literals in `src/`) · `git status` clean

### Phase 0 — Dashboard setup (manual, user)
- [ ] T0.1 Google Cloud: OAuth client ID (Web). Origins: localhost:3000 + Render frontend URL. Redirect: `https://<ref>.supabase.co/auth/v1/callback`
- [ ] T0.2 Supabase: enable Google provider (paste Client ID/Secret)
- [ ] T0.3 Supabase: Auth URL config — Site URL + allowlist `/auth/callback`
- [x] T0.4 Supabase SQL: reversible migration for profiles table + RLS + `handle_new_user` trigger — single file with `up` + `down` statements (drop trigger → drop RLS → drop table) → `supabase/profiles_migration.sql`
- [ ] T0.5 Collect env: SUPABASE_URL, anon key, SUPABASE_JWT_SECRET

### Phase 1 — Backend hardening
- [x] T1.1 New `src/api/auth.py` — require_user dependency (get_claims / JWKS fallback HS256)
- [x] T1.2 Remove user_id from ChatRequest/PlanRequest/SaveRequest — derive from JWT sub
- [x] T1.3 `/memory/{user_id}` → `/memory` (token sub). Close IDOR
- [x] T1.4 CORS lockdown — FRONTEND_URL env, no `*`
- [x] T1.5 slowapi rate limiting — `/chat`,`/plan` 10/min per sub, global 60/min, in-memory
- [x] T1.6 Error handling — 500s generic detail + server log, no `str(e)`
- [x] T1.7 GET `/me` endpoint (profile from public.profiles)
- [x] T1.8 Keep-alive SELF_URL from env
- [x] T1.9 requirements.txt: +slowapi, +pyjwt
- [x] T1.10 Update `tests/integration/test_api_contract.py` — auth headers, mock claims
- [x] T1.11 New unit tests: auth dependency, rate limit, IDOR blocked

### Phase 2 — Next.js frontend (`frontend/`)
- [x] T2.1 Scaffold: Next.js 15 + TS + Tailwind + `@supabase/ssr`, `.nvmrc` (22)
- [x] T2.2 Design system: globals.css tokens, fonts (Poppins + Instrument Serif)
- [x] T2.3 Supabase client utils (browser + server), middleware session refresh
- [x] T2.4 `/login` — Continue with Google button (`signInWithOAuth`)
- [x] T2.5 `/auth/callback` route.ts — `exchangeCodeForSession`
- [x] T2.6 Protected `/app` — middleware redirect if no session
- [x] T2.7 Landing page `/` — hero, features, FAQ, footer (FluvoSoft style)
- [x] T2.8 Chat app shell — sidebar (threads, memory browser, New Project, logout)
- [x] T2.9 Chat pane — messages, plan trigger, 4-tab result view
- [x] T2.10 `/plan/stream` NDJSON client — real streaming
- [x] T2.11 API client with Bearer token; never send user_id
- [x] T2.12 PDF export — call `POST /plan/export`
- [x] T2.13 Backend: `POST /plan/export` endpoint (port generate_pdf)

### Phase 3 — Deploy (Render)
- [x] T3.1 `render.yaml` — api (docker) + frontend (node) services
- [x] T3.2 Frontend env: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `FAST_API`
- [x] T3.3 Api env: `GROQ_API_KEY`, `SUPABASE_*`, `FRONTEND_URL`, `SELF_URL`, `MODEL_NAME`, `TEMPERATURE`
- [ ] T3.4 Deploy both, update Supabase Site URL to live frontend
- [x] T3.5 CI: add frontend lint+build job to `ci.yml`
- [ ] T3.6 Smoke: Google login → chat → plan → verify user A cannot read user B memory

### Phase 4 — Cleanup + portfolio
- [x] T4.1 Archive `src/chatbot/` → `legacy/streamlit/`, remove from docker-compose
- [x] T4.2 Delete dead code: `src/core/`, `stm_crude.py` (root `main.py` + `pre-deploy.py` already deleted in G1.1)
- [x] T4.3 README rewrite — architecture, auth flow, deploy steps, fix false e2e claims
- [ ] T4.4 Screenshots of new UI for README

---

## Verify gates
- Phase G gate green (G8) before anything else
- `PYTHONPATH=src python -m pytest tests/ -v` → green
- `cd frontend && npm run build` → clean
- Live: login → chat → plan → memory isolation test

---
---

# Plan 2 — Planning Quality Overhaul

Product promise: turn startup idea into validated plan — stress-test assumptions, phases, costs, edge cases, downloadable PRD. Edge cases + plan must be very good.

## Decisions
- Search: ~~Brave Search API (free 2k/mo)~~ → **Tavily Search API** (Phase S: Brave killed free tier Feb 2026 — $5/mo credit + card required; Tavily = 1k credits/mo no card + keyless fallback)
- Pipeline: **Hybrid sequential** — Planner first → Cost+EdgeCase parallel (see real plan) → Doc
- Quality: **Prompts + output contracts + bugfixes** (no Critic agent)
- New feature: **Live streaming progress** (wire existing unused `/plan/stream`)

---

## Phase A — Bugfixes (land first)
- [x] A1 DocAgent parser: pass structured dict through supervisor state; kill line-prefix parsing + `[:500]` truncation — `sub_agents/doc_agent.py`, `supervisor/supervisor.py`, `supervisor_state.py`, `node/doc_node.py`
- [x] A2 Router LLM fallback: `llm.generate()` returns generator → `next(...)`; align triggers (`go`, `build it`, `plan this`, `start planning`) — `supervisor/router.py`
- [x] A3 Remove `time.sleep(5)` from cost/edge/doc nodes — `node/cost.py:14`, `edge_case.py:14`, `doc_node.py:13`
- [x] A4 Therapy leftovers → startup-advisor framing — `ltm_manager.py:43,95`
- [x] A5 Chat LTM injection: load real LTM, not user message — `chat_agent.py:23`, `model.py:154`

## Phase B — Hybrid sequential pipeline
- [x] B1 `SupervisorState` gains `planner_output: str`
- [x] B2 `route_from_supervisor`: planner node first → `route_after_planner` → fan-out Send(cost), Send(edge) → doc
- [x] B3 Cost/Edge prompts receive real plan as `Plan:` input (not truncated conversation)
- [x] B4 Fault tolerance: planner fails → cost/edge fall back to raw idea; doc degrades gracefully

## Phase C — Brave Search + honest failures (superseded by Phase S — Brave free tier killed Feb 2026)
- [x] C1 Rewrite `src/agents/tools/web_search.py` → Brave API (`X-Subscription-Token: BRAVE_API_KEY`), 8s timeout, max 2 results
- [x] C2 Env `BRAVE_API_KEY` optional — missing → `{"ok": false, "reason": "not_configured"}`
- [x] C3 Query builder: short idea title only (~120 chars), never full transcript
- [x] C4 `search_pricing(idea)` → `pricing {idea} cost 2026`; wire `search_competitors` into edge/market context (currently dead)
- [x] C5 Prompts rule: empty results → tag all numbers `[estimate]`, never invent precise prices
- [x] C6 requirements: `-duckduckgo-search -ddgs`; add `.env.example` with `BRAVE_API_KEY`

## Phase D — Prompt rewrites + output contracts (`src/llms/prompts.py`)
- [x] D1 **Planner** (~600w): sections `## Assumptions` (statement | risk | validation) · `## Phases` (3-5: goal, deliverables, deps, timeline, success metric) · `## Scope` in/out · `## First 5 steps`
- [x] D2 **Cost**: `## One-time` / `## Monthly` / `## Free-tier path` / `## Total (3 months)` — every line tagged `[search]` or `[estimate]`; delete hardcoded example prices (`prompts.py:144-145`); arithmetic must add up
- [x] D3 **Edge cases** (~450w): each risk = `Severity × Likelihood` + what/impact/mitigation/trigger signal; MUST cover ≥1 of: technical · adoption · cost blowout · legal · abuse/security · platform risk; **minimum 6 risks**; no filler
- [x] D4 **Doc/PRD**: real 9-section PRD (Summary, Problem, Assumptions, Requirements, Phases, Cost, Risks, Non-goals, Open questions) — not 280-word brief
- [x] D5 Fix "FULL CONVERSATION LOG" lie in all 4 prompts → "conversation or single idea"
- [x] D6 Validation gate: required headers present, else one retry with missing-headers message; `success=True` only if pass

## Phase E — Live streaming progress
- [x] E1 `plan_stream` emits status events: `{"node", "status": "started"|"done", "data"}` — `api/main.py`
- [x] E2 Supervisor progress callbacks on each node start/end
- [x] E3 Streamlit: replace fake char-typing (`app.py:509-514`) with real NDJSON reader + per-agent status chips
- [x] E4 Keep blocking `/plan` as fallback

## Phase F — Tests + cleanup
- [x] F1 Unit: query builder (no transcript leak), Brave client mock, header gate, router triggers
- [x] F2 Integration: hybrid pipeline mocked — cost receives planner_output; DocAgent gets full plan
- [x] F3 Fix `MemoryAgent` signature bug (`memory_agent.py:24`) or delete dead code
- [x] F4 Dead code sweep: unused `web_search()` fn, unused router paths

---

## Execution order
```
A → B → C → D → E → F   (each phase independently committable)
```

## Verify gates (Plan 2)
- `PYTHONPATH=src python -m pytest tests/ -v` → green after each phase
- Live plan: ≥6 edge cases with severity, 3-5 phases with metrics, costs tagged, PRD has 9 sections
- Search failure: simulate no API key → output says `[estimate]`, no fabricated precise prices

## Env needed
- `TAVILY_API_KEY` → https://www.tavily.com/ (1,000 free credits/mo, no card; empty = keyless mode)

## Out of scope
Critic agent, source-citations UI, auth/frontend work (Plan 1 above).

---
---

# Plan 3 — Agent Eval (session 2026-12-26, resume point)

Goal: measure 4 score families — Task Success/Pass@1, Tool/Routing accuracy, Trajectory/token efficiency, Hallucination/guardrails. Judge = manual script, never CI (decision 1a).

## Done this session (uncommitted — 14 modified + 4 new files)
- [x] Bench diagnosis: doc agent = 73% of p50 (med 33.9s); cost/edge med 2-3s; graph overhead ≈0; latency variance = Groq congestion (same call 3.4s→31.9s)
- [x] `REASONING_EFFORT=low` default (`src/llms/config.py`, `src/llms/model.py`) — measured ~25% faster/call; wired `.env.example`, compose, render, README, AGENTS
- [x] Fallback tests: edge-fail→PRD, all-fail→PRD (real DocAgent), partial-context DocAgent; bench `fallback_recovery_rate` → `null` when 0 partials
- [x] `src/llms/usage.py` — token usage registry + `UsageRecorder(BaseCallbackHandler)`; streaming fallback chain llm_output → response_metadata → usage_metadata (live-verified: 898 tokens)
- [x] `scripts/agent_eval.py` — pass@1 (no retry), routing eval (7 triggers + 10 chat + 3 chat_bad labels via `\bplan\b` rule), Brave tool probes (monkeypatched), tokens, judge (4 dims × 0-5, ≥16/20 usable, 1 JSON retry, skip on structure_fail), rate-limit abort (all-agents-fail heuristic)
- [x] Tests: `tests/test_usage.py`, `tests/unit/test_agent_eval.py` — suite 150 green, `ruff check src/ scripts/` green
- [x] Docs: architecture.md agent_eval row, contribution.md bullet, AGENTS.md testing note
- [x] Partial live data: routing deterministic=1.0, fallback=0.9231 (12/13)

## Phase S — Search swap Brave → Tavily (2026-12-27)
Brave killed free tier Feb 2026 (was 2k/mo → $5/mo credit + credit card required). Tavily: 1,000 free credits/mo, no card, plus keyless mode fallback.
- [x] S1 `src/agents/tools/web_search.py` → `tavily_search` (POST api.tavily.com/search, Bearer or keyless header, results[].content → snippet); public API unchanged (`search_pricing`/`search_competitors`/`format_search`)
- [x] S2 `src/llms/config.py`: `BRAVE_*` → `TAVILY_API_KEY`/`TAVILY_API_URL`
- [x] S3 `.env.example` Tavily placeholders; `.env` gets real key (user-provided)
- [x] S4 `tests/unit/test_web_search.py` → Tavily mocks (httpx.post, keyless/Bearer header tests)
- [x] S5 docker-compose + render.yaml TAVILY passthrough (Brave was never passed into Docker)
- [x] S6 Docs: plan.md decisions, README ×5, contribution, architecture, frontend FAQ, agent_eval docstring
- [x] S7 Gates: pytest green, `ruff check src/ scripts/` green

## Phase G-gemini — LLM provider switch (2026-12-27)
Groq free tier = 100 req/day blocked full runs. Google AI Studio free tier used for eval; prod default stays `groq`.
- [x] G1 `requirements.txt` +`langchain-google-genai>=4,<5`
- [x] G2 `src/llms/config.py`: `LLM_PROVIDER` (default `groq`), `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-3.5-flash`)
- [x] G3 `src/llms/model.py` `_build_llm()` provider branch — groq path unchanged; google: `thinking_budget=0` **skipped for lite models** (400 invalid argument on thinkingConfig)
- [x] G4 `scripts/agent_eval.py` `--llm-provider {groq,google}` (sets env before llms imports) + judge branch + flags record provider/model
- [x] G5 Tests: provider-branch + lite-skip + `_content_to_text` — suite 158 green
- [x] G6 `.env.example` / compose / render passthrough
- [x] G7 Fix: Gemini `content` = list[dict] blocks → judge `_content_to_text` normalize (first full run: all 20 judge rows `TypeError`)
- [x] G8 Commits: `5b80eb2` (switch), `bac5281` (fixes)

### Quota findings (live, 2026-12-27)
- `gemini-3.5-flash` / `3.6-flash`: free tier **20 req/day** — exhausted, billed under `gemini-3.6-flash` bucket; retry 19h
- Lite models (`3.5-flash-lite`, `3.1-flash-lite`, `flash-lite-latest`): **separate bucket**, full 25-scenario run + judges fit with no abort
- `thinkingConfig` → 400 on lite; omit `thinking_budget` when model contains `lite`

## FINAL RESULTS — agent eval (2026-12-27, run 3)
> Full write-up (scores, per-agent stats, hallucination detail, improvement backlog): **`eval_.md`**
```bash
GEMINI_MODEL=gemini-3.5-flash-lite PYTHONPATH=src python scripts/agent_eval.py \
  --limit 25 --cooldown 30 --llm-provider google
# ~30 min, no abort, judge_error_rows=0
```
| metric | value |
|---|---|
| `pass_at_1_structure` | **0.76** (19/25) |
| `pass_at_1_usable` | **0.76** (19/19 judged rows all ≥16/20) |
| `hallucination_rate` | **0.4211** (8/19 runs w/ unsupported claims; mean 0.63/run) |
| `section_mean_totals` (/20) | plan **20.0** · cost **19.58** · edges **19.84** · prd **19.95** |
| routing | deterministic **1.0** · fallback **0.9231** (12/13) |
| `tool_success_rate` | **1.0** (50/50 Tavily calls) |
| `tokens_per_run_mean` | 9465.9 |
| `wall_p50_ms` / `wall_p95_ms` | 15093 / 19230 |
| flags | `llm_provider=google`, `model=gemini-3.5-flash-lite`, `aborted_rate_limit=false`, `judge_rate_limited=false` |

Reads: `bench_results/agent_eval_summary.json` + `agent_eval.jsonl` (gitignored). Structure fails = 6/25 first-attempt; every structure-pass row judged usable — pipeline quality good, hallucination (mostly unsourced pricing/market claims) = main gap.

## ~~BLOCKER~~ resolved
- Groq 100 RPD → bypassed via `--llm-provider google`; Gemini flash 20 RPD → lite bucket holds full run.

## Re-run commands
```bash
# full (fresh day or lite quota intact)
GEMINI_MODEL=gemini-3.5-flash-lite PYTHONPATH=src python scripts/agent_eval.py --limit 25 --cooldown 30 --llm-provider google
# same-day re-run (routing already scored)
GEMINI_MODEL=gemini-3.5-flash-lite PYTHONPATH=src python scripts/agent_eval.py --limit 25 --cooldown 30 --llm-provider google --skip-routing
PYTHONPATH=src python -m pytest tests/ -q    # 169
ruff check src/ scripts/
```

## Phase P1 — eval hardening (2026-12-27, `a0bd71e`)
- [x] P1.2 `_safe_run` one retry on empty/error output or exception; `SubAgentResult.attempts`; eval splits `pass_at_1_structure` (pure first attempt) vs `pass_at_1_retried` (eventual) — no masking
- [x] P1.1 tool probes capture Tavily snippets → `_evidence_from_calls` → judge `Live web-search evidence` block (`[search]` facts verified, not auto-flagged)
- [x] Tests: retry recovery/attempts, evidence builder, judge prompt injection — suite 169 green
- [x] Live validation: retry fired (`[cost] attempt 1 failed — retrying once`), `first_attempt=` logged
- [x] Full P1 re-run completed **2026-12-29 (run 5)**: `pass_at_1_retried` **0.92**, `pass_at_1_structure` **0.44** (honest; Gemini 503 storms — retry absorbed all), `hallucination_rate` **0.1304** (was 0.4211), usable 0.92, tool 1.0, judge_error 0, no abort → `eval_.md` §1/§2/§7. Plan 3 eval goal: **done**.

## Caveats
- `TAVILY_API_KEY` in `.env` → real `tool_success_rate` (empty → keyless mode, still real; rate-limit shows as `http_error`)
- Judge only runs on structure_pass rows; `judge_error` rows excluded from usable + hallucination denominators
- Judge + pipeline on **lite** model — quality numbers reflect `gemini-3.5-flash-lite`, not Groq gpt-oss-120b; provider/model recorded in `flags`
- `.env` untouched by agents (REASONING_EFFORT absent → code default `low` applies for groq runs)
