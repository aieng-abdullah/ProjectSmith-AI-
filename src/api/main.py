"""
FastAPI entry point — exposes chat, planning, streaming, and memory endpoints.
Connects the LangGraph agent (graph), short-term config, and long-term memory (LTM).
"""

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from agents.supervisor.supervisor import supervisor as graph
from api.auth import get_claims, require_user
from api.pdf import generate_pdf
from llms import usage
from llms.config import settings
from memory.ltm import get_profile, init_ltm, list_memories
from memory.ltm_manager import load_memories, summarize_and_save

logger = logging.getLogger(__name__)

# Input size caps — reject oversized payloads before they hit the LLM/graph.
MAX_MESSAGE_CHARS = 20_000
MAX_CONVERSATION_CHARS = 20_000
MAX_EXPORT_SECTION_CHARS = 100_000
MAX_EXPORT_TOTAL_CHARS = 400_000

# LangGraph step cap — real graph depth is ~4 (planner → parallel → doc)
GRAPH_RECURSION_LIMIT = 15


def _rate_key(request: Request) -> str:
    """Rate-limit key: JWT sub when the token is valid, else client IP."""
    if request.headers.get("Authorization", "").startswith("Bearer "):
        try:
            sub = get_claims(request).get("sub")
        except HTTPException:
            sub = None
        if sub:
            return f"sub:{sub}"
    return f"ip:{get_remote_address(request)}"


limiter = Limiter(key_func=_rate_key, default_limits=["60/minute"])

# ─── Keep-alive ping ───────────────────────────────────────────────────────────


async def keep_alive():
    """Pings the server every 10 minutes to prevent Render from sleeping."""
    await asyncio.sleep(60)
    while True:
        try:
            async with httpx.AsyncClient() as client:
                await client.get(settings.SELF_URL)
        except Exception:
            logger.warning("keep-alive ping failed", exc_info=True)
        await asyncio.sleep(600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start keep-alive task on startup; nothing to tear down on shutdown."""
    asyncio.create_task(keep_alive())
    yield


# ─── App init ──────────────────────────────────────────────────────────────────

app = FastAPI(title="ProjectSmith AI", version="1.0.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.FRONTEND_URL.split(",")
        if origin.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RateLimitExceeded)
def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """Return 429 JSON when a rate limit trips instead of a 500."""
    logger.warning("Rate limit exceeded: %s", exc.detail)
    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})

init_ltm()


# ─── Request models ────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """Single conversational turn from the user. Identity comes from the JWT."""

    thread_id: str
    message: str
    conversation: str = ""


class PlanRequest(BaseModel):
    """
    Full planning pipeline trigger.
    message should be the FULL conversation log built by the frontend,
    not just the trigger phrase 'plan it'. Identity comes from the JWT.
    """

    thread_id: str
    message: str
    conversation: str = ""


class MessageItem(BaseModel):
    """Single chat message with role and content."""

    role: str
    content: str


class SaveRequest(BaseModel):
    """Persists a conversation session to long-term memory. Identity from JWT."""

    messages: list[MessageItem]


class ExportRequest(BaseModel):
    """Four result sections plus idea title for PDF export."""

    plan: str
    cost: str
    edges: str
    prd: str
    idea: str = "project"


def _validate_turn_sizes(message: str, conversation: str) -> None:
    """Reject oversized chat/plan input with 400 (never 500)."""
    if len(message) > MAX_MESSAGE_CHARS:
        raise HTTPException(status_code=400, detail="message too long")
    if len(conversation) > MAX_CONVERSATION_CHARS:
        raise HTTPException(status_code=400, detail="conversation too long")


def _validate_export_sizes(req: ExportRequest) -> None:
    """Reject oversized PDF export payloads with 400."""
    sections = (req.plan, req.cost, req.edges, req.prd, req.idea)
    if any(len(s) > MAX_EXPORT_SECTION_CHARS for s in sections):
        raise HTTPException(status_code=400, detail="export section too long")
    if sum(len(s) for s in sections) > MAX_EXPORT_TOTAL_CHARS:
        raise HTTPException(status_code=400, detail="export payload too large")


# ─── Helpers ───────────────────────────────────────────────────────────────────


def make_config(user_id: str, thread_id: str) -> dict:
    """Build LangGraph config with LTM context injected and a step cap."""
    ltm_context = load_memories(user_id, "advisor")
    return {
        "configurable": {
            "thread_id": thread_id,
            "ltm_context": ltm_context,
        },
        "recursion_limit": GRAPH_RECURSION_LIMIT,
    }


def _enforce_token_budget(user_id: str) -> None:
    """Bind token accounting to this user and reject over-budget requests."""
    usage.set_current_user(user_id)
    if usage.user_budget_exceeded(user_id, settings.USER_DAILY_TOKEN_BUDGET):
        logger.warning("Token budget exceeded | user=%s", user_id)
        raise HTTPException(status_code=429, detail="Daily token budget exceeded")


def base_state(user_input: str) -> dict:
    """
    For CHAT — ready_to_plan is False.
    Router sends this to chat_node.
    """
    return {
        "user_input": user_input,
        "messages": [HumanMessage(content=user_input)],
        "idea": user_input,
        "context": user_input,
        "ready_to_plan": False,
        "plan": "",
        "cost": "",
        "edges": "",
        "prd": "",
    }


def chat_state(user_input: str, conversation: str = "") -> dict:
    """Chat state; folds prior transcript into user_input when provided."""
    if conversation.strip():
        user_input = (
            "Conversation so far (use this for context only — answer the "
            f"latest message):\n{conversation}\n\n"
            f"Latest user message: {user_input}"
        )
    return base_state(user_input)


def plan_state(user_input: str) -> dict:
    """
    For PLANNING — ready_to_plan is True.
    Router sends this directly to planner_node.
    """
    return {
        "user_input": user_input,
        "messages": [HumanMessage(content=user_input)],
        "idea": user_input,
        "context": user_input,
        "ready_to_plan": True,
        "plan": "",
        "cost": "",
        "edges": "",
        "prd": "",
    }


# ─── Endpoints ─────────────────────────────────────────────────────────────────


@app.get("/")
@app.head("/")
def root():
    """Health check — confirms the server is running."""
    return {"status": "ProjectSmith AI is running", "version": "1.0.0"}


@app.post("/chat")
@limiter.limit("10/minute")
def chat(req: ChatRequest, request: Request, user_id: str = Depends(require_user)):
    """
    Single conversational turn.
    Uses chat_state so router goes to chat_node with prior context when sent.
    """
    _validate_turn_sizes(req.message, req.conversation)
    _enforce_token_budget(user_id)
    config = make_config(user_id, req.thread_id)
    try:
        result = graph.invoke(chat_state(req.message, req.conversation), config=config)
        response = result["messages"][-1].content if result.get("messages") else ""
        return {"response": response}
    except HTTPException:
        raise
    except Exception:
        logger.exception("/chat failed")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/chat/stream")
@limiter.limit("10/minute")
def chat_stream(
    req: ChatRequest, request: Request, user_id: str = Depends(require_user)
):
    """
    Streaming chat (NDJSON).
    Emits {"node":"chat","status":"delta","data":{"text": token}} per LLM chunk,
    then {"node":"chat","status":"done","data":{"text": full}} at the end.
    Blocking /chat stays available as the non-streaming fallback.
    """
    _validate_turn_sizes(req.message, req.conversation)
    _enforce_token_budget(user_id)
    config = make_config(user_id, req.thread_id)
    state = chat_state(req.message, req.conversation)

    def generate():
        """Yield NDJSON token deltas from chat_node's stream writer."""
        usage.set_current_user(user_id)
        parts: list[str] = []
        start = time.perf_counter()
        ttft_ms: float | None = None
        try:
            for event in graph.stream(
                state, config=config, stream_mode="custom"
            ):
                if event.get("node") == "chat" and event.get("status") == "delta":
                    text = str((event.get("data") or {}).get("text", ""))
                    if text:
                        if ttft_ms is None:
                            ttft_ms = round((time.perf_counter() - start) * 1000, 2)
                        parts.append(text)
                yield json.dumps(event, default=str) + "\n"
            done = {
                "node": "chat",
                "status": "done",
                "data": {"text": "".join(parts)},
            }
            if ttft_ms is not None:
                done["data"]["ttft_ms"] = ttft_ms
                done["data"]["total_ms"] = round(
                    (time.perf_counter() - start) * 1000, 2
                )
            yield json.dumps(done, default=str) + "\n"
        except Exception:
            logger.exception("/chat/stream failed")
            yield json.dumps(
                {
                    "node": "chat",
                    "status": "done",
                    "data": {"text": "".join(parts), "error": True},
                },
                default=str,
            ) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.post("/plan")
@limiter.limit("10/minute")
def plan(req: PlanRequest, request: Request, user_id: str = Depends(require_user)):
    """
    Full 4-node planning pipeline.
    Uses plan_state so router goes directly to planner_node.
    Frontend passes full conversation as context.
    Returns plan, cost, edges, and prd in a single response.
    """
    _validate_turn_sizes(req.message, req.conversation)
    _enforce_token_budget(user_id)
    config = make_config(user_id, req.thread_id)
    context = req.conversation if req.conversation else req.message

    try:
        start = time.perf_counter()
        result = graph.invoke(plan_state(context), config=config)
        total_ms = round((time.perf_counter() - start) * 1000, 2)
        agents = {
            name: {
                "success": bool((result.get(key) or {}).get("success")),
                "latency_ms": (result.get(key) or {}).get("latency_ms"),
            }
            for name, key in (
                ("planner", "planner_result"),
                ("cost", "cost_result"),
                ("edge_case", "edge_case_result"),
                ("doc", "doc_result"),
            )
        }
        agent_latencies = [
            a["latency_ms"] for a in agents.values() if a.get("latency_ms") is not None
        ]
        cost_ms = agents["cost"]["latency_ms"] or 0.0
        edge_ms = agents["edge_case"]["latency_ms"] or 0.0
        parallel_ms = max(cost_ms, edge_ms)
        sequential_est_ms = cost_ms + edge_ms
        overhead_ms = round(
            total_ms - sum(agent_latencies), 2
        ) if agent_latencies else None
        timing = {
            "total_ms": total_ms,
            "parallel_ms": parallel_ms,
            "sequential_est_ms": sequential_est_ms,
            "overhead_ms": overhead_ms,
        }
        logger.info(
            "plan_run total_ms=%s overhead_ms=%s parallel_ms=%s agents=%s",
            total_ms,
            overhead_ms,
            parallel_ms,
            {k: v["latency_ms"] for k, v in agents.items()},
        )
        return {
            "plan": result.get("plan", ""),
            "cost": result.get("cost", ""),
            "edges": result.get("edges", ""),
            "prd": result.get("prd", ""),
            "agents": agents,
            "timing": timing,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("/plan failed")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/plan/stream")
@limiter.limit("10/minute")
def plan_stream(
    req: PlanRequest, request: Request, user_id: str = Depends(require_user)
):
    """
    Streaming version of the planning pipeline (NDJSON).
    Emits per-node progress events from supervisor wrappers:
    {"node": "planner"|"cost"|"edge_case"|"doc", "status": "started"|"done", "data"}.
    Blocking /plan stays available as the non-streaming fallback.
    """
    _validate_turn_sizes(req.message, req.conversation)
    _enforce_token_budget(user_id)
    config = make_config(user_id, req.thread_id)
    context = req.conversation if req.conversation else req.message

    def generate():
        """Yield one NDJSON progress event per supervisor stream writer call."""
        usage.set_current_user(user_id)
        for event in graph.stream(
            plan_state(context), config=config, stream_mode="custom"
        ):
            yield json.dumps(event, default=str) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.post("/memory/save")
def save_memory(req: SaveRequest, user_id: str = Depends(require_user)):
    """
    Saves a session conversation to long-term memory.
    Called at session end (logout or new project).
    """
    _enforce_token_budget(user_id)
    try:
        msgs = [
            (
                HumanMessage(content=m.content)
                if m.role == "user"
                else AIMessage(content=m.content)
            )
            for m in req.messages
        ]
        summarize_and_save(msgs, user_id, "advisor")
        return {"status": "saved"}
    except Exception:
        logger.exception("/memory/save failed")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/memory")
def get_memory(user_id: str = Depends(require_user)):
    """Returns all stored long-term memory entries for the authenticated user."""
    mems = list_memories(user_id)
    return {"memories": mems}


@app.get("/me")
def me(user_id: str = Depends(require_user)):
    """Returns the authenticated user id and public.profiles row when present."""
    return {"id": user_id, "profile": get_profile(user_id)}


@app.post("/plan/export")
@limiter.limit("10/minute")
def plan_export(
    req: ExportRequest, request: Request, user_id: str = Depends(require_user)
):
    """Render the four result sections as a downloadable PDF."""
    _validate_export_sizes(req)
    logger.info("PDF export | user=%s", user_id)
    try:
        pdf_bytes = generate_pdf(req.plan, req.cost, req.edges, req.prd, req.idea)
    except HTTPException:
        raise
    except Exception:
        logger.exception("/plan/export failed")
        raise HTTPException(status_code=500, detail="Internal server error")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=project_brief.pdf"},
    )
