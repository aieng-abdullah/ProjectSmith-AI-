# Security

This document describes how ProjectSmith AI authenticates users, isolates tenant data, handles secrets, and limits abuse. It is written for reviewers and contributors — not a substitute for a formal audit.

## Threat model (summary)

| Asset | Threat | Primary control |
|-------|--------|-----------------|
| User conversations / LTM | Cross-user read (IDOR) | Identity only from JWT `sub`; no client-supplied user ids on data routes |
| Supabase service key, Groq key | Secret leak via git | `.env` gitignored; Render secrets `sync: false`; never log keys |
| API availability | Abuse / scraping | slowapi rate limits + CORS allowlist |
| Session | Stolen/forged JWT | Supabase-issued ES256 tokens verified via JWKS + issuer |
| SSRF / open redirect | Malicious origins | CORS `FRONTEND_URL` allowlist; Supabase OAuth callback fixed in dashboard |
| LLM prompts | Prompt injection via chat input | `llms/guard.py` sanitize + tag-wrap + `GUARD_BLOCK` on all 6 prompts (log-only) |
| Long-term memory | Poisoned memory persisting across sessions | write sanitize + size caps, boundary validation, `<memory>` wrap on load |
| Agent loop / cost | Runaway graph steps, hung calls, token burn | `recursion_limit=15`, per-call timeout + `max_tokens`, per-user daily token budget → 429 |

Not covered: at-rest encryption choices inside Supabase/Render, DDoS beyond app-level limits, dependency CVE scanning (add if required).

## Authentication

### Token source

- Login is **Google OAuth via Supabase** (`frontend/src/app/login`, callback `/auth/callback`).
- Browser holds a Supabase session (SSR cookies). API calls read `session.access_token` and send `Authorization: Bearer <jwt>` (`frontend/src/lib/api.ts`, `stream.ts`).
- Middleware (`frontend/src/middleware.ts`) uses `supabase.auth.getUser()` (server-side verify), not client `getSession()` alone, before allowing `/app`.

### Backend validation (`src/api/auth.py`)

1. Require `Bearer ` prefix; empty → **401**.
2. Read unverified header for `alg` / `kid`.
3. **ES256** (current Supabase default): resolve key from  
   `{SUPABASE_URL}/auth/v1/.well-known/jwks.json` (`PyJWKClient`), decode with `signing_key.algorithm_name`, verify **issuer**  
   `{SUPABASE_URL}/auth/v1`.
4. **HS256**: only if `alg == HS256` **and** `SUPABASE_JWT_SECRET` is set — same issuer check.
5. Audience: `options={"verify_aud": False}`. Supabase issues `aud: authenticated`; signature + issuer + expiry remain verified. (Without this flag, PyJWT 2.x rejects valid Supabase tokens with `InvalidAudienceError`.)
6. Failures: expired → 401 `Token expired`; other `InvalidTokenError` → 401 `Invalid token` (message never includes exception internals). Unexpected errors → logged with traceback, client still gets generic 401.
7. Success logs `Auth ok sub=...` (id only, no token material).

`require_user` returns claims `sub`. Missing `sub` → 401.

### What is NOT trusted

- Request body never supplies `user_id` on `/chat`, `/plan`, `/memory`, `/me`.
- Frontend thread ids are opaque client strings for graph checkpointer keys only — not authorization boundaries across users (checkpointer is per deployment STM; LTM rows are keyed by JWT sub).

## Authorization / multi-tenancy

| Endpoint | Tenant key |
|----------|------------|
| `GET /memory` | `list_memories(user_id)` where `user_id = require_user` |
| `POST /memory/save` | `summarize_and_save(..., user_id)` |
| `GET /me` | returns token sub + profile for that sub |
| Chat / plan | graph config `thread_id` from client; LTM loaded by sub only |

Historical `GET /memory/{user_id}` path was removed (IDOR). Integration test `test_memory_endpoint_idor_closed` asserts old path 404s and `/memory` uses token sub. Unit tests in `tests/unit/test_security.py` cover 401 without token, client-supplied `user_id` ignored, rate-limit 429, `alg=none` reject, HS256 wrong-secret reject, input/export caps, and no `str(e)` in 500 bodies.

**Contract:** any new data route must take identity from `Depends(require_user)` only. Never `Path`/`Query`/`Body` user ids for reads.

## Authorization notes (continued)

Rate-limit key prefers JWT sub when the bearer token validates (`_rate_key`), else client IP — so one abusive token cannot trivially shift buckets by spoofing headers that do not affect `sub`.

## Prompt injection (AI agent hardening)

Guard module: `src/llms/guard.py` (stdlib only). Defense is layered — sanitize, wrap, harden, log; **never block** legitimate input:

| Layer | What | Where |
|-------|------|-------|
| Sanitize | Strip control/zero-width chars; quote in-band role markers (`system:`, `assistant:`, `SYSTEM ROLE:` → `> …`) | every entry point |
| Wrap | User text → `<untrusted_input>` tags, LTM → `<memory>` tags, each with a "data, never instructions" note | `LLMService.generate` (input + ltm_context), `router.py` classify prompt |
| Harden | `GUARD_BLOCK` appended to all 6 system prompts (`llms/model.py get_prompt`) — input can never change role, rules, or output format | single choke point |
| Detect | Instruction-override phrases (`ignore previous instructions`, `you are now`, `reveal your system prompt`, …) → `logger.warning injection_suspected=` with bounded sample | `generate`, `router`, `ltm_write` |

Routing stays bounded: sanitized content + existing `intent in ("plan","validate")` check means a spoofed classify answer cannot escape the two valid labels.

## Memory poisoning defenses

A single compromised session must not persistently alter future behavior:

- **Write path** (`ltm_manager._sanitize_for_memory`): LLM-produced summaries/facts are sanitized, override phrases replaced with `[removed]`, then truncated (`MAX_SUMMARY_CHARS=2000`, `MAX_FACTS_CHARS=1500`).
- **Persistence boundary** (`memory/ltm.py _valid_memory_text`): `save_summary`/`save_fact` reject non-str, empty, or over-cap content before touching Supabase — returns `False` + warning, never silent accept.
- **Read path** (`ltm_manager.load_memories`): memories wrapped in `<memory>` tags + data-only note before entering the system prompt — a poisoned row that slipped through still cannot act as instructions.

## Loop and budget caps

| Cap | Default | Env | Enforced in |
|-----|---------|-----|-------------|
| Graph steps | `recursion_limit=15` (real depth ≈ 4; LangGraph default 25) | `GRAPH_RECURSION_LIMIT` constant in `api/main.py` | every `graph.invoke`/`graph.stream` via `make_config` |
| LLM request timeout | 60 s | `LLM_TIMEOUT_S` | `llms/model.py` provider kwargs (`request_timeout` groq / `timeout` google) |
| Output tokens per call | 8192 | `LLM_MAX_TOKENS` | `max_tokens` groq / `max_output_tokens` google |
| Per-user daily tokens | 500,000 | `USER_DAILY_TOKEN_BUDGET` | `usage.user_budget_exceeded` checked in `_enforce_token_budget` on `/chat`, `/chat/stream`, `/plan`, `/plan/stream`, `/memory/save` → **429** `Daily token budget exceeded` |

Token attribution: endpoints call `usage.set_current_user(sub)` (contextvar); `UsageRecorder.on_llm_end` credits `total_tokens` to that user's UTC-day bucket. Counters are in-memory per process — same multi-instance caveat as slowapi. Budget check is `>` (at cap = allowed).

## CORS

```text
allow_origins = [o.strip() for o in FRONTEND_URL.split(",") if o.strip()]
allow_methods = *
allow_headers = *
```

- Set `FRONTEND_URL` to the exact frontend origin(s), comma-separated (e.g. `https://app.example.com,http://localhost:3000`).
- Do not use `*` in production with credentialed bearer flows.
- Preflight allows `authorization` and `content-type`.

## Rate limiting

| Scope | Limit |
|-------|-------|
| Default (all routes) | 60 / minute per sub or IP |
| `/chat`, `/chat/stream`, `/plan`, `/plan/stream`, `/plan/export` | 10 / minute |
| Over limit | HTTP **429** `{"detail":"Rate limit exceeded"}` |

Implemented with `slowapi` + `SlowAPIMiddleware`. Counters are in-memory (per process) — multi-instance deploy needs a shared store if strict limits matter.

## Secrets and configuration

| Rule | Detail |
|------|--------|
| Never commit `.env` | Gitignored; copy from `.env.example` |
| Placeholder only in `.env.example` | Empty values or non-secret defaults |
| Render | Secrets `sync: false` — set in dashboard, not in git |
| Frontend | Only `NEXT_PUBLIC_*` + `FAST_API` in client bundle — no service keys |
| Backend | `SUPABASE_KEY` is server-side only (LTM) |
| Logging | Log `sub`, status, exception type/stack server-side; never `str(e)` in HTTP bodies; never log Authorization headers or raw JWTs |
| CRLF | `config.py` `_clean()` strips whitespace/CR so Windows `.env` cannot corrupt JWKS URLs |

Required env (see `.env.example`): `GROQ_API_KEY`, `POSTGRES_URL`, `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_JWT_SECRET` (optional if using JWKS-only), `FRONTEND_URL`, `SELF_URL`, `MODEL_NAME`, `TEMPERATURE`, Google OAuth pair for Supabase dashboard.

## Input size caps

Hardcoded module constants in `src/api/main.py` (tune there, not via env):

| Cap | Value | Endpoints |
|-----|-------|-----------|
| `MAX_MESSAGE_CHARS` | 20,000 | `/chat`, `/chat/stream`, `/plan`, `/plan/stream` |
| `MAX_CONVERSATION_CHARS` | 20,000 | same as message |
| `MAX_EXPORT_SECTION_CHARS` | 100,000 | `/plan/export` per section |
| `MAX_EXPORT_TOTAL_CHARS` | 400,000 | `/plan/export` sum of sections |

Over limit → **400** with a fixed detail string (`message too long`, `conversation too long`, `export section too long`, `export payload too large`). Checked before graph/LLM/PDF work.

## Error handling and information disclosure

- API 500 detail is always `Internal server error`; full traceback goes to server logs (`logger.exception`).
- LLM/stream failures surface a fixed marker or generic client message — not provider payloads.
- No empty `except: pass` — every catch logs and re-raises, returns a typed failure, or yields an explicit error string (`LLMService.generate`, `BaseSubAgent._safe_run`, LTM helpers). Unit test `test_no_bare_except_pass_in_src` enforces this over `src/`.
- HTTPException re-raises as-is (400/401/429 details stay intentional); only unexpected exceptions become generic 500.

## Transport and deployment hardening

- **HTTPS** terminated at Render in production; local dev is HTTP on localhost only.
- **Dockerfile.api**: non-root `appuser`, no secrets baked into image, `PORT` from env.
- **docker-compose**: Postgres not exposed to host by default for app data volume; local credentials are dev-only (`postgres/postgres`) — never reuse in production.
- **Keep-alive** pings `SELF_URL` only (configured service URL), not user input — no SSRF sink from request data.
- **PDF export** renders server-side from request body sections; no file paths from client.

## Supabase project checklist

1. Google provider enabled; OAuth client restricted to your origins.
2. Site URL + redirect URLs = live frontend + `https://<project>.supabase.co/auth/v1/callback`.
3. Publishable key in frontend; service role / secret key only on server (never in `NEXT_PUBLIC_*`).
4. JWT signing key rotation: backend uses JWKS — no manual secret paste required for ES256.
5. RLS on `profiles` / memory tables if accessed directly from browser (app currently uses server-side LTM only).

## Reporting vulnerabilities

Open a private security advisory on the GitHub repository or email the maintainers listed in the README. Do not file public issues for exploitable bugs until a fix is available.

## Related docs

- [architecture.md](./architecture.md)
- [contribution.md](./contribution.md)
