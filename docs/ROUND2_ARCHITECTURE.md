# Shelfward Round 2 — Architecture Overview

## 1. System Architecture Diagram

```
  Streaming Token w_t
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Perception & Normalization (`files/agent_core.py`)                     │
│  _preprocess(): PUNCT/emoji strip, Devanagari map, glued sizes (9uk,    │
│  W32, 28-inch, size:M, (m)), compound tokens                            │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Belief & Uncertainty State (`files/agent_core.parse` + `files/lex.py`) │
│  - Restart cues ('start over') & explicit slot retractions ('skip X')   │
│  - Longest-phrase + synonym + interrupted compound colour guard         │
│  - English/Hindi number & fraction grammar + min/max price bounds       │
│  - Length-indexed Difflib fuzzy matcher (bucketed Counter pre-filter)   │
│  - Hazard flags: pending, open_corr, tail_hazard, ambiguous,            │
│    low_confidence -> calibrated scalar confidence                       │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │  (slots, meta)
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Sequential Decision & Budget Policy (`files/my_agent.Agent`)           │
│  1. Emit live {"filters": slots, "confidence": conf}                    │
│  2. Block & reset uniq_at if hard_hazard (pending|open_corr|low_conf)   │
│  3. If len(slots) >= MIN_SLOTS (4): cached/budgeted tools.search(k=50), │
│     narrower filter sets answered locally from earlier complete lists   │
│  4. Require unique match (len==1), !tail_hazard, and DELAY (1) word     │
│  5. Post-commit: continue monitoring for would_be_contradictions        │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ end of request -> finish()
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Final Verification & Backoff (`Agent.finish()`)                        │
│  Re-parse full self.words -> verify against cache or search(query, f)   │
│  Hierarchical relaxation: None -> min_price -> max_price -> size ->     │
│  brand -> colour -> category                                            │
└─────────────────────────────────────────────────────────────────────────┘
```

## 2. Module Responsibilities & Isolation Boundaries

| Module | Layer | Responsibility | Runtime Catalogue Read? |
|---|---|---|---|
| `files/lex.py` | Domain Lexicon | Builds closed attribute vocabularies (`CATEGORIES`, `BRANDS`, `COLOURS`, `SIZES`, `CATEGORY_VALID_SIZES`) once at import, then releases `_CAT`; holds static synonym/Hindi/number maps | Import time only (`del _CAT`) |
| `files/agent_core.py` | Perception & Belief | Stateless incremental prefix parser emitting `(slots, meta)` | No |
| `files/my_agent.py` | Policy & Execution | `Agent(tools, delay, min_slots, max_wasted_searches, use_semantic_fallback)` state machine, query cache, budget guard, `finish()` backoff | No (`tools.search` only) |
| `files/semantic_fallback.py` | Optional Fallback | Disabled by default (`SHELFWARD_SEMANTIC_FALLBACK=1`); cached char n-gram / optional embedding mapper | Vocabulary labels only |
| `files/search.py` & `evaluate.py` | Frozen Harness | Catalogue index, exact filter + keyword-overlap tie-break, `Tools` counter, `BaselineAgent`, scoring formula | Yes |
| `demo/explain.py` | Read-Only Explainer | Mirrors `agent_core.parse()` spans, normalization rules, fuzzy scores, and number parse trees (prefix-parity tested) | No |
| `demo/traced_agent.py` | Read-Only Tracer | Wraps `my_agent.Agent` with `TracedTools` for microsecond stage breakdowns, gate verdicts, and SKU field indexing | Visualization only |
| `demo/app.py` | FastAPI Backend | Exposes `/api/simulate`, `/api/funnel`, `/api/benchmark`, `/api/trace`, `/api/baseline`, `/api/dev_requests`, `/api/catalogue_summary`, `/api/mutate`, `/api/eval_run` | UI endpoints only |

## 3. Agent & API Contracts
- **`Agent` Interface**: `__init__(tools, delay=1, min_slots=4, max_wasted_searches=4, use_semantic_fallback=False)`, `start(request_id)`, `observe(word) -> {"filters": dict, "confidence": float, ["commit": pid]}`, `finish() -> Optional[pid]`.
- **Scoring Alignment**: Per-request score `(0.4 + 0.6 * earliness if correct else 0) - 1.0 * wrong_commits - 0.02 * min(wasted, 10)` drives every threshold toward abstaining under ambiguity (`-1.0 / +0.6` break-even probability `p < 0.130`).
- **Demo Parity & Toggle**: `/api/simulate` calls `files/my_agent.Agent` directly; `?viz=0` disables all extended **Under the hood** telemetry while preserving core stage layout and responses.

## 4. Configuration Reference
- `delay` (`DELAY = 1`, env `SHELFWARD_DELAY`): Minimum non-hazard tokens a unique product state must survive before commitment (`0..3`).
- `min_slots` (`MIN_SLOTS = 4`, env `SHELFWARD_MIN_SLOTS`): Minimum extracted constraints required before spending a streaming search (`1..5`).
- `max_wasted_searches` (`MAX_WASTED_SEARCHES = 4`, env `SHELFWARD_MAX_WASTED_SEARCHES`): Cap on exploratory streaming lookups per request (`0..10`; final verification in `finish()` runs cleanly outside streaming exploration cap and reuses cache).
- `SHELFWARD_SEMANTIC_FALLBACK` (`"0"` default): Set `"1"` to enable optional cached out-of-lexicon semantic mapping.
