<div align="center">
<img width="300" height="300" alt="chip" src="https://github.com/user-attachments/assets/0fc2082d-f9ed-48d0-931d-d51046a1450b" />

# ProjectSmith AI

**An intelligent startup advisor agent that helps non-technical founders validate, plan, and de-risk their project ideas through deep conversational AI.**

<br/>

![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=flat-square&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent-2E8B57?style=flat-square&logo=chainlink&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-UI-000000?style=flat-square&logo=nextdotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Memory-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-LLM-F55036?style=flat-square&logo=lightning&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)

</div>

---

## What It Does

ProjectSmith AI is not a chatbot that answers questions. It is an agent that thinks like a senior advisor — it challenges your assumptions, stress-tests your idea, then generates a structured project plan, cost breakdown, edge case analysis, and a downloadable PRD document.

### Example Session

```
You:           I want to build an AI-powered MCQ exam system for students

ProjectSmith:  Who is your first customer and why would a student or educator
               pay you before anyone else does?

You:           My app will be cheap and local-friendly

ProjectSmith:  Being cheap is not a sustainable differentiator in a crowded
               market. Educators already use Moodle, Canvas, Google Forms, and
               Quizlet. What unique advantage makes them switch?

You:           plan it
```

Type `plan it` and the planning pipeline runs live — you watch each agent
(Planner → Cost + Edge Cases → PRD) start and finish in the UI, then download
the result as PDF or Markdown.

---

## Key Features

- **Conversational idea validation** — challenges assumptions and pushes for specifics before any planning begins
- **Hybrid planning pipeline** — Planner first, then Cost + Edge Cases in parallel (both see the real plan), then PRD assembly
- **Live streaming progress** — `/plan/stream` emits per-agent `started`/`done` NDJSON events; the UI shows status chips per agent
- **Honest numbers** — Tavily Search grounds pricing when configured; every cost line is tagged `[search]` or `[estimate]`, never fabricated
- **Output contracts** — required-section validation with one retry per agent (min 6 scored risks, 9-section PRD, cost arithmetic)
- **Auth + multi-tenant API** — Supabase Google OAuth; identity from JWT `sub`, per-user rate limits, IDOR closed
- **Dual memory system** — STM (in-memory per session) and LTM (cross-session summaries via Supabase)
- **PDF and Markdown export** — `POST /plan/export` renders the four sections with an AI disclaimer footer

---

## Architecture

**Supervisor + hybrid fan-out using LangGraph.**

```
User Message
     │
     ▼
Supervisor Agent  ──── "validate" ──→ ChatAgent
     │
     │ "plan it"
     ▼
 PlannerAgent          (runs first — everyone downstream needs the plan)
     │
     │ Send() — parallel
  ┌──┴──────────┐
  ▼             ▼
CostAgent   EdgeCaseAgent     (both receive the full planner output)
  │             │
  └──────┬──────┘
         ▼
     DocAgent          (9-section PRD from plan + cost + edges; degrades gracefully)
```

**Key properties:**

- **Plan-first ordering**: cost and edge analysis work from the real plan, not a truncated transcript.
- **Fault isolation**: each sub-agent wraps output in `SubAgentResult(success: bool)`. If one fails, DocAgent still generates a PRD from whatever arrived — the API never 500s on sub-agent failure.
- **Streaming progress**: planning nodes emit `{"node", "status": "started"|"done", "data"}` events via LangGraph stream writers.

### Supervisor Routing

- **Deterministic** for known triggers: `plan it`, `build it`, `go`, `start planning`, etc. → plan mode (no LLM call).
- **LLM fallback** only for ambiguous messages.
- **Unknown defaults** to `validate` (chat mode).

---

## Planning Pipeline

| Step | Agent | Runs | Output |
|------|-------|------|--------|
| 01 | `PlannerAgent` | First | Assumptions (statement/risk/validation), 3–5 phases with metrics, scope, first 5 steps |
| 02 | `CostAgent` | Parallel with edges | One-time / monthly / free-tier / 3-month total, every line tagged `[search]` or `[estimate]` |
| 02 | `EdgeCaseAgent` | Parallel with cost | ≥6 risks, each `Severity × Likelihood` with mitigation + trigger signal |
| 03 | `DocAgent` | After both | 9-section PRD (Summary, Problem, Assumptions, Requirements, Phases, Cost, Risks, Non-goals, Open questions) |

---

## Deployment

Everything deploys on [Render](https://render.com) via the included `render.yaml` blueprint; the database is [Supabase](https://supabase.com).

| Layer | Platform | Notes |
|-------|----------|-------|
| Frontend | Render (Node) | Next.js — `frontend/` |
| Backend | Render (Docker) | FastAPI — `Dockerfile.api` |
| Database | Supabase | Postgres + Google OAuth + LTM |

### Deploy steps

1. Create the Supabase project; enable the Google provider; run `supabase/profiles_migration.sql` in the SQL editor (UP block applies, DOWN block is the commented rollback).
2. On Render: **New → Blueprint**, point at the repo — `render.yaml` defines `projectsmith-api` and `projectsmith-frontend`.
3. Fill the `sync: false` env vars in the Render dashboard:

```
API:  GROQ_API_KEY, POSTGRES_URL, SUPABASE_URL, SUPABASE_KEY,
      SUPABASE_JWT_SECRET, FRONTEND_URL (live frontend URL), SELF_URL (api URL)
Web:  NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY, FAST_API (api URL)
```

4. Set the Supabase Site URL to the live frontend origin and allowlist `/auth/callback`.
5. Smoke: Google login → chat → `plan it` → verify user A cannot read user B's `/memory`.

> **Tip:** Use [UptimeRobot](https://uptimerobot.com) (free) to ping the API so it never sleeps on the free tier (`SELF_URL` keep-alive also helps).

---

## Prerequisites

- Python 3.10+, Node 22
- Docker and Docker Compose (optional)
- Groq API key — free at [console.groq.com](https://console.groq.com)
- Supabase account — free at [supabase.com](https://supabase.com)
- Tavily Search API key (optional) — 1,000 free credits/mo, no card at [tavily.com](https://www.tavily.com/); empty key falls back to free keyless mode
- Google AI Studio key (optional, agent eval only) — `LLM_PROVIDER=google` + `GEMINI_API_KEY`; free tier: flash models cap at 20 req/day, use `GEMINI_MODEL=gemini-3.5-flash-lite` for full runs

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/aieng-abdullah/ProjectSmith-AI-
cd ProjectSmith-AI-
```

### 2. Configure environment variables

Backend — copy `.env.example` to `.env` and fill values:

```env
GROQ_API_KEY=your_groq_api_key_here
POSTGRES_URL=postgresql://postgres:postgres@localhost:5432/projectsmith
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_JWT_SECRET=your_supabase_jwt_secret
FRONTEND_URL=http://localhost:3000
MODEL_NAME=openai/gpt-oss-120b
TEMPERATURE=0.7
REASONING_EFFORT=low
```

Frontend — copy `frontend/.env.local.example` to `frontend/.env.local`:

```env
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
FAST_API=http://localhost:8000
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
cd frontend && npm install
```

---

## Usage

### Run locally (three terminals)

```bash
# Terminal 1 — FastAPI backend
cd src && uvicorn api.main:app --reload --port 8000

# Terminal 2 — Next.js frontend
cd frontend && npm run dev

# Terminal 3 (optional) — Postgres for STM
docker compose up postgres
```

| Service | URL |
|---------|-----|
| Next.js UI | http://localhost:3000 |
| FastAPI | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |

### Run the backend with Docker

```bash
docker compose up --build
```

### Chat commands

| Command | Action |
|---------|--------|
| `plan it`, `build it`, `go`, `start planning` | Triggers the full planning pipeline |
| anything else | Chat mode (LLM intent classifier defaults to `validate`) |

---

## API Endpoints

All endpoints except `GET /` require an `Authorization: Bearer <supabase-access-token>` header. Identity is derived from the JWT `sub` claim — never sent in the request body.

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| POST | `/chat` | Single conversational turn with LTM context |
| POST | `/plan` | Full planning pipeline (blocking) |
| POST | `/plan/stream` | Streaming NDJSON — per-agent status events |
| POST | `/plan/export` | PDF of the four result sections |
| POST | `/memory/save` | Save session messages to LTM |
| GET | `/memory` | Retrieve past project summaries for the token's user |
| GET | `/me` | Authenticated user id + `public.profiles` row |

Rate limits: `/chat`, `/plan`, `/plan/stream`, `/plan/export` → 10/min per user; all other routes → 60/min.

### Example — chat request

```bash
curl -X POST https://projectsmith-ai.onrender.com/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $SUPABASE_ACCESS_TOKEN" \
  -d '{
    "thread_id": "abc-123",
    "message": "I want to build an app where farmers sell directly to customers"
  }'
```

---

## Project Structure

```
src/
├── api/
│   ├── main.py                # FastAPI server (auth, rate limits, endpoints)
│   ├── auth.py                # JWT dependency (HS256 / JWKS)
│   └── pdf.py                 # PDF export renderer
├── agents/
│   ├── supervisor/
│   │   ├── supervisor.py      # Supervisor LangGraph state machine
│   │   └── router.py          # Intent classification / plan triggers
│   ├── sub_agents/            # Planner, Cost, EdgeCase, Doc, Chat agents
│   ├── state.py               # AgentState TypedDict (node inputs)
│   ├── supervisor_state.py    # SupervisorState + SubAgentResult
│   ├── tools/
│   │   └── web_search.py      # Tavily Search helpers
│   └── node/                  # node logic wrapped by sub-agents
├── llms/
│   ├── config.py              # Settings from .env
│   ├── model.py               # LLMService wrapper
│   ├── prompts.py             # Specialized prompt templates
│   └── validate.py            # Output-contract header gates
└── memory/
    ├── stm.py                 # In-memory STM checkpointer
    ├── stm_manager.py         # Message trimming
    ├── ltm.py                 # LTM table CRUD + profiles
    └── ltm_manager.py         # Summarize, extract, load memories

frontend/                      # Next.js 15 + Tailwind + @supabase/ssr
├── src/app/                   # Landing, /login, /auth/callback, /app shell
├── src/lib/                   # Supabase clients, API client, NDJSON stream reader
└── src/middleware.ts          # Session refresh + route guard

legacy/streamlit/              # Archived Streamlit UI (not built, not maintained)
```

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| LLM | Groq via LangChain |
| Agent framework | LangGraph |
| API | FastAPI + Uvicorn |
| Web UI | Next.js 15 + Tailwind CSS 4 |
| Auth | Supabase Auth (Google OAuth) + JWT (PyJWT) |
| Rate limiting | slowapi |
| Short-term memory | LangGraph MemorySaver |
| Long-term memory | Supabase PostgreSQL |
| Web search | Tavily Search API |
| PDF export | fpdf2 |
| Containerization | Docker + Docker Compose |

---

## Testing

```bash
# Full suite (always set PYTHONPATH)
PYTHONPATH=src python -m pytest tests/ -v

# Unit only — mocked LLM, no DB/network
PYTHONPATH=src python -m pytest tests/unit/ -v

# Integration — mocked LLM, real graph + API contracts
PYTHONPATH=src python -m pytest tests/integration/ -v

# Frontend
cd frontend && npm run lint && npm run build
```

There is **no e2e suite** — e2e requires a real LLM, real Supabase, and Google OAuth. Smoke manually after deploy (login → chat → plan → memory isolation).

Coverage target: **80%** across `agents/` module. CI runs pytest (with Postgres service), `ruff check src/`, and frontend lint+build on every push/PR to `main`/`develop`.

---

## What I'd Change With More Time

1. **Token-level streaming** — `/plan/stream` emits per-agent status events today; streaming partial agent text (first paragraph while the next agent runs) needs per-agent callbacks and SSE.
2. **LTM retrieval-augmented generation** — replace naive concatenation of past summaries with pgvector semantic search (top-3 relevant memories per prompt).
3. **Granular error telemetry** — structured logs to Sentry/DataDog, exponential backoff for transient Tavily/Groq failures, per-agent cached fallbacks.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Commit using conventional commits: `git commit -m "feat: add your feature description"`
4. Push and open a pull request

---

## License

MIT License. See [LICENSE](LICENSE) for details.

---

<div align="center">
  <sub>Built by Abdullah — AI Engineering </sub>
</div>
