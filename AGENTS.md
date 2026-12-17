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
cd src && python -m streamlit run chatbot/app.py

# Docker (recommended)
docker-compose up --build
```

## Engineering guardrails

### Code
- **Reuse first**: search existing utils/helpers/patterns before writing new ones. Match local idioms. Docstring style: file-level module docstring, one-line docstring on every class/function (references: `src/api/main.py`, `src/llms/config.py`).
- **No new packages** unless explicitly approved. Stick to `requirements.txt` (pinned `>=X,<Y`). `ruff` is enforced via CI.
- **No silent failures**: never empty `except`/`pass` or silent fallback — `logger.exception` + explicit return/raise. `str(e)` never reaches API responses (generic 500 detail + server log).
- **No hardcoded URLs/paths/secrets** in `src/`. Env vars only. New vars get placeholder keys in `.env.example` — never edit real `.env`.
- **Layer ownership**: `agents/` = graph logic, `api/` = HTTP, `memory/` = persistence, `llms/` = prompts/model, `chatbot/` = Streamlit UI (legacy). No cross-layer imports downward.
- **Check downstream impact**: before changing shared types (`AgentState`, `SupervisorState`, `SubAgentResult`) or schemas, grep the whole repo for references.
- **Small surgical changes**: single responsibility, no refactors beyond task scope, no debug prints left behind. (Token-streaming prints in `agents/node/*.py` are scheduled for removal — plan.md G1.2.)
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

- **API path**: `api/main.py` → `supervisor.py` → parallel `PlannerAgent`, `CostAgent`, `EdgeCaseAgent` → `DocAgent`
- Supervisor router (`src/agents/supervisor/router.py`) handles plan triggers.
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
- `FAST_API` → `http://localhost:8000`
- `SELF_URL` → `http://localhost:8000` (keep-alive ping target)
- `SUPABASE_JWT_SECRET` → `""` (HS256 auth; empty → JWKS via `SUPABASE_URL`)
- `FRONTEND_URL` → `http://localhost:3000` (CORS allowlist, comma-separated ok)

All vars are documented in `.env.example` — copy it, fill values, never commit `.env`.

## Testing notes

- **Unit tests**: Mocked LLM, no DB or network calls. Fast.
- **Integration tests**: Mocked LLM, real graph execution. Tests API contracts.
- **No e2e test directory exists** despite what the README claims. E2E tests require real LLM + real Supabase.
- CI (`.github/workflows/ci.yml`) runs with `PYTHONPATH: src` and a Postgres service container.
- Coverage target: 80% across `agents/` module.
- The `conftest.py` adds `src/` to `sys.path` as a fallback, but `PYTHONPATH=src` is the correct approach.

## Dead code

`src/core/workflow.py` and `src/core/utils.py` are empty files. `src/core/__init__.py` exists but nothing uses this package.

## Docker details

- `Dockerfile` — Streamlit frontend, port 8501 (matches compose mapping); both images run non-root `appuser`
- `Dockerfile.api` — FastAPI backend, respects `$PORT` env var, defaults to 8000
- Docker Compose runs three services: `postgres`, `backend`, `frontend`
- The API keep-alive pings `SELF_URL` env to prevent Render free-tier sleeping

## CI / PR conventions

- CI triggers on push/PR to `main` or `develop`
- Conventional commits: `feat:`, `fix:`, etc.
- Linting: `ruff` — `ruff check src/` runs in CI (fails build on findings).
