# Contributing

Thanks for helping improve ProjectSmith AI. This guide covers the workflow, quality gates, and conventions we enforce in CI and review.

## Prerequisites

| Tool | Version / notes |
|------|-----------------|
| Python | 3.10+ (CI uses 3.10) |
| Node.js | 22 (CI frontend job) |
| Docker | optional, for `docker-compose` Postgres + API |
| Supabase project | OAuth + keys for local login (see README) |
| Groq API key | LLM access; model must exist on your key |

## Local setup

```bash
# Backend
cp .env.example .env        # fill values; never commit .env
docker-compose up -d postgres
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m uvicorn api.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
cp .env.local.example .env.local   # or create with NEXT_PUBLIC_SUPABASE_* and FAST_API
npm ci
npm run dev                        # http://localhost:3000
```

`PYTHONPATH=src` is mandatory for every Python command (tests, uvicorn, ruff run paths that import `api.*` / `agents.*`).

## Branching and commits

- Branch from `main`: `feat/...`, `fix/...`, `docs/...`, `chore/...`.
- Do not force-push or `reset --hard` shared history.
- Conventional Commits:
  - `feat:` new behavior
  - `fix:` bug fix
  - `docs:` documentation only
  - `chore:` deps, CI, cleanup
  - `test:`, `refactor:` as appropriate
- Subject ≤ ~50 characters; body explains **why**, not a file list.
- One logical change per commit. Stage only intended files (`git status` before commit).

Example:

```text
fix: skip JWT aud check for Supabase access tokens

Supabase issues aud=authenticated; PyJWT rejects tokens when
audience is not passed to decode. Signature and issuer still verified.
```

## Code standards

### Python (`src/`)

- Match local idioms; reuse existing helpers before adding new ones.
- Module docstring at top of file; one-line docstring on every public function/class.
- **No new dependencies** unless explicitly approved — `requirements.txt` is pinned `>=X,<Y`.
- **No silent failures**: no empty `except`/`pass`. Log with `logger.exception` and return/raise explicitly.
- **No secrets or hardcoded URLs** in `src/` — env only via `llms/config.py`. New vars → placeholder in `.env.example`.
- Layer ownership: `agents/` graph, `api/` HTTP, `memory/` persistence, `llms/` prompts/model. No downward cross-imports.
- Small surgical diffs — no drive-by refactors.
- `ruff` must pass: `ruff check src/`.

### TypeScript / Next.js (`frontend/`)

- `npm run lint` and `npm run build` must pass.
- Attach JWT only through `lib/api.ts` / `lib/stream.ts` helpers.
- No emoji in UI copy.
- Respect `prefers-reduced-motion` for new animations (see `globals.css`).
- Do not put service-role keys or non-`NEXT_PUBLIC` secrets in client code.

### Shared types

Changing `AgentState`, `SupervisorState`, or `SubAgentResult`? Grep the whole repo (including tests) for references before editing.

## Tests

```bash
PYTHONPATH=src python -m pytest tests/ -v          # all (unit + integration + eval)
PYTHONPATH=src python -m pytest tests/unit/ -v     # fast, mocked
PYTHONPATH=src python -m pytest tests/integration/ -v
PYTHONPATH=src python -m pytest tests/eval/ -v     # DeepEval fixtures (offline, no LLM)
ruff check src/
cd frontend && npm run lint && npm run build
```

Rules:

- New behavior or bugfix → matching unit or integration test.
- Never delete assertions, `@pytest.mark.skip` away failures, or mock so hard the broken path is untestable.
- Unit tests: mock LLM/network. Integration: real graph, auth overridden to `test-user`.
- **Eval** (`tests/eval/`): DeepEval **stock** metrics only (`PatternMatchMetric` + `assert_test`) over `fixtures.json` (~100 good scenarios). No custom `BaseMetric` subclasses. Never call Groq from eval tests. Threshold 1.0 on sanity, chat style, plan/cost/edge/PRD structure.
- **Live bench** (manual, not CI): `PYTHONPATH=src python scripts/bench_langsmith.py` with `GROQ_API_KEY` (+ optional `LANGSMITH_API_KEY`). Writes `bench_results/` (gitignored): completion %, p50/p95 plan latency, parallel speedup, fallback recovery (`null` when zero partial failures — recovery path untested by that run).
- **Agent eval** (manual, not CI): `PYTHONPATH=src python scripts/agent_eval.py --limit 10` with `GROQ_API_KEY`, or `--llm-provider google` + `GEMINI_API_KEY` for the Google AI Studio free tier (lite models only hold the full quota; `GEMINI_MODEL=gemini-3.5-flash-lite`). First-attempt (no retry) pass@1 structure + judge-usable (4 rubric dims × 0–5, ≥16/20 per section), routing accuracy (deterministic triggers vs LLM fallback), Tavily tool success rate, tokens + reasoning share, hallucination rate. Optional `--no-judge`, `--skip-routing`. Writes `bench_results/agent_eval_*` (gitignored). The LLM judge never runs in CI.
- Keep workspace clean: no untracked scratch files, no running servers left as surprises.

Coverage goal: **80%** on `agents/`.

## Documentation

- Behavior or config change → update README, docstrings, and `docs/` in the same PR.
- `docs/architecture.md`, `docs/security.md`, `docs/contribution.md` live in `docs/`.
- `AGENTS.md` is the agent-facing quick reference — keep commands accurate.
- `plan.md` is the decision/task log — check off completed tasks when relevant.

## Pull requests

1. Push branch; open PR against `main`.
2. CI must be green: backend (ruff + pytest + Postgres), frontend (eslint + build).
3. PR description: **what**, **why**, how to **verify** (commands or steps).
4. Link related issues. Call out breaking API or env changes explicitly.
5. Reviewers check: security contract (identity from JWT only), no secrets in diff, tests added, docs synced.

## Security contributions

- Never commit `.env`, `.env.local`, keys, or tokens.
- Report exploitable issues privately (see `docs/security.md`) rather than public issues.
- New endpoints: rate limit + `require_user` + no client-supplied user ids.
- Add/extend cases in `tests/unit/test_security.py` for new auth, cap, or error-hygiene behavior.
- CI secret-scans the PR diff (Groq keys, JWTs, private keys) before tests.
- Never commit `bench_results/`, `.env`, or LangSmith/Groq keys.

## Docker notes

- New build contexts need `.dockerignore`.
- Containers run as non-root `USER`.
- Compose secrets only as `${VAR}` passthrough — no inline production secrets.

## Release / deploy

- Deploy blueprint: `render.yaml` (API Docker + frontend Node).
- After env changes: update Render dashboard secrets, not the repo.
- Smoke after deploy: Google login → chat → plan → confirm user A cannot read user B memory.

## Questions

Use GitHub Discussions or an issue for design questions before large PRs. For agent workflow and quick commands, see `AGENTS.md`.
