# Shelfward — Round 2 Engineering Changelog

All changes made on branch `round-2-engineering` relative to tag `pre-round2-baseline` (`f3817ac`). Starter-kit files (`files/evaluate.py`, `files/search.py`, `files/catalogue.csv`, `files/dev.jsonl`) and external API contracts remain untouched.

---

## Commit-Timing & Search-Efficiency Update (December 2026)
- **`files/my_agent.py`**: purpose words (`for`, `my`, `as`, `with`) count as the confirming word; candidate lists use `k = 50` and narrower requests are answered locally (`_derive`); one "line" search once brand + category + colour are known; local ranking in `finish()` that mirrors `search` (`_rank_like_search`) with model-name tie-breaks (`_rank_by_model`); size-family retry for ambiguous category words; 3-slot commits for non-sized categories; unknown words allowed when they belong to the unique product's model name; uniqueness dated back to the last clean word.
- **`files/agent_core.py`**: `HARMLESS_STARTS` (phrase starts with a single possible meaning) and `unit_suffix` (`size 8 UK`) are no longer `pending`; new meta keys `harmless_tail`, `unit_suffix`, `only_unknown`; more conversational fillers.
- **`files/lex.py`**: hyphenated forms of multi-word catalogue colours.
- **`demo/`**: gate display mirrors the new rules (`model_words_ok`, `slots_needed`, confirming words).
- **`tests/test_agent.py`**: 10 new tests for the behaviours above (120 total).
- **Results**: `dev` `41.53 -> 44.33`, every suite up, wrong commits unchanged; see `regression_report.md` section 0.

## Core Parser, Policy & Runtime Modules
- **`files/lex.py`**:
  - Added canonical size domain tables (`APPAREL_CATEGORIES`, `FOOTWEAR_CATEGORIES`, `WAIST_CATEGORIES`, `CATEGORY_VALID_SIZES`) and expanded valid footwear/waist/apparel domain bounds cleanly.
  - Added hyphenated compound colour keys alongside spaced forms (`navy-blue`, `olive-green`, `forest-green`, etc.) and common footwear/pant synonyms (`low-tops`, `street kicks`, `gym pants`).
- **`files/agent_core.py`**:
  - Added pre-filtered character-multiset length-indexed fuzzy matcher (`_FUZZY_BY_LEN` inside `_fuzzy_lookup`) plus conservative 2-word fuzzy phrase matcher (`_fuzzy_phrase2` / `_FUZZY_2_BY_LEN`, catching double/single phrase typos like `"runing shoos"` and `"Kesar Lome"`).
  - Extended size tokenization: inch-glued waist expressions (`32-inch`, `32inch`), parenthesized sizes `(xs)`..`(xxl)`, `"size: number <N>"`, and apparel `"s/m/l size"` / `"in [s/m/l]"`.
  - Added filler-interrupted compound colour resolution (`"navy [fillers] blue"`, `"olive [fillers] green"` within `<= 4` tokens).
  - Added explicit conversation reset (`"start over"`, `"scratch everything"`) vs single-slot clearing (`"skip/drop/remove/clear/without/forget [the] <slot>"`), negation retraction (`"not <val>"`), and `"not that one"` / `"wrong one"`.
  - Added contradiction guard (`min_price > max_price` -> `low_confidence = True`), literal `>= 100` `NUMRE` non-pending handling, and domain-disjoint size pruning against `CATEGORY_VALID_SIZES`.
  - Extended `TAIL_HAZARD_WORDS` & `pending` with hedge cues (`maybe`, `perhaps`, `either`) + `recent_hedge` 1-token lookahead guard and clearing verbs (`skip`, `drop`, `remove`, `clear`, `without`, `forget`).
- **`files/my_agent.py`**:
  - Upgraded `finish()` cache reuse so cached empty (`len == 0`) result supersets skip redundant zero-result backend calls across progressive constraint relaxation.
  - Added `committed_contradicted` state flag synced after post-commit belief revision.
- **`files/semantic_fallback.py`**:
  - Replaced bare silent `except Exception: pass` during optional model import with explicit `warnings.warn(...)` telemetry.
- **`demo/explain.py`**:
  - Synchronized regex preprocessor and token explanation helper with `agent_core._preprocess` for 100% prefix-level UI parity (`test_explain_prefix_parity_all_dev_requests`).

## Evaluation, Benchmarking & Test Harness
- **`tools/round2_baseline_eval.py`**: Phase 1 baseline audit & abstention/deliverable harness.
- **`tools/round2_bench.py`**: Disjoint adversarial benchmark generator creating `round2_dev.jsonl` (`seed=201`), `round2_val.jsonl` (`seed=202`), and `round2_hidden.jsonl` (`seed=203`).
- **`tools/round2_perf_bench.py`**: Micro-latency (`P50/P95/P99`), concurrency (`1/8/16` workers), stress workload, memory (`tracemalloc`), and `BaselineAgent` anticipation comparison benchmark.
- **`tools/round2_final_eval.py`**: 8-suite final verification & paired delta evaluator.
- **`tests/test_round2_adversarial.py`**: 12 adversarial state-machine tests + Round 2 split gates + `demo/explain.py` parity test.
- **`tests/test_round2_jury.py`**: 55 live-jury conversational simulations + report generation.

## Documentation & Submission Artifacts
- **Root Round 2 Architecture Docs (`docs/`)**: `ROUND2_ARCHITECTURE.md`, `ROUND2_DESIGN_DECISIONS.md`, `ROUND2_STATE_MACHINE.md`, `ROUND2_FAILURE_MODES.md`.
- **Reports (`reports/round2/`)**: `baseline/*`, `datasets/*`, `adversarial_trace.json`, `latency_results.json`, `jury_eval_report.{json,md}`, `final_metrics.json`, `performance_report.md`, `cost_analysis.md`, `regression_report.md`, `release_checklist.md`, `CHANGELOG.md`.
- **Submission Package (`docs/round2/`, `presentation/round2/`)**: Architecture/innovation/robustness briefs & pitch/Q&A/demo scripts.
