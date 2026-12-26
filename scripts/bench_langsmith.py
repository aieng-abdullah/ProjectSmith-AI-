#!/usr/bin/env python3
"""One-shot LangSmith bench: completion % + plan latency (manual, not CI).

Requires:
  GROQ_API_KEY       — live model
  LANGSMITH_API_KEY  — LangSmith project upload
  PYTHONPATH=src     — run from repo root:
    PYTHONPATH=src python scripts/bench_langsmith.py

Writes JSONL to bench_results/ (gitignored) and prints aggregate stats.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)
sys.path.insert(0, str(ROOT / "src"))

FIXTURES = ROOT / "tests" / "eval" / "fixtures.json"
OUT_DIR = ROOT / "bench_results"
OUT_PATH = OUT_DIR / "langsmith_bench.jsonl"

PLAN_HEADERS = ("## Assumptions", "## Phases", "## Scope", "## First 5 steps")
COST_HEADERS = ("## One-time", "## Monthly", "## Free-tier path", "## Total (3 months)")
PRD_HEADERS = (
    "## Summary",
    "## Problem",
    "## Assumptions",
    "## Requirements",
    "## Phases",
    "## Cost",
    "## Risks",
    "## Non-goals",
    "## Open questions",
)


def _require_env(name: str) -> str:
    """Fail fast if env var missing or empty."""
    val = os.getenv(name, "").strip()
    if not val:
        print(f"ERROR: {name} not set", file=sys.stderr)
        sys.exit(1)
    return val


def _normalize(text: str) -> str:
    """Fold unicode lookalikes so header matching survives model typography."""
    return (
        text.replace("\u2010", "-")
        .replace("\u2011", "-")
        .replace("\u2012", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2015", "-")
        .replace("\u202f", " ")
        .replace("\u00a0", " ")
    )


def _headers_ok(text: str, headers: tuple[str, ...]) -> bool:
    """Case-insensitive header presence check (unicode-folded)."""
    low = _normalize(text).lower()
    return all(h.lower() in low for h in headers)


def _edge_ok(text: str) -> bool:
    """≥6 risks with severity/likelihood/mitigation/trigger fields."""
    if text.count("**Risk") < 6:
        return False
    return all(
        f in text
        for f in ("**Severity:**", "**Likelihood:**", "**Mitigation:**", "**Trigger signal:**")
    )


def _completion(payload: dict) -> float:
    """1.0 if all four sections present and non-empty with structure; else 0.0."""
    plan = payload.get("plan") or ""
    cost = payload.get("cost") or ""
    edges = payload.get("edges") or ""
    prd = payload.get("prd") or ""
    if not all((plan.strip(), cost.strip(), edges.strip(), prd.strip())):
        return 0.0
    if not _headers_ok(plan, PLAN_HEADERS):
        return 0.0
    if not _headers_ok(cost, COST_HEADERS):
        return 0.0
    if not _edge_ok(edges):
        return 0.0
    if not _headers_ok(prd, PRD_HEADERS):
        return 0.0
    return 1.0


def run_target(idea: str, idx: int = 0) -> dict:
    """Run plan graph once; return sections + timing + agent scorecard."""
    from langchain_core.messages import HumanMessage

    from agents.supervisor.supervisor import supervisor as graph

    # Trigger phrase routes to plan path; idea/context carry the real brief.
    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": idea,
        "context": idea,
    }

    start = time.perf_counter()
    # Unique thread_id per run — shared id leaks prior state via MemorySaver.
    result = graph.invoke(state, config={"configurable": {"thread_id": f"bench-{idx}"}})
    total_ms = round((time.perf_counter() - start) * 1000, 2)

    def _lat(key: str) -> float:
        return (result.get(key) or {}).get("latency_ms") or 0.0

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
    cost_ms, edge_ms = _lat("cost_result"), _lat("edge_case_result")
    payload = {
        "idea": idea,
        "plan": result.get("plan") or "",
        "cost": result.get("cost") or "",
        "edges": result.get("edges") or "",
        "prd": result.get("prd") or "",
        "agents": agents,
        "timing": {
            "total_ms": total_ms,
            "parallel_ms": max(cost_ms, edge_ms),
            "sequential_est_ms": cost_ms + edge_ms,
        },
    }
    payload["completion"] = _completion(payload)
    payload["partial_fail"] = any(not a["success"] for a in agents.values())
    payload["fallback_recovered"] = payload["partial_fail"] and payload["completion"] == 1.0
    return payload


def _percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile (p in 0..100)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, int(round(p / 100 * (len(ordered) - 1)))))
    return ordered[k]


def aggregate(rows: list[dict]) -> dict:
    """Compute completion, latency percentiles, parallel speedup, fallback rate."""
    totals = [r["timing"]["total_ms"] for r in rows]
    completions = [r["completion"] for r in rows]
    speedups = []
    for r in rows:
        p = r["timing"]["parallel_ms"]
        s = r["timing"]["sequential_est_ms"]
        if s > 0:
            speedups.append(1.0 - (p / s))
    partials = [r for r in rows if r["partial_fail"]]
    recovered = [r for r in rows if r.get("fallback_recovered")]
    return {
        "n": len(rows),
        "completion_rate": round(sum(completions) / len(rows), 4) if rows else 0.0,
        "p50_total_ms": round(_percentile(totals, 50), 2),
        "p95_total_ms": round(_percentile(totals, 95), 2),
        "mean_parallel_speedup": round(sum(speedups) / len(speedups), 4) if speedups else 0.0,
        "partial_fail_count": len(partials),
        # None when no failures observed — recovery path untested by this run
        "fallback_recovery_rate": (
            round(len(recovered) / len(partials), 4) if partials else None
        ),
    }


def main() -> None:
    """Run bench over plan fixtures; write JSONL; print summary; optional LangSmith."""
    parser = argparse.ArgumentParser(description="LangSmith plan bench (manual, not CI)")
    parser.add_argument(
        "--limit", type=int, default=None,
        help="max scenarios (Groq free tier: ~4 requests + ~7k tokens each)",
    )
    parser.add_argument(
        "--cooldown", type=float, default=75.0,
        help="seconds between scenarios; 75s keeps ~7k tok burst under 8k TPM",
    )
    args = parser.parse_args()

    _require_env("GROQ_API_KEY")
    ls_key = os.getenv("LANGSMITH_API_KEY", "").strip()

    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    scenarios = data.get("plan", [])
    if not scenarios:
        print("ERROR: no plan fixtures", file=sys.stderr)
        sys.exit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    aborted = False
    with OUT_PATH.open("w", encoding="utf-8") as fh:
        for i, item in enumerate(scenarios):
            if args.limit is not None and i >= args.limit:
                break
            if i > 0:
                time.sleep(args.cooldown)
            idea = item.get("input") or item.get("name") or f"idea-{i}"
            print(f"[{i+1}/{args.limit or len(scenarios)}] {idea[:60]}", flush=True)
            row = run_target(idea, idx=i)
            if any(not a["success"] for a in row["agents"].values()):
                # Error marker = LLM failure (often 429). Retry once after a pause.
                print("  agent failure — retrying once in 60s", flush=True)
                time.sleep(60)
                row = run_target(idea, idx=i)
                if any(not a["success"] for a in row["agents"].values()):
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fh.flush()
                    print(
                        "ERROR: still failing after retry — daily rate cap "
                        "likely hit; aborting (remaining rows skipped)",
                        file=sys.stderr,
                    )
                    aborted = True
                    break
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            rows.append(row)

    if not rows:
        print("ERROR: no successful rows", file=sys.stderr)
        sys.exit(1)

    summary = aggregate(rows)
    summary_path = OUT_DIR / "langsmith_bench_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("\n=== BENCH SUMMARY ===")
    print(json.dumps(summary, indent=2))
    print(f"wrote {OUT_PATH}")
    print(f"wrote {summary_path}")

    if aborted:
        # Skip LangSmith upload — target() would re-run scenarios and burn quota.
        sys.exit(1)

    if ls_key:
        # Optional: upload as LangSmith experiment (best-effort; bench already local).
        try:
            from langsmith import evaluate

            def target(idea: str) -> dict:
                return run_target(idea, idx=0)

            def completion_evaluator(run: dict) -> dict:
                return {"key": "completion", "score": run.get("completion", 0.0)}

            def latency_evaluator(run: dict) -> dict:
                return {
                    "key": "total_ms",
                    "score": (run.get("timing") or {}).get("total_ms", 0.0),
                }

            # Only re-upload ideas already benched — never re-run the full set.
            ideas = [
                s.get("input", s.get("name", ""))
                for s in scenarios[: len(rows)]
            ]
            evaluate(
                target,
                data=ideas,
                evaluators=[completion_evaluator, latency_evaluator],
                experiment_prefix="projectsmith-plan-bench",
                upload_results=True,
            )
            print("LangSmith experiment uploaded.")
        except Exception as e:
            print(f"LangSmith upload skipped/failed: {type(e).__name__}: {e}", file=sys.stderr)
    else:
        print("LANGSMITH_API_KEY not set — local JSONL only (fine).")


if __name__ == "__main__":
    main()
