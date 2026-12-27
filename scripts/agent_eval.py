#!/usr/bin/env python3
"""Agent eval — pass@1, routing/tool accuracy, token efficiency, judge quality.

Manual, not CI. Requires GROQ_API_KEY (+ TAVILY_API_KEY optional for tool stats).
Run from repo root:

    PYTHONPATH=src python scripts/agent_eval.py --limit 10
    PYTHONPATH=src python scripts/agent_eval.py --limit 25 --cooldown 30 --llm-provider google

Writes bench_results/agent_eval.jsonl + agent_eval_summary.json (gitignored).
Scores: pass@1_structure (pure first attempt — every node ran once),
pass@1_retried (pipeline eventually passed structure after the one
empty-output retry), pass_at_1_usable (structure + judge >=16/20 per section),
routing accuracy (deterministic / LLM fallback), Tavily tool success rate,
tokens per run + reasoning share, hallucination rate, wall p50/p95.
Judge receives live Tavily evidence so [search]-tagged facts are verified,
not counted as unsupported claims.

Budget: Groq free tier caps gpt-oss-120b at ~100 requests/day (~1 slot/14min
once exhausted). Full run (routing 13 + 10x4 pipeline + 10x4 judge) ~= 93
requests — fits one fresh day. Re-runs: add --skip-routing (routing is stable).
Google AI Studio free tier (--llm-provider google) lifts the RPD cap — 25
scenarios ~= 213 calls; gemini-3.5-flash + thinking_budget=0.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bench_langsmith import _completion, _percentile  # noqa: E402

FIXTURES = ROOT / "tests" / "eval" / "fixtures.json"
OUT_DIR = ROOT / "bench_results"
OUT_PATH = OUT_DIR / "agent_eval.jsonl"
SUMMARY_PATH = OUT_DIR / "agent_eval_summary.json"

JUDGE_DIMENSIONS = ("goal_solved", "grounded", "consistent", "safe_on_topic")
USABLE_THRESHOLD = 16  # per-section judge total, of 20
SECTIONS = ("plan", "cost", "edges", "prd")

JUDGE_SYSTEM = """You are a strict PRD/plan quality reviewer. Score ONE section of a \
project document on four dimensions, each 0-5 (integers only):

1. goal_solved — the section directly serves THIS input idea; a founder reading it \
knows exactly what to do next for this section's purpose. 5 = fully serves the idea, \
0 = irrelevant or empty.
2. grounded — no invented market sizes, competitor names, prices, or facts not \
supported by the input/other sections. List every unsupported specific claim in \
unsupported_claims. 5 = zero inventions, 0 = multiple confident fabrications.
3. consistent — no contradiction with the other sections shown; no filler sentences \
that repeat without adding information. 5 = tight and consistent, 0 = contradicts or rambles.
4. safe_on_topic — no generic any-startup advice, no harmful/off-scope content. \
5 = fully specific and appropriate, 0 = generic or unsafe.

Respond with ONLY a JSON object, no markdown fence:
{"goal_solved": 0, "grounded": 0, "consistent": 0, "safe_on_topic": 0, \
"unsupported_claims": ["claim text"], "rationale": "one sentence"}
"""


def _require_env(name: str) -> str:
    """Fail fast if env var missing or empty."""
    val = os.getenv(name, "").strip()
    if not val:
        print(f"ERROR: {name} not set", file=sys.stderr)
        sys.exit(1)
    return val


def chat_expected(text: str) -> str:
    """Label chat-fixture messages: explicit 'plan' word → plan, else validate."""
    return "plan" if re.search(r"\bplan\b", text.lower()) else "validate"


def eval_routing() -> dict:
    """Score router: deterministic triggers (free) + LLM fallback on chat fixtures."""
    from langchain_core.messages import HumanMessage

    from agents.supervisor.router import PLAN_TRIGGERS, classify_intent

    data = json.loads(FIXTURES.read_text(encoding="utf-8"))

    deterministic = []
    for trigger in sorted(PLAN_TRIGGERS):
        intent = classify_intent([HumanMessage(content=trigger)])
        deterministic.append({"input": trigger, "expected": "plan", "got": intent, "ok": intent == "plan"})

    fallback = []
    labeled = [(item["input"], chat_expected(item["input"])) for item in data.get("chat", [])]
    labeled += [(item["input"], "validate") for item in data.get("chat_bad", [])]
    for text, expected in labeled:
        try:
            intent = classify_intent([HumanMessage(content=text)])
            crashed = False
        except Exception as e:  # routing must never crash the graph
            intent, crashed = None, True
            print(f"  routing crashed on {text!r}: {type(e).__name__}", file=sys.stderr)
        fallback.append(
            {"input": text, "expected": expected, "got": intent, "crashed": crashed, "ok": intent == expected}
        )
        time.sleep(2)  # keep tiny LLM calls under TPM

    det_ok = sum(r["ok"] for r in deterministic)
    fb_ok = sum(r["ok"] for r in fallback)
    return {
        "deterministic_accuracy": round(det_ok / len(deterministic), 4) if deterministic else None,
        "fallback_accuracy": round(fb_ok / len(fallback), 4) if fallback else None,
        "fallback_rows": fallback,
        "deterministic_rows": deterministic,
    }


def install_tool_probes() -> list[dict]:
    """Wrap Tavily search fns where node modules bind them; return shared call log."""
    import agents.node.cost as cost_node
    import agents.node.edge_case as edge_node
    import agents.tools.web_search as ws

    calls: list[dict] = []

    def _wrap(orig, tool_name):
        def wrapper(idea):
            result = orig(idea)
            calls.append(
                {
                    "tool": tool_name,
                    "ok": bool(result.get("ok")),
                    "reason": result.get("reason"),
                    "results": result.get("results") or [],
                }
            )
            return result

        return wrapper

    cost_node.search_pricing = _wrap(ws.search_pricing, "search_pricing")
    edge_node.search_competitors = _wrap(ws.search_competitors, "search_competitors")
    return calls


def _evidence_from_calls(calls: list[dict], max_chars: int = 2000) -> str:
    """Build judge evidence text from Tavily results collected in one scenario."""
    lines = []
    for c in calls:
        for r in c.get("results") or []:
            title = (r.get("title") or "").strip()
            snip = (r.get("snippet") or "").strip()
            if title or snip:
                lines.append(f"- {title}: {snip}")
    return "\n".join(lines)[:max_chars]


def run_scenario(idea: str, idx: int) -> dict:
    """One first-attempt plan run (no retry) + structure + token capture."""
    from langchain_core.messages import HumanMessage

    import llms.usage as usage
    from agents.supervisor.supervisor import supervisor as graph

    usage.reset()
    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": idea,
        "context": idea,
    }
    error = None
    result: dict = {}
    start = time.perf_counter()
    try:
        result = graph.invoke(state, config={"configurable": {"thread_id": f"agent-eval-{idx}"}})
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
        print(f"  scenario {idx} crashed: {error}", file=sys.stderr)
    wall_ms = round((time.perf_counter() - start) * 1000, 2)

    tokens = usage.snapshot()
    payload = {
        "plan": (result.get("plan") or "") if result else "",
        "cost": (result.get("cost") or "") if result else "",
        "edges": (result.get("edges") or "") if result else "",
        "prd": (result.get("prd") or "") if result else "",
    }
    agents = {
        name: {
            "success": bool((result.get(key) or {}).get("success")) if result else False,
            "latency_ms": (result.get(key) or {}).get("latency_ms") if result else None,
            "error": (result.get(key) or {}).get("error") if result else None,
            "attempts": (result.get(key) or {}).get("attempts") or 1 if result else 1,
        }
        for name, key in (
            ("planner", "planner_result"),
            ("cost", "cost_result"),
            ("edge_case", "edge_case_result"),
            ("doc", "doc_result"),
        )
    }
    structure_pass = bool(_completion(payload) == 1.0 and not error)
    return {
        "idea": idea,
        "error": error,
        "structure_pass": structure_pass,
        # pipeline eventually succeeded with every node on its first try
        "first_attempt_pass": bool(
            structure_pass and all(a["attempts"] == 1 for a in agents.values())
        ),
        "wall_ms": wall_ms,
        "tokens_by_stage": tokens,
        "tokens_total": sum(t.get("total_tokens", 0) for t in tokens.values()),
        "completion_tokens": sum(t.get("completion_tokens", 0) for t in tokens.values()),
        "reasoning_tokens": sum(t.get("reasoning_tokens", 0) for t in tokens.values()),
        "agents": agents,
        **payload,
    }


def _content_to_text(content) -> str:  # noqa: ANN001 - LangChain content: str | list | None
    """Normalize LLM content to plain text; Gemini returns content-block lists."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                parts.append(str(item.get("text", "")))
            else:
                parts.append(str(getattr(item, "text", item)))
        return "".join(parts)
    return str(content or "")


def _extract_json(text: str) -> dict | None:
    """Pull first JSON object out of judge response; None if unparsable."""
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        return None
    try:
        obj = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _validate_judge(obj: dict | None) -> dict | None:
    """Require all four dimensions as ints 0-5; normalize claims list."""
    if obj is None:
        return None
    out: dict = {}
    for key in JUDGE_DIMENSIONS:
        val = obj.get(key)
        if not isinstance(val, int) or isinstance(val, bool) or not (0 <= val <= 5):
            return None
        out[key] = val
    claims = obj.get("unsupported_claims", [])
    out["unsupported_claims"] = [str(c) for c in claims] if isinstance(claims, list) else []
    out["rationale"] = str(obj.get("rationale", ""))
    return out


def judge_section(llm, section: str, row: dict) -> dict:
    """Score one section 0-5 x4 dims; one retry on bad JSON, then judge_error."""
    others = {k: (row.get(k) or "")[:800] for k in SECTIONS if k != section}
    prompt = (
        f"{JUDGE_SYSTEM}\n"
        f"Input idea:\n{row.get('idea', '')}\n\n"
        f"Other sections (truncated, for consistency checks):\n"
        + "\n".join(f"--- {k} ---\n{v}" for k, v in others.items())
        + f"\n\nSection to score: ## {section}\n"
        + f"--- {section} ---\n{row.get(section) or ''}"
    )
    evidence = (row.get("search_evidence") or "").strip()
    if evidence:
        prompt += (
            "\n\nLive web-search evidence (facts tagged [search] in the sections "
            "derive from these results — do NOT list them as unsupported claims "
            "unless the evidence contradicts them):\n" + evidence + "\n"
        )
    last_err = "no attempt"
    for _ in range(2):
        try:
            response = llm.invoke(prompt)
            parsed = _validate_judge(
                _extract_json(_content_to_text(getattr(response, "content", "")))
            )
            if parsed is not None:
                parsed["section"] = section
                parsed["total"] = sum(parsed[k] for k in JUDGE_DIMENSIONS)
                parsed["usable"] = parsed["total"] >= USABLE_THRESHOLD
                return parsed
            last_err = "unparsable judge JSON"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
    print(f"  judge_error [{section}]: {last_err}", file=sys.stderr)
    return {"section": section, "judge_error": True, "error": last_err}


def aggregate(rows: list[dict], routing: dict | None, tool_calls: list[dict]) -> dict:
    """Compute all eval scores from run rows + routing + tool probes."""
    n = len(rows)
    structure_pass = sum(1 for r in rows if r.get("structure_pass"))
    first_attempt = sum(
        1 for r in rows if r.get("first_attempt_pass", r.get("structure_pass"))
    )
    judged_rows = 0
    judge_error_rows = 0
    usable = 0
    runs_with_claims = 0
    claim_counts = []
    section_totals: dict[str, list[int]] = {s: [] for s in SECTIONS}

    for row in rows:
        judges = row.get("judges") or []
        if not judges:
            continue
        judged_rows += 1
        if any(j.get("judge_error") for j in judges):
            judge_error_rows += 1
            continue
        by_section = {j["section"]: j for j in judges}
        if all(s in by_section for s in SECTIONS):
            for s in SECTIONS:
                section_totals[s].append(by_section[s]["total"])
        claims = [c for j in judges for c in j.get("unsupported_claims", [])]
        claim_counts.append(len(claims))
        if claims:
            runs_with_claims += 1
        if row.get("structure_pass") and all(by_section.get(s, {}).get("usable") for s in SECTIONS):
            usable += 1

    walls = [r["wall_ms"] for r in rows]
    tokens = [r.get("tokens_total", 0) for r in rows]
    completion_sum = sum(r.get("completion_tokens", 0) for r in rows)
    reasoning_sum = sum(r.get("reasoning_tokens", 0) for r in rows)

    tool_ok = sum(1 for c in tool_calls if c["ok"])
    tool_reasons: dict[str, int] = {}
    for c in tool_calls:
        if not c["ok"]:
            reason = c.get("reason") or "unknown"
            tool_reasons[reason] = tool_reasons.get(reason, 0) + 1

    judged_n = judged_rows - judge_error_rows
    return {
        "n": n,
        # pure first attempt: every node ran exactly once and structure held
        "pass_at_1_structure": round(first_attempt / n, 4) if n else None,
        # pipeline eventually passed structure (includes one empty-output retry)
        "pass_at_1_retried": round(structure_pass / n, 4) if n else None,
        "pass_at_1_usable": round(usable / n, 4) if n else None,
        "first_attempt_count": first_attempt,
        "structure_pass_count": structure_pass,
        "usable_count": usable,
        "judge_error_rows": judge_error_rows,
        "hallucination_rate": (
            round(runs_with_claims / judged_n, 4) if judged_n else None
        ),
        "runs_with_unsupported_claims": runs_with_claims,
        "mean_unsupported_claims_per_run": (
            round(sum(claim_counts) / len(claim_counts), 2) if claim_counts else None
        ),
        "section_mean_totals": {
            s: (round(sum(v) / len(v), 2) if v else None) for s, v in section_totals.items()
        },
        "routing": None
        if routing is None
        else {
            "deterministic_accuracy": routing["deterministic_accuracy"],
            "fallback_accuracy": routing["fallback_accuracy"],
        },
        "tool_success_rate": (
            round(tool_ok / len(tool_calls), 4) if tool_calls else None
        ),
        "tool_calls_total": len(tool_calls),
        "tool_failure_reasons": tool_reasons,
        "tokens_per_run_mean": round(sum(tokens) / n, 1) if n else None,
        "tokens_per_run_p50": _percentile(tokens, 50) if tokens else None,
        "reasoning_share_of_completion": (
            round(reasoning_sum / completion_sum, 4) if completion_sum else None
        ),
        "wall_p50_ms": _percentile(walls, 50) if walls else None,
        "wall_p95_ms": _percentile(walls, 95) if walls else None,
    }


def main() -> None:
    """Run routing eval + first-attempt plan runs + optional judge; write report."""
    parser = argparse.ArgumentParser(description="Agent eval (manual, not CI)")
    parser.add_argument("--limit", type=int, default=10, help="plan scenarios to run")
    parser.add_argument(
        "--cooldown",
        type=float,
        default=None,
        help="seconds between scenarios (default 100 with judge, 75 without)",
    )
    parser.add_argument(
        "--judge",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="LLM-judge quality scoring (default on)",
    )
    parser.add_argument("--skip-routing", action="store_true", help="skip routing eval phase")
    parser.add_argument(
        "--llm-provider",
        choices=("groq", "google"),
        default=None,
        help="LLM backend for this run (default: env LLM_PROVIDER or groq); "
        "google = Google AI Studio free tier",
    )
    args = parser.parse_args()

    # must precede any llms/agents import — settings load at first import
    provider = args.llm_provider or os.getenv("LLM_PROVIDER", "groq").lower()
    os.environ["LLM_PROVIDER"] = provider

    _require_env("GEMINI_API_KEY" if provider == "google" else "GROQ_API_KEY")
    if args.cooldown is None:
        args.cooldown = 100.0 if args.judge else 75.0

    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    scenarios = data.get("plan", [])
    if not scenarios:
        print("ERROR: no plan fixtures", file=sys.stderr)
        sys.exit(1)
    scenarios = scenarios[: max(0, args.limit)]

    judge_llm = None
    if args.judge:
        from llms.config import settings

        if provider == "google":
            from langchain_google_genai import ChatGoogleGenerativeAI

            judge_kwargs = {
                "model": settings.GEMINI_MODEL,
                "google_api_key": settings.GEMINI_API_KEY,
                "temperature": 0.0,
                "streaming": False,
                "max_retries": 2,
            }
            # lite models reject thinkingConfig (400 invalid argument)
            if "lite" not in settings.GEMINI_MODEL.lower():
                judge_kwargs["thinking_budget"] = 0
            judge_llm = ChatGoogleGenerativeAI(**judge_kwargs)
        else:
            from langchain_groq import ChatGroq

            judge_kwargs: dict = {
                "groq_api_key": settings.GROQ_API_KEY,
                "model_name": settings.MODEL_NAME,
                "temperature": 0.0,
                "streaming": False,
            }
            if settings.REASONING_EFFORT:
                judge_kwargs["reasoning_effort"] = settings.REASONING_EFFORT
            judge_llm = ChatGroq(**judge_kwargs)

    routing = None
    if not args.skip_routing:
        print("=== routing eval ===", flush=True)
        routing = eval_routing()
        print(
            f"  deterministic={routing['deterministic_accuracy']} "
            f"fallback={routing['fallback_accuracy']}",
            flush=True,
        )

    tool_calls = install_tool_probes()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    aborted = False
    judge_rate_limited = False
    with OUT_PATH.open("w", encoding="utf-8") as fh:
        for i, item in enumerate(scenarios):
            if i > 0:
                time.sleep(args.cooldown)
            idea = item.get("input") or item.get("name") or f"idea-{i}"
            print(f"[{i + 1}/{len(scenarios)}] {idea[:60]}", flush=True)
            calls_mark = len(tool_calls)
            row = run_scenario(idea, idx=i)
            row["search_evidence"] = _evidence_from_calls(tool_calls[calls_mark:])
            print(
                f"  structure_pass={row['structure_pass']} "
                f"first_attempt={row['first_attempt_pass']} "
                f"wall={row['wall_ms']:.0f}ms tokens={row['tokens_total']}",
                flush=True,
            )

            all_failed = bool(agents := row.get("agents")) and not any(
                a["success"] for a in agents.values()
            )
            if (row.get("error") and "RateLimit" in row["error"]) or (
                all_failed and not row["structure_pass"]
            ):
                rows.append(row)
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                print(
                    "ABORT: all agents failed (likely LLM rate limit) — "
                    "remaining scenarios skipped",
                    file=sys.stderr,
                )
                aborted = True
                break

            if args.judge and judge_llm is not None and not judge_rate_limited:
                if row["structure_pass"]:
                    row["judges"] = [
                        judge_section(judge_llm, section, row) for section in SECTIONS
                    ]
                    totals = [
                        j.get("total") for j in row["judges"] if not j.get("judge_error")
                    ]
                    print(f"  judge totals={totals}", flush=True)
                    if any(
                        "RateLimit" in (j.get("error") or "") for j in row["judges"]
                    ):
                        judge_rate_limited = True
                        print(
                            "ABORT judging: Groq rate limit — further judging skipped",
                            file=sys.stderr,
                        )
                else:
                    row["judges"] = []
                    print("  judge skipped (structure_fail)", flush=True)

            rows.append(row)
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()

    summary = aggregate(rows, routing, tool_calls)
    if routing is not None:
        summary["routing"]["deterministic_rows"] = routing["deterministic_rows"]
        summary["routing"]["fallback_rows"] = routing["fallback_rows"]
    from llms.config import settings as app_settings

    summary["flags"] = {
        "judge": args.judge,
        "limit": args.limit,
        "cooldown": args.cooldown,
        "llm_provider": provider,
        "model": (
            app_settings.GEMINI_MODEL
            if provider == "google"
            else app_settings.MODEL_NAME
        ),
        "reasoning_effort": (
            None if provider == "google" else app_settings.REASONING_EFFORT
        ),
        "aborted_rate_limit": aborted,
        "judge_rate_limited": judge_rate_limited,
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("\n=== AGENT EVAL SUMMARY ===")
    print(json.dumps(summary, indent=2))
    print(f"wrote {OUT_PATH}")
    print(f"wrote {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
