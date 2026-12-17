<div align="center">
<img width="300" height="300" alt="chip" src="https://github.com/user-attachments/assets/0fc2082d-f9ed-48d0-931d-d51046a1450b" />



# ProjectSmith AI

**An intelligent startup advisor agent that helps non-technical founders validate, plan, and de-risk their project ideas through deep conversational AI.**

<br/>

![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=flat-square&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent-2E8B57?style=flat-square&logo=chainlink&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Memory-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-LLM-F55036?style=flat-square&logo=lightning&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)

</div>

---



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

---

### 📋 Plan Output

```
Specific Idea:   AI-powered MCQ exam system for students
Problem:         Educators need a smarter way to create, administer, and grade exams
Target User:     Educators and students
Constraint:      Existing tools handle grading and distribution reliably — a unique
                 advantage like adaptive testing or anti-cheating is required

Phase 1 — Build this first:
  Build a basic web-based MCQ system using Vercel and Supabase.
  Educators create and store questions. No AI yet — just prove the core loop works
  and gather real user feedback.

Phase 2 — Add this next:
  Integrate AI-powered question analysis and adaptive testing.
  Surface weak areas for students, recommend questions for educators.
  Add Stripe for payments and SendGrid for notifications.

First steps this week:
  1. Create a Carrd landing page to define the concept and collect early sign-ups
  2. Sign up for Supabase and explore its schema for storing exam data
  3. Research existing adaptive testing tools to understand integration patterns
```

---

### ⚠️ Edge Cases Output

```
Risk 1 — AI Dependence:
  The model may fail on poorly constructed questions, producing inaccurate results.
  Fix: Add a human review step for AI-generated questions before they go live.

Risk 2 — Integration Challenges:
  Connecting to existing LMS platforms like Moodle or Canvas may take longer
  and cost more than expected.
  Fix: Define clear public APIs and write integration docs from day one.

Risk 3 — Data Security:
  Student data exposure breaks trust immediately and may violate regulations.
  Fix: Implement encryption at rest and in transit. Publish a clear data policy
  before onboarding any institution.
```

---

### 💰 Cost & Stack Output

```
Free to start:
  • Google Forms          — prototype exam creation and distribution
  • Supabase free tier    — 500 MB database storage
  • Vercel hobby plan     — hosting with custom domain

What you'll pay later:
  • Supabase              — $25/month when storage exceeds 500 MB
  • Cloudinary            — $0.25/GB/month for image storage above 100 GB
  • Stripe                — 2.9% + $0.30 per transaction when payments go live
  • Vercel Pro            — $20/month when traffic or team size grows

How to stay free longest:
  Keep image uploads small. Delay payment processing until the product is
  stable and revenue model is validated.
```

---

### 📄 Project Brief Output

```
What you're building:
  An AI-powered MCQ exam system for educators and students who need smarter exam
  creation, adaptive feedback, and anti-cheating capabilities that existing tools
  like Google Forms and Quizlet do not provide.

Build it in this order:
  Start with a no-AI MVP to validate that educators will actually use it.
  Once real users are on the platform, layer in adaptive testing and AI grading
  to differentiate from the free alternatives.

Keep costs low:
  Begin with free tiers across the stack. Trigger paid upgrades only when a
  real usage threshold — such as 1,000 registered users — is crossed.

Watch out for:
  AI dependence is the single biggest risk. If the model fails on edge-case
  questions, trust erodes fast. Implement a human review process before any
  AI output reaches students.

You've got this:
  A clear focus on AI-powered insights and adaptive testing gives you a real
  differentiator in a market that is still running on paper and Google Forms.

⚠️ AI disclaimer: This brief was generated by ProjectSmith AI and should be
reviewed by a qualified business advisor, lawyer, or accountant before you
act on it.
```

---

## Key Features

- **Conversational idea validation** — challenges assumptions and pushes for specifics before any planning begins
- **4-node planning pipeline** — planner, cost advisor, edge case finder, and PRD generator run sequentially via LangGraph
- **Live web search** — cost node fetches real-time pricing data via DuckDuckGo before generating recommendations
- **Dual memory system** — STM (in-memory per session) and LTM (cross-session summaries via Supabase)
- **Conditional routing** — `router_node` sequences nodes based on what is missing in state, detects plan triggers automatically
- **FastAPI backend** — REST endpoints with streaming NDJSON support
- **Streamlit UI** — node-level streaming updates, each section appears as soon as its node completes
- **PDF and Markdown export** — downloadable project brief with AI disclaimer footer

---

## Architecture

**Supervisor + Parallel Fan-out pattern using LangGraph.**

A Supervisor Agent classifies intent and routes to specialist sub-agents.
For planning, three agents run simultaneously via LangGraph's `Send()` API:

```
User Message
     │
     ▼
Supervisor Agent  ──── "validate" ──→ ChatAgent
     │
     │ "plan it"  (LangGraph Send — all 3 fire simultaneously)
     │
  ┌──┴──────────────────┐
  ▼          ▼          ▼
Planner    Cost      EdgeCase
Agent      Agent      Agent
  │          │          │
  └──────────┴──────────┘
             │
             ▼
          DocAgent  (waits for all 3, degrades if one failed)
```

**Key benefits:**

- **Parallel execution**: PlannerAgent, CostAgent, and EdgeCaseAgent run concurrently, reducing total time from ~40s (sequential) to ~20s (parallel).
- **Fault isolation**: Each sub-agent wraps output in `SubAgentResult(success: bool)`. If one fails, others complete and DocAgent degrades gracefully.
- **Independent testing**: Every sub-agent is a compiled LangGraph, independently runnable and testable.
- **API contract unchanged**: `/chat`, `/plan`, `/plan/stream` return the same JSON shape as before the refactor.

### Supervisor Routing

- **Deterministic** for known commands: `plan it`, `build it`, `go`, `start planning`, etc. → plan mode.
- **LLM fallback** only for ambiguous messages (classify_intent prompts the LLM).
- **Unknown defaults** to `validate` (chat mode).

### Failure Policy

Every sub-agent returns `SubAgentResult(agent_name, output, success, error)`.
DocAgent generates output with whatever arrived; API never returns 500 on sub-agent failure.

---

## Planning Pipeline

When the user types `plan it`, the supervisor routes to a parallel 3-agent fan-out. All three run simultaneously:

| Step | Agent | Runs | Output |
|------|-------|------|--------|
| Parallel | `PlannerAgent` | Simultaneously | Phases, milestones, and 3 concrete first steps |
| Parallel | `CostAgent` | Simultaneously | Free tools + future costs grounded in live web data |
| Parallel | `EdgeCaseAgent` | Simultaneously | 3 critical risks specific to this project with fixes |
| 02 | `DocAgent` | After all 3 complete | One-page PRD exportable as PDF or Markdown |

---

## Deployment

This project runs on a fully free stack across three platforms.

| Layer | Platform | URL |
|-------|----------|-----|
| Frontend | Streamlit Cloud | [projectsmithai.streamlit.app](https://projectsmithai.streamlit.app) |
| Backend | Render | [projectsmith-ai.onrender.com](https://projectsmith-ai.onrender.com) |
| Database | Supabase | Managed PostgreSQL |

### Deploy the backend (Render)

1. Create a new Web Service on [render.com](https://render.com)
2. Connect your GitHub repo
3. Set **Dockerfile Path** to `./Dockerfile.api`
4. Add environment variables:

```
GROQ_API_KEY   = your_groq_api_key
POSTGRES_URL   = your_supabase_session_pooler_url
MODEL_NAME     = openai/gpt-oss-120b
TEMPERATURE    = 0.7
SUPABASE_URL   = https://your-project.supabase.co
SUPABASE_KEY   = your_supabase_anon_key
SUPABASE_JWT_SECRET = your_supabase_jwt_secret
FRONTEND_URL   = http://localhost:3000
```

5. Deploy — backend goes live at `https://your-service.onrender.com`

> **Tip:** Use [UptimeRobot](https://uptimerobot.com) (free) to ping your backend every 5 minutes so it never sleeps on the free tier.

### Deploy the frontend (Streamlit Cloud)

1. Go to [share.streamlit.io](https://share.streamlit.io) → New app
2. Connect your GitHub repo
3. Set **Main file** to `src/chatbot/app.py`
4. Add secrets under **Advanced settings**:

```toml
GROQ_API_KEY = "your_groq_api_key"
POSTGRES_URL = "your_supabase_session_pooler_url"
FAST_API     = "https://your-render-backend.onrender.com"
MODEL_NAME   = "openai/gpt-oss-120b"
SUPABASE_URL = "https://your-project.supabase.co"
SUPABASE_KEY = "your_supabase_anon_key"
TEMPERATURE  = "0.7"
```

5. Deploy — frontend goes live at `https://your-app.streamlit.app`

---

## Prerequisites

- Python 3.10+
- Docker and Docker Compose
- Groq API key — free at [console.groq.com](https://console.groq.com)
- Supabase account — free at [supabase.com](https://supabase.com)

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/aieng-abdullah/ProjectSmith-AI-
cd ProjectSmith-AI-
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key_here
POSTGRES_URL=postgresql://postgres:postgres@localhost:5432/projectsmith
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_JWT_SECRET=your_supabase_jwt_secret
FRONTEND_URL=http://localhost:3000
MODEL_NAME=openai/gpt-oss-120b
TEMPERATURE=0.7
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Usage

### Run with Docker (recommended)

```bash
docker-compose up --build
```

| Service | URL |
|---------|-----|
| Streamlit UI | http://localhost:8501 |
| FastAPI | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |

### Run locally without Docker

```bash
# Terminal 1 — FastAPI backend
cd src
uvicorn api.main:app --reload --port 8000

# Terminal 2 — Streamlit UI
cd src
python -m streamlit run chatbot/app.py
```

### Chat commands

| Command | Action |
|---------|--------|
| `plan it`, `build it`, `go`, `start planning` | Triggers the full 4-node planning pipeline |
| anything else | Chat mode (LLM intent classifier defaults to `validate`) |

---

## API Endpoints

All endpoints except `GET /` require an `Authorization: Bearer <supabase-access-token>` header. Identity is derived from the JWT `sub` claim — never sent in the request body.

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| POST | `/chat` | Single conversational turn with LTM context |
| POST | `/plan` | Full 4-node planning pipeline |
| POST | `/plan/stream` | Streaming NDJSON — node status events + updates |
| POST | `/memory/save` | Save session messages to LTM |
| GET | `/memory` | Retrieve past project summaries for the token's user |
| GET | `/me` | Authenticated user id + `public.profiles` row |

Rate limits: `/chat`, `/plan`, `/plan/stream` → 10/min per user; all other routes → 60/min.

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
│   └── main.py                # FastAPI server
├── agents/
│   ├── supervisor/
│   │   ├── supervisor.py      # Supervisor LangGraph state machine
│   │   └── router.py          # Intent classification / plan triggers
│   ├── sub_agents/            # Planner, Cost, EdgeCase, Doc, Chat agents
│   ├── state.py               # AgentState TypedDict (node inputs)
│   ├── supervisor_state.py    # SupervisorState + SubAgentResult
│   └── node/
│       ├── chat_node.py       # Conversational advisor node
│       ├── planner.py         # Phase and milestone planner
│       ├── cost.py            # Budget and stack advisor
│       ├── edge_case.py       # Risk analysis node
│       └── doc_node.py        # PRD generator node
├── agents/tools/
│   └── web_search.py          # Web search tool (DuckDuckGo)
├── chatbot/
│   └── app.py                 # Streamlit web UI (legacy — archive planned)
├── llms/
│   ├── config.py              # Settings from .env
│   ├── model.py               # LLMService wrapper
│   └── prompts.py             # Specialized prompt templates
└── memory/
    ├── stm.py                 # In-memory STM checkpointer
    ├── stm_manager.py         # Message trimming (500 tokens)
    ├── ltm.py                 # LTM table schema and CRUD
    └── ltm_manager.py         # Summarize, extract, load memories
```

---

## Tech Stack

<div align="center">

<img src="https://skillicons.dev/icons?i=python,fastapi,postgres,docker" />

</div>

<br/>

| Layer | Technology |
|-------|------------|
| LLM | Groq via LangChain |
| Agent framework | LangGraph |
| API | FastAPI + Uvicorn |
| Web UI | Streamlit |
| Short-term memory | LangGraph MemorySaver |
| Long-term memory | Supabase PostgreSQL |
| Web search | DuckDuckGo (ddgs) |
| PDF export | fpdf2 |
| Containerization | Docker + Docker Compose |

---

## Testing

The project uses pytest with unit, integration, and e2e test suites.

### Unit Tests
Fast, isolated tests with mocked LLM. No database or network calls. Run on every file save.

```bash
$env:PYTHONPATH='src'; python -m pytest tests/unit/ -v
```

**Key unit tests:**
- `test_safe_run_never_raises` — Confirms sub-agents catch exceptions and return `SubAgentResult(success=False)`
- `test_plan_trigger_never_calls_llm` — Verifies router uses deterministic routing for known commands (no LLM overhead)
- `test_all_three_agents_produce_results` — Confirms parallel fan-out wiring completes all 3 agents
- `test_cost_failure_still_produces_prd` — Validates graceful degradation: if CostAgent fails, DocAgent still generates PRD

Coverage target: **80%** across `agents/` module.

### Integration Tests
Mocked LLM, real graph execution. Tests API contracts and node sequencing.

```bash
$env:PYTHONPATH='src'; python -m pytest tests/integration/ -v
```

### E2E Tests
Real LLM calls, real database. Run manually before deploy. Expensive and slow.

```bash
$env:PYTHONPATH='src'; python -m pytest tests/e2e/ -v --timeout=300
```

---

## What I'd Change With More Time

### 1. **Streaming sub-agent outputs to frontend**
Currently, `/plan/stream` yields node updates but sub-agents finish in parallel, so the frontend sees "waiting…" until all three complete. With more time, I'd stream each sub-agent's partial output as it arrives (e.g., first paragraph of plan while cost node is still running). This requires:
- Per-agent callback hooks in `BaseSubAgent`
- Supervisor node-level streaming via Server-Sent Events (SSE) instead of NDJSON
- Frontend websocket subscription per sub-agent result

**Trade-off:** Adds 2–3 days of work; users see results earlier (UX win) but adds streaming complexity and potential out-of-order message issues.

### 2. **LTM retrieval-augmented generation (RAG)**
Currently, LTM context is concatenated naively. With more time, I'd use semantic search (embedding-based) to fetch only the most relevant past projects. This would:
- Add a vector database (e.g., Supabase pgvector or Pinecone)
- Embed conversation summaries on save
- Retrieve top-3 similar projects per LLM prompt

**Trade-off:** Adds ~$10/month in vector DB costs; dramatically improves advisor quality for repeat users but adds latency (~500ms per embedding lookup).

### 3. **Granular error telemetry and retry logic**
Currently, if CostAgent fails due to rate-limit on web search, DocAgent degrades silently. With more time, I'd add:
- Exponential backoff + jitter for transient failures
- Structured error logging to Sentry or DataDog
- Per-agent fallback strategies (e.g., CostAgent → cache last successful result if web search times out)

**Trade-off:** Adds 1–2 days of instrumentation work; makes system 10× more resilient but requires paid observability tier ($29+/month) to be useful.

---

## Contributing

Contributions are welcome. Please follow these steps:

1. Fork the repository
2. Create a feature branch

```bash
git checkout -b feature/your-feature-name
```

3. Commit your changes using conventional commits

```bash
git commit -m "feat: add your feature description"
```

4. Push to your fork and open a pull request

```bash
git push origin feature/your-feature-name
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.

---

<div align="center">
  <sub>Built by Abdullah — AI Engineering </sub>
</div>
