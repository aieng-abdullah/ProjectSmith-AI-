# Agent Eval — Results, Scores & Improvement Plan

Manual eval (`scripts/agent_eval.py`), never CI. Raw data: `bench_results/agent_eval_summary.json` + `agent_eval.jsonl` (gitignored).

---

## 1. Run metadata

| Field | Value |
|---|---|
| Date | 2026-12-29 (run 5 — P1 corrected scores) |
| Command | `GEMINI_MODEL=gemini-3.5-flash-lite PYTHONPATH=src python scripts/agent_eval.py --limit 25 --cooldown 30 --llm-provider google` |
| Scenarios | 25 plan fixtures (all of `tests/eval/fixtures.json` → `plan`) |
| Judge | on — 4 sections × 4 dims × 0–5, usable ≥16/20 |
| LLM provider | `google` (Google AI Studio free tier) |
| Model | `gemini-3.5-flash-lite` (thinking off; free-tier lite quota bucket) |
| Search | Tavily (`TAVILY_API_KEY` in `.env`), `search_depth=basic` |
| Abort | none — full run completed (`aborted_rate_limit=false`, `judge_rate_limited=false`) |
| Duration | ~30 min (cooldown 30s × 24 + routing + judge) |
| Suite gates | 207 pytest green · `ruff check src/ scripts/` green |

### Why this model (quota findings, live 2026-12-27)
- `gemini-3.5-flash` / `gemini-3.6-flash`: free tier **20 req/day** (billed in the 3.6 bucket) — exhausted mid-run; retry 19h.
- **`gemini-3.5-flash-lite`: 500 req/day** (confirmed via 429 `quotaValue: 500`) — separate bucket from flash. One full 25-scenario + judge run ≈370 calls fits; **two full runs in one day do not**.
- `thinkingConfig` → `400 invalid argument` on lite; code omits `thinking_budget` when model name contains `lite` (`src/llms/model.py`).
- Groq free tier (`gpt-oss-120b`, 100 req/day) remains the prod default; `--llm-provider groq` reproduces prod numbers on a fresh day.

> **Scores below are run 5 (2026-12-29, post-P1)** — first full re-run after judge-evidence + node-retry shipped in `a0bd71e`. Run 3 (pre-P1) numbers kept in §7 for comparison.

## 2. Score families (the four goals)

| Family | Metric | Score |
|---|---|---|
| **Task success** | `pass_at_1_structure` (headers + non-empty, first attempt, no retry) | **0.44** (11/25) — dragged by Gemini 503 storms; see note |
| **Task success** | `pass_at_1_retried` (structure after the one allowed retry) | **0.92** (23/25) |
| **Task success** | `pass_at_1_usable` (structure + every section judge ≥16/20) | **0.92** (23/23 judged rows passed) |
| **Tool / routing** | `routing.deterministic_accuracy` (7 known triggers) | **1.00** |
| **Tool / routing** | `routing.fallback_accuracy` (13 LLM-labeled chat msgs) | **0.9231** (12/13) |
| **Tool / routing** | `tool_success_rate` (Tavily probes) | **1.00** (58/58, zero failures) |
| **Trajectory / tokens** | `tokens_per_run_mean` / p50 | **9947.9** / 10163 |
| **Trajectory / tokens** | `reasoning_share_of_completion` | **0.0** (lite has no reasoning tokens — metric N/A for this model) |
| **Trajectory / tokens** | `wall_p50_ms` / `wall_p95_ms` | **27 463** / **33 777** |
| **Hallucination** | `hallucination_rate` (runs w/ ≥1 unsupported claim ÷ judged runs) | **0.1304** (3/23) — was 0.4211 pre-P1 |
| **Hallucination** | `mean_unsupported_claims_per_run` | **0.13** (was 0.63) |

**Run-5 caveats:** first-attempt structure dropped 0.76 → 0.44 because Gemini `503 UNAVAILABLE` spikes hit mid-run — the new retry absorbed every one (`attempt 1 failed — retrying once` in log), so `pass_at_1_retried` 0.92 ≈ the predicted ~0.90. Wall times also inflated by 503 retries (p50 15.1s → 27.5s). Judge-evidence fix worked as predicted: hallucination 0.42 → **0.13** (expected ~0.10).

### Judge section means (of 20)

| plan | cost | edges | prd |
|---|---|---|---|
| **20.00** | **20.00** | **19.91** | **19.91** |

Ceiling-adjacent: judge sees structure + internal consistency as near-perfect; differentiation comes almost entirely from the hallucination dimension (see §4).

---

## 3. Per-agent reliability (run 3, n=25)

| Agent | Success | Median latency | Failures |
|---|---|---|---|
| planner | 22/25 | 4 345 ms | 3 |
| cost | 24/25 | 3 010 ms | 1 |
| edge_case | **25/25** | 4 461 ms | 0 |
| doc | 23/25 | 4 834 ms | 2 |

### The 6 structure fails (first attempt)

| Idea | Failed node | Wall |
|---|---|---|
| volunteer shift scheduler | planner | 14.1 s |
| gym class booking | cost | 12.1 s |
| farmers market vendor app | doc | 11.4 s |
| language exchange matcher | planner | 13.4 s |
| roommate chore splitter | doc | 10.3 s |
| laundromat loyalty app | planner | 14.2 s |

Pattern: fails are **node-output empty/error markers**, not timeouts (wall well under p95). Lite model occasionally returns empty/error content for long planner/doc prompts. Fault tolerance held — API never 500s; graph completed every run.

---

## 4. Hallucination detail (run 3 — pre-P1 baseline)

> Run 5 (post-P1 evidence fix): flagged runs dropped 8 → **3**, mean 0.63 → **0.13** per run. Table below explains *why* the pre-P1 number was inflated.

8/19 judged runs flagged ≥1 unsupported claim. Full list:

| Idea | Claims flagged |
|---|---|
| book club discussion hub | Carrd Pro Lite $9/mo · Mailchimp $13/mo · Supabase Pro $25/mo · SendGrid $19/mo (all `[search]`) |
| tool library tracker | Namecheap .com $12 · Carrd Pro Lite $19 |
| small-shop inventory tracker | Carrd Pro Standard $19 `[search]` |
| veterinary appointment scheduler | Carrd Free tier limits `[search]` |
| neighborhood watch bulletin | Stripe 2.9% + $0.30 |
| nonprofit donation page | Stripe Connect 2.9% + $0.30 |
| pet sitting marketplace | Bubble mention in Risk 1 |
| coding bootcamp mentor board | Per Scholas / General Assembly names |

**Key insight:** 6/8 runs' claims are price/vendor facts **tagged `[search]`** — grounded in Tavily snippets the judge never sees. Judge scores them `grounded=low` by default → **inflated hallucination rate**. True fabrication (untagged invented numbers) ≈ 2/19 runs (Stripe fee typo "$30" vs "$0.30", org-name name-drops).

Routing miss (1): `help me plan my app` — label rule `\bplan\b` says `plan`, LLM fallback said `validate`. Heuristic-vs-LLM disagreement, not a product bug (chat would still be answered; plan only skipped if user relied on that phrasing).

---

## 5. What to improve next (prioritized)

### P1 — Judge grounding (fix metric honesty) — ✅ IMPLEMENTED (`a0bd71e`)
- **Done:** tool probes capture Tavily snippets per scenario → `_evidence_from_calls()` → judge prompt gets `Live web-search evidence` block with instruction not to flag `[search]` facts as unsupported unless contradicted.
- **Validated live** (P1 run, n=1 judged before quota abort): judge ran clean, prompt contained evidence.
- **Done (run 5, 2026-12-29):** full 25-scenario re-run published — `hallucination_rate` **0.4211 → 0.1304** (3/23), `mean_unsupported_claims_per_run` 0.63 → 0.13. Landed on target (~0.10).

### P1 — Structure-fail retry (raise pass@1 0.76 → ~0.90) — ✅ IMPLEMENTED (`a0bd71e`)
- **Done:** `_safe_run` retries once on empty/error output or exception; `SubAgentResult.attempts` records tries. Eval now reports:
  - `pass_at_1_structure` — **pure first attempt** (all nodes `attempts==1`), honest raw-model score
  - `pass_at_1_retried` — pipeline eventually passed structure (includes the one retry)
- **Validated live:** log shows `[cost] attempt 1 failed (empty or error cost output) — retrying once` → `attempts=2`; `first_attempt=True/False` per row.
- **Done (run 5, 2026-12-29):** new score pair published — `pass_at_1_retried` **0.92** (23/25, ≈ predicted 0.90) while `pass_at_1_structure` honest at **0.44** (11/25; run-3 level would be ~0.76 on a quiet provider day — run 5 hit Gemini 503 storms, retry absorbed every failure).

### P2 — Model ladder for eval
| Tier | Model | Use |
|---|---|---|
| smoke | `gemini-3.5-flash-lite` | PR gating, ~30 min full run, free |
| golden | `gemini-3.5-flash` (20 RPD) | 3–5 scenario spot check of hard cases |
| prod-representative | Groq `gpt-oss-120b` fresh day | headline numbers for README/portfolio (93 req budget) |

Record `flags.model` in any published number — **scores are model-specific**. Current headline (0.76) is lite; expect higher on Groq/flash.

### P2 — Router fallback prompt
- 1 miss on `help me plan my app`. Tighten fallback system prompt: "message contains the verb *plan* → plan". Cheap; fallback accuracy target ≥0.95.

### P3 — Judge ceiling effect
- Section means 19.6–20/20 → rubric too lenient for discrimination. Options: require concrete deliverables/metrics for 5s, or add a 5th dimension (`specificity`). Re-baseline after P1 evidence fix (leniency may drop naturally once judge sees real claims to challenge).

### P3 — Metric hygiene
- `reasoning_share_of_completion` = 0.0 on lite — document as N/A or emit `null` when provider=google+lite (Groq runs still populate it).
- Abort message says "likely Groq rate limit" — generalize wording (`agent_eval.py` ABORT print).
- Per-node latency table (§3) worth adding to `agent_eval_summary.json` for trend tracking.

### Do not do
- No Critic agent (Plan 2 out-of-scope stands).
- No CI wiring for judge (decision 1a — manual only).
- No e2e in repo (needs real LLM + Supabase + OAuth — smoke manually post-deploy).

---

## 6. Reproduce

```bash
# full run (free tier — lite bucket)
GEMINI_MODEL=gemini-3.5-flash-lite PYTHONPATH=src python scripts/agent_eval.py \
  --limit 25 --cooldown 30 --llm-provider google

# same-day re-run (skip already-scored routing)
GEMINI_MODEL=gemini-3.5-flash-lite PYTHONPATH=src python scripts/agent_eval.py \
  --limit 25 --cooldown 30 --llm-provider google --skip-routing

# prod-representative (fresh Groq day, 93/100 req budget)
PYTHONPATH=src python scripts/agent_eval.py --limit 10

# gates
PYTHONPATH=src python -m pytest tests/ -q     # 169
ruff check src/ scripts/
```

Expected summary keys: `pass_at_1_structure`, `pass_at_1_usable`, `routing.{deterministic,fallback}_accuracy`, `tool_success_rate`, `tokens_per_run_mean`, `reasoning_share_of_completion`, `hallucination_rate`, `wall_p50_ms`/`wall_p95_ms`, `flags.{llm_provider,model,aborted_rate_limit,judge_rate_limited}`.

---

## 7. History

| Run | Result |
|---|---|
| 2026-12-26 (smoke) | Groq RPD dead → 3 aborted rows, `[Error: Model response interrupted.]` |
| 2026-12-27 run 1 | `gemini-3.5-flash` RPD=20 exhausted after routing + 1 scenario |
| 2026-12-27 run 2 | lite pipeline ✓ but judge all-`TypeError` (Gemini content = block list) — fixed `_content_to_text` |
| **2026-12-27 run 3** | **full 25/25, judge_error=0 — results above** |
| 2026-12-27 run 4 (P1) | retry + judge-evidence code validated live (`attempts=2` fired, `first_attempt` metric logged); aborted n=4 — lite RPD=500 exhausted (500 hit after run2+run3+P1 same day). Full P1 re-run: next quota reset ~17h51m after 20:10 |
| **2026-12-29 run 5 (P1 corrected)** | **full 25/25, judge_error=0, no abort** — `pass_at_1_structure` 0.44 / `pass_at_1_retried` 0.92 / usable 0.92, hallucination **0.1304**, tool 1.0 (58/58), routing 1.0 + 0.9231. Gemini 503 storms inflated first-attempt fails + wall times (p50 27.5s); retry absorbed all |

**P1 re-run** — ✅ completed 2026-12-29 (run 5, scores above). Re-run command for future runs:
```bash
GEMINI_MODEL=gemini-3.5-flash-lite PYTHONPATH=src python scripts/agent_eval.py \
  --limit 25 --cooldown 30 --llm-provider google
# expect: pass_at_1_structure ≈0.76 (honest), pass_at_1_retried ≈0.90,
#         hallucination_rate ≈0.10 (judge now sees search evidence)
```

Commits: `b683604` (Brave→Tavily) · `5b80eb2` (provider switch) · `bac5281` (lite/thinking + judge content fixes) · `db80444` (results docs).
