# Shelfward Round 2 — Baseline Technical & Architecture Audit

## 1. Current Architecture & Module Boundaries
- **`files/lex.py`**: Loads `catalogue.csv` once at module import to derive closed vocabularies (`CATEGORIES`, `BRANDS`, `COLOURS`, `SIZES`, `NUMERIC_SIZES`, `ALPHA_SIZES`, `NON_SIZED_CATEGORIES`) and immediately deletes `_CAT`. Exports static synonym/number maps (`COLOUR_SYN`, `CAT_SYN`, `BRAND_SYN`, `SIZE_WORDS`, `SIZE_PHRASES`, `DEVANAGARI_MAP`, `NUMW`, `SCALE`).
- **`files/agent_core.py`**: Stateless incremental prefix parser `parse(words, use_semantic_fallback=False) -> (slots, meta)`. Runs `_preprocess(words)` regex normalization -> marker detection (`MARKERS` with idiom guards `"make sure"`, `"can't wait"`, `"my bad"`) -> slot clearing (`any/no <slot>`) -> budget `"cap"` disambiguation -> longest-first `_MULTI_PHRASES` -> single-word lexicon -> explicit size keywords & modifiers -> price ranges & English/Hindi number-expression accumulator -> `difflib` fuzzy matching (`_fuzzy_lookup`) -> unknown-token gate & confidence score calculation.
- **`files/my_agent.py`**: Stateful `Agent` wrapper over `tools.search`. Maintains `words`, `committed`, `committed_key`, `uniq_at`, `uniq_product`, `prev_slots_key`, `cache`, `searches_used`, `would_be_contradictions`. Commits only when `not (pending or open_corr or low_confidence)`, `len(slots) >= min_slots (4)`, cached/counted `tools.search("", slots, k=2)` returns `1` hit, `not tail_hazard`, and `len(words) - uniq_at >= delay (1)`. `finish()` drops constraints in `(None, 'min_price', 'max_price', 'size', 'brand', 'colour', 'category')`.
- **`files/semantic_fallback.py`**: Optional OFF-by-default fallback mapper using JSON cache + sparse char n-gram cosine similarity (plus optional dense/LLM paths when configured).
- **`files/search.py` & `files/evaluate.py`**: Read-only catalogue search engine (`search(query, filters, k)`) and official evaluation harness (`Tools`, `BaselineAgent`, `run`, `score_one`, `summarise`, `filter_accuracy`).
- **`demo/`**: FastAPI server (`demo/app.py`), read-only prefix explanation (`demo/explain.py`), `TracedTools`/`run_traced_request` wrapper (`demo/traced_agent.py`), and single-file frontend (`demo/static/index.html`).

---

## 2. Strengths Observed
1. Strict isolation between decision logic (`files/`) and UI visualization (`demo/`), enforced by `test_agent_isolation_files_never_imports_demo` and `test_no_runtime_catalogue_or_dataset_reads`.
2. Zero-wrong-commit stability across `1,450` dev/synthetic/tuning/mutation requests under `DELAY=1, MIN_SLOTS=4` (`0` wrong commits; `8/8` abstention probe accuracy).
3. Clean handling of English + Hindi/Hinglish numbers (`saadhe teen hazaar`, `paune do`, `sawa hazaar`, Devanagari numerals/terms), `min_price` ranges, and context-aware `"cap"` ceiling disambiguation.

---

## 3. Concrete Weaknesses & Technical Debt Found

| Category | Exact Finding & Location | Impact / Risk |
|---|---|---|
| **Parser State (`colour`)** | `agent_core.py:399` skips trailing `"blue"`/`"green"` after `"navy"`/`"olive"` ONLY if immediately adjacent (`i == marker`), so `"olive pls green"` or `"navy maybe blue"` overwrites `"olive"`/`"navy"` with `"green"`/`"blue"`. | `3/100` failures in `mutation:filler_insert`; breaks whenever conversational filler sits between two-part colour names. |
| **Size Extraction Gaps** | `agent_core.py:179-231, 406-487` misses lowercase `"s size"` / `"m size"` / `"l size"`, parenthesized `"(m)"`, `"in l <price>"` on sized garments, `"<waist>-inch"`, and `"number 8"` / `"size: number 7"`. | Main driver of size misses (`6` in `heldout_llm_tune`, `1` in `mutation:case_punct`). |
| **Hyphenation & Compound Phrases** | `clean()` preserves internal hyphens, causing `"navy-blue"`, `"olive-green"`, `"low-tops"` to miss `_MULTI_PHRASES`, plus `"gym pants"` missing from `CAT_SYN`. | Causes avoidable `category`/`colour` misses in `heldout_llm_tune` (`8` misses). |
| **Algorithmic Complexity** | `Agent.observe()` calls `agent_core.parse(self.words)` on EVERY token (`O(N^2)` per utterance), and `_fuzzy_lookup()` runs `difflib.SequenceMatcher` linearly over all `~180` `_FUZZY_KEYS` on any unseen >=4-char word. | Multiplies CPU time under long/noisy utterances (`100`-word request takes `~30.8ms`). |
| **Premature Search & Duplication** | `MIN_SLOTS=4` searches before trailing slots/corrections stabilize (`46.0%` premature search rate on `dev`, `60.9%` on `heldout_synth`), and `finish()` can re-run `search(query, f, k=1)` even if `tools.search` already saw `cached` hits (`3` duplicate keys in `tune`, `6` in `mutation`, `1` in `untouched`). | Consumes extra `-0.02` wasted-search penalty; wastes budget when `max_wasted_searches` is tight. |
| **Stale Post-Commit Confidence UX** | When a post-commit contradiction happens (`would_be_contradictions > 0` in `my_agent.py:77`), `Agent.observe()` notes the counter internally, returns the new `filters` dict, and leaves `committed` silent until `finish()` corrects the SKU. | Good that `finish()` recovers target; observability/API trace can surface `retracted`/`contradicted` explicitly without changing `evaluate.py` return contract. |
| **Parser Mirror Duplication** | `demo/explain.py` re-walks `agent_core.parse` branches manually rather than sharing structured span events directly. | Requires maintaining exact branch parity (`test_explain_prefix_parity_all_dev_requests`). |
| **Silent Exception Block** | `files/semantic_fallback.py:169` silently swallows cache write errors (`except Exception: pass`) and line `66` hides malformed JSON cache errors. | Violates clean failure observability when `AGENT_SEMANTIC_FALLBACK=1` is used. |

---

## 4. Highest-Impact Improvement Opportunities & Proposed Sequence
1. **Phase 2 (Fresh Generalisation & Parser Upgrades)**:
   - Generate a **brand-new adversarial & distribution-shifted benchmark pipeline** (`tools/round2_bench.py`) yielding stratified `dev_v2`, `val_v2` (validation), and `hidden_v2` (untouched final test) suites covering incomplete, multi-correction, abandoned/restarted, noisy ASR, unseen idioms/fractions, contradictory late constraints, and Hindi/Hinglish code-switching.
   - Fix structural parser weaknesses cleanly in `files/lex.py` & `files/agent_core.py` (compound colour guard across fillers, explicit trailing `"s/m/l size"`, parenthesized `(xs/s/m/l)`, `-inch` waist tokens, `"number <N>"` size prefix, hyphen-to-space compound matching, `"low-tops"` / `"gym pants"`, length-indexed fuzzy bucketing + prefix-invariant optimizations).
2. **Phase 3 (Adversarial Correction & Late-Constraint Suite)**:
   - Build dedicated multi-revision, invalidation, negation, retraction, abandoned-intent, and contradictory-constraint regression tests ensuring zero stale cached hits win after constraint changes and `demo/explain.py` stays 100% in sync!
3. **Phase 4–6 (Architecture Docs, Anticipation Metrics, Real Latency/Cost Benchmarking)**:
   - Benchmark pure single-user and concurrent latency (`P50/P95/P99`), memory, and explicit cloud/compute infrastructure cost modeling, plus create `docs/ROUND2_*.md`, `reports/round2/*`.
4. **Phase 7–10 (Jury 50-Case Live Suite, Release Safety, Submission Package & Execution Report)**.

## 5. Regression Risks to Guard Against
- Allowing lowercase `"s"`, `"m"`, `"l"` inside false contexts (e.g. `"I'm"` / Hindi `"se"` / `"me"` / English abbreviations) could corrupt `size` or trigger false commits -> must ONLY match with explicit `"size"` suffix, `(s)/(m)/(l)` parenthesized cue, or `"in [s/m/l]"` on sized clothing categories.
- Skipping `"green"`/`"blue"` across too many tokens after `"olive"`/`"navy"` could miss genuine corrections like `"olive shirt, actually blue"` -> MUST stop skipping `"green"`/`"blue"` immediately if a correction marker (`MARKERS`), punctuation boundary, or non-filler attribute word intervened!
- Touching `files/evaluate.py`, `files/search.py`, `files/catalogue.csv`, `files/dev.jsonl`, or changing existing `demo/app.py` / `tests/test_agent.py` contracts would break reproducibility -> KEEP all starter-kit evaluation files 100% frozen.
