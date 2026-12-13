# Shelfward Round 2 — Phase 1 Baseline Report

**Branch**: `round-2-engineering` (branched from tag `pre-round2-baseline` / commit `f3817ac`)  
**Runner**: `tools/round2_baseline_eval.py` & `pytest -v` (full output saved in `reports/round2/baseline/baseline_test_results.txt`, machine metrics in `reports/round2/baseline/baseline_metrics.json`)

---

## 1. Test Suite & Official Harness Verification
- **`python -m pytest -v`**: **73 / 73 passed** (`tests/test_agent.py` + `tests/test_viz_backend.py`) in `14.7s` (0 failures, 0 skipped).
- **`files/evaluate.py --agent my_agent.py` (on `files/dev.jsonl`, `n=300`)**:
  - Accuracy: **`1.000`** (`BaselineAgent`: `0.527`)
  - Wrong commits: **`0`**
  - Earliness: **`3.8%`** (`0.54` words early on average vs oracle `16.3%`)
  - Searches / request: **`1.49`** (`0.49` wasted beyond first)
  - Score: **`41.33`** (`BaselineAgent`: `20.0`)
  - Reported filter accuracy (`n=300`): `category 1.00`, `colour 1.00`, `size 1.00`, `brand 1.00`, `max_price 1.00`
- **Deliverables Health (`TestClient(demo.app.app)`)**: All 7 verified endpoints returned `200 OK` (`/`, `/api/benchmark`, `/api/dev_requests`, `/api/catalogue_summary`, `/api/simulate`, `/api/trace`, `/api/mutate`).

---

## 2. Metrics Across All 5 Existing Suites (A, B, C, D)

> Note: `heldout_llm_untouched.jsonl` is reported strictly as a read-only baseline reference; **no tuning or bug inspection is performed against it** during Phase 2–4 optimization.

### A. Correctness & Slot Extraction

| Suite | `n` | Acc | Exact Gold Filter Match | Wrong Commits | Missed Early vs Oracle | Premature Search Req Rate | Score (95% CI) | `BaselineAgent` Acc / Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `files/dev.jsonl` | 300 | 1.000 | 1.000 | 0 | 63.7% | 46.0% | **41.33** `(40.88..41.77)` | 0.527 / 20.00 |
| `tests/heldout_synth.jsonl` | 350 | 1.000 | 1.000 | 0 | 75.4% | 60.9% | **40.82** `(40.46..41.21)` | 0.286 / 10.82 |
| `tests/heldout_llm_tune.jsonl` | 200 | 0.985 | 0.915 | 0 | 65.5% | 22.5% | **40.51** `(39.48..41.34)` | 0.355 / 13.26 |
| `tests/heldout_llm_untouched.jsonl` | 200 | 0.945 | 0.860 | 5 | 58.5% | 19.0% | **36.18** `(33.15..38.75)` | 0.415 / 15.70 |
| `tests/mutation.jsonl` | 600 | 0.993 | 0.972 | 0 | 0.0%* | 46.2% | **41.46** `(40.98..41.96)` | 0.432 / 16.16 |

\* `mutation.jsonl` has no per-request oracle `earliest` field. Exact gold filter match checks strict equality of final predicted slot dictionary to gold `filters`.

**Per-Slot Precision / Recall / F1 (`heldout_llm_tune` vs `mutation`)**:
- `heldout_llm_tune`: `category` **0.985 / 0.960 / 0.972** (`fp=3, fn=8`), `colour` **1.000 / 0.984 / 0.992** (`fn=3`), `size` **1.000 / 0.964 / 0.982** (`fn=6`), `brand` **1.000 / 1.000 / 1.000**, `max_price` **1.000 / 1.000 / 1.000**.
- `mutation`: `category` F1 **0.998**, `colour` F1 **0.995**, `size` F1 **0.993**, `brand` F1 **1.000**, `max_price` F1 **0.990**.
- **Abstention Probes (`8/8` = `100.0%`)**: Correctly held commits on `ambiguous_colour_or`, `ambiguous_size_or`, `open_correction_tail`, `unknown_token_hold`, `incomplete_number`, `negation_hold`, and `tail_hazard_word`, while committing on `clean_commit_ok` at token 15 (`P0086`).

### B. Anticipation & C. Efficiency / Latency / Memory

| Suite | Avg 1st Search Token (% utt) | Search Lead vs End | Helped Early (%) | Caused Wasted (%) | Searches / Req | Wasted / Req | Dup Calls | Latency Mean / P50 / P95 / P99 (`ms/word`) | Peak Mem (`KB`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev` | 10.17 (`78.2%`) | 3.12w | 34.0% | 46.0% | 1.49 | 0.49 | 0 | `0.948 / 0.346 / 5.954 / 6.902` | 2,599.3 |
| `heldout_synth` | 9.77 (`73.8%`) | 3.75w | 41.4% | 60.9% | 1.70 | 0.70 | 0 | `1.462 / 0.414 / 7.976 / 11.605` | 483.3 |
| `heldout_llm_tune` | 11.96 (`88.2%`) | 1.87w | 25.0% | 24.0% | 1.30 | 0.30 | 3 | `2.482 / 0.833 / 9.418 / 14.231` | 283.6 |
| `heldout_llm_untouched` | 11.96 (`90.2%`) | 1.44w | 20.5% | 20.5% | 1.25 | 0.25 | 1 | `2.733 / 0.943 / 9.727 / 13.670` | 280.5 |
| `mutation` | 10.34 (`77.2%`) | 3.34w | 38.0% | 47.0% | 1.52 | 0.52 | 6 | `2.148 / 0.680 / 10.682 / 14.535` | 791.4 |

> Note on latency difference vs `evaluate.py`: `round2_baseline_eval.py` includes `AuditingTools` logging (`_count_matches` across 1,074 rows on each search) which raises P95/P99 when searches happen, whereas `evaluate.py` alone sees lower per-word latency — wait/measure pure per-word `MA.Agent.observe()` latency cleanly in Phase 6 without `AuditingTools` overhead, though `agent_core.parse()` itself is `O(t)` per word = `O(N²)` per utterance!

### D. Robustness Breakdown (By Tag & Mutation Type)

**`heldout_llm_tune` (`n=200`)**:
- `code_mixed` (`53`): Acc `0.981`, Wrong `0`, Early `6.2%`, Score `42.53` (`40.05..44.36`)
- `correction` (`35`): Acc `0.971`, Wrong `0`, Early `1.8%`, Score `38.57` (`35.11..40.83`)
- `late_constraint` (`34`): Acc `1.000`, Wrong `0`, Early `1.3%`, Score `40.20` (`39.47..41.06`)
- `plain` (`78`): Acc `0.987`, Wrong `0`, Early `1.7%`, Score `40.15` (`38.86..41.05`)

**`mutation.jsonl` (`n=600`)**:
- `mut:filler_insert` (`100`): Acc **`0.970`**, Wrong `0`, Score `39.74` (weakest mutation axis!)
- `mut:case_punct` (`100`): Acc **`0.990`**, Wrong `0`, Score `40.95`
- `mut:number_format` (`100`), `mut:single_typo` (`100`), `mut:slot_reorder` (`100`), `mut:synonym_swap` (`100`): Acc **`1.000`**, Wrong `0`, Scores `41.56..42.59`.

---

## 3. Baseline Failure Inspection (`heldout_llm_tune` & `mutation` Only)

Inspecting failures strictly on `heldout_llm_tune` (`0.915` exact filter match) and `mutation` exposed concrete, generalisable parser gaps:
1. **Compound Colour Interruption (`mutation:filler_insert` — 3 misses: `dev-0007`, `dev-0109`, `dev-0136`)**: Inserting fillers (`"pls"`, `"maybe"`, `"uh"`) between two-word colours (`"olive pls green"`, `"navy pls blue"`) caused the trailing `"green"`/`"blue"` token to overwrite `"olive"`/`"navy"` because `agent_core.py` only consumed adjacent `"blue"`/`"green"`.
2. **Case-Lowered Size + Trailing `"size"` Keyword (`dev-0243-case_punct`, `heldout-0063`, `heldout-0066`)**: `"to s size"`, `"m size mein"`, `"in l 600/-"` failed because lowercase `"s"`/`"m"`/`"l"` were suppressed even when followed immediately by `"size"` or preceded by `"in"` on a sized clothing item, and `(m)` in parentheses (`heldout-0339`) failed because `t` was lowercase `"m"`.
3. **Waist Inches & Generic `"number"` Prefix (`heldout-0229`, `heldout-0054`, `heldout-0340`)**: `"(28-inch)"`, `"sports shoes number 8"`, `"size: number 7"` were missed (only `"numero"` / trailing `"number"` existed, not `"number <N>"` or `"<waist>-inch"`).
4. **Hyphenated Colours & Common Unseen Category/Colour Synonyms (`heldout-0123`, `0178`, `0212`, `0272`, `0281`, `0350`, `0370`, `0097`)**: `"navy-blue"`, `"gym pants"` -> `"track pants"`, `"low-tops"` -> `"sneakers"` were missed.
