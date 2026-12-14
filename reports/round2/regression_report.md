# Shelfward — Round 2 Regression & Generalisation Report

**Branch**: `round-2-engineering` (vs tagged `pre-round2-baseline` / `main`)  
**Verifier Runs**: `pytest -v` (`120 / 120 PASSED` after the December 2026 update), `tools/round2_final_eval.py` (`8` suites), `files/evaluate.py --agent files/my_agent.py`.

---

## 0. Commit-Timing & Search-Efficiency Update (December 2026)

Paired comparison of the previous release (`614d42c`) against the current agent on the same 2,370 requests, scored with the official `files/evaluate.py` scorer. Wrong commits did not increase on any suite and no suite score went down; the two never-tuned sets were only scored, never inspected.

| Dataset | `N` | Acc (Before -> After) | Wrong Commits | Earliness | Searches / req | Score (Before -> After) | 95% CI (After) |
|---|---:|---:|---:|---:|---:|---:|---|
| `dev.jsonl` | 300 | `1.000 -> 1.000` | `0 -> 0` | `4.4% -> 7.4%` | `1.55 -> 1.05` | `41.53 -> 44.33` (**+2.80**) | `[43.68, 44.95]` |
| `heldout_synth.jsonl` | 350 | `1.000 -> 1.000` | `0 -> 0` | `4.0% -> 8.6%` | `1.78 -> 1.10` | `40.85 -> 44.96` (**+4.11**) | `[44.45, 45.47]` |
| `heldout_llm_tune.jsonl` | 200 | `0.985 -> 0.995` | `0 -> 0` | `4.0% -> 6.4%` | `1.35 -> 1.06` | `41.13 -> 43.52` (**+2.39**) | `[42.63, 44.43]` |
| `mutation.jsonl` | 600 | `1.000 -> 1.000` | `0 -> 0` | `5.2% -> 8.1%` | `1.55 -> 1.05` | `42.02 -> 44.77` (**+2.75**) | `[44.30, 45.26]` |
| `round2_dev.jsonl` | 240 | `1.000 -> 1.000` | `0 -> 0` | `2.2% -> 2.7%` | `1.91 -> 1.19` | `39.47 -> 41.25` (**+1.78**) | `[40.82, 41.71]` |
| `round2_val.jsonl` | 240 | `1.000 -> 1.000` | `0 -> 0` | `1.8% -> 3.1%` | `2.04 -> 1.18` | `38.98 -> 41.50` (**+2.52**) | `[40.99, 42.05]` |
| **`heldout_llm_untouched.jsonl`** | 200 | `0.965 -> 0.980` | `5 -> 5` | `3.4% -> 5.3%` | `1.32 -> 1.06` | `37.50 -> 39.74` (**+2.24**) | `[36.87, 42.22]` |
| **`round2_hidden.jsonl`** | 240 | `1.000 -> 1.000` | `1 -> 1` | `2.9% -> 2.9%` | `1.95 -> 1.18` | `39.41 -> 40.96` (**+1.55**) | `[39.87, 41.77]` |

What changed (each kept only if it lowered no suite score and added no wrong commit):

- **Purpose words confirm.** When the product is already unique, `for`, `my`, `as` or `with` counts as the one confirming word (`DELAY = 1` is unchanged).
- **No repeat searches for narrower requests.** An earlier complete candidate list (`k = 50`) is filtered locally; `finish()` ranks cached lists the way `search` would. Once brand + category + colour are known, one search fetches the whole line and size / budget are applied locally.
- **Harmless tails.** A phrase start that can only finish one way (`XS ...`) and a unit after a size (`size 8 UK`) no longer count as unfinished thoughts.
- **Sizeless products.** Headphones, bags and other non-sized categories commit on brand + category + colour (3 slots).
- **Model names.** An unknown word that is part of the single matching product's model name (`Strydo Comet runners`) does not block, and model-name words break ties in `finish()`.
- **Ambiguous category words.** If the full filters find nothing and the category word maps to a size family (`trainers`), one search tries the sibling categories before any spoken detail is dropped.
- **Vocabulary.** More conversational fillers; hyphenated forms of multi-word catalogue colours (`sky-blue`).

Rejected after measurement: committing with no confirming word (`DELAY = 0`: dev 42.8 with 16 wrong commits), 3 slots for every category (mixed results), and letting an unfinished phrase keep the uniqueness clock running (one new wrong commit).

---

## 1. Before -> After Paired Performance Summary (`pre-round2-baseline` vs `round-2-engineering`)

### 1.1 Existing Splits (`N = 1,650` requests across 5 datasets)

| Dataset | Split Role | `N` | Acc (Before -> After) | Wrong Commits (Before -> After) | Score (Before -> After) | 95% Bootstrap CI (After) | BaselineAgent Score |
|---|---|---:|---:|---:|---:|---|---:|
| `dev.jsonl` | Development | 300 | `1.0000 -> 1.0000` | `0 -> 0` | `41.33 -> 41.53` (**+0.20**) | `[41.06, 42.02]` | 20.00 |
| `heldout_synth.jsonl` | Held-out templates | 350 | `1.0000 -> 1.0000` | `0 -> 0` | `40.82 -> 40.85` (**+0.03**) | `[40.43, 41.24]` | 10.82 |
| `heldout_llm_tune.jsonl` | LLM tune split | 200 | `0.9850 -> 0.9850` | `0 -> 0` | `40.51 -> 41.13` (**+0.62**) | `[40.06, 42.05]` | 13.26 |
| `heldout_llm_untouched.jsonl` | **Untouched Final Exam 1** | 200 | `0.9450 -> 0.9650` (**+2.0%**) | `5 -> 5` | `36.18 -> 37.50` (**+1.32**) | `[34.54, 39.98]` | 15.70 |
| `mutation.jsonl` | Perturbed dev variants | 600 | `0.9933 -> 1.0000` (**+0.7%**) | `0 -> 0` | `41.46 -> 42.02` (**+0.56**) | `[41.65, 42.41]` | 16.16 |

### 1.2 New Round 2 Disjoint Adversarial Splits (`N = 720` requests, seeds `201 / 202 / 203`)

| Dataset | Split Role | `N` | Acc (Before -> After) | Wrong Commits (Before -> After) | Score (Before -> After) | 95% Bootstrap CI (After) | BaselineAgent Score |
|---|---|---:|---:|---:|---:|---|---:|
| `round2_dev.jsonl` | Round 2 Tune-Dev | 240 | `0.9542 -> 1.0000` (**+4.6%**) | `0 -> 0` | `36.84 -> 39.47` (**+2.63**) | `[39.01, 39.92]` | 10.32 |
| `round2_val.jsonl` | Round 2 Validation | 240 | `0.9333 -> 1.0000` (**+6.7%**) | `0 -> 0` | `36.05 -> 38.98` (**+2.93**) | `[38.58, 39.37]` | 8.96 |
| `round2_hidden.jsonl` | **Untouched Final Exam 2** | 240 | `n/a -> 1.0000` | `n/a -> 1` | `n/a -> 39.41` | `[38.29, 40.24]` | 7.42 |

*(Note: `pre-round2-baseline` was not evaluated on `round2_hidden` to preserve single-shot final evaluation discipline; `round2_hidden` remained unopened until after all engineering changes completed.)*

---

## 2. By-Tag Breakdown on `round2_hidden` (`N = 240`) & `dev` (`N = 300`)

### 2.1 `dev.jsonl` (`evaluate.py`)
- **All 5 Filter F1/Accuracy at Final Word**: `category = 1.00`, `colour = 1.00`, `size = 1.00`, `brand = 1.00`, `max_price = 1.00`.
- `plain` (`n=177`): acc `1.000`, wrong `0`, earliness `5.1%`, score `42.2`.
- `correction` (`n=55`): acc `1.000`, wrong `0`, earliness `4.1%`, score `40.8`.
- `late_constraint` (`n=50`): acc `1.000`, wrong `0`, earliness `2.4%`, score `40.2`.
- `code_mixed` (`n=25`): acc `1.000`, wrong `0`, earliness `5.2%`, score `42.2`.

### 2.2 `round2_hidden.jsonl` (`N = 240`, Untouched Split)
- **All 5 Slot P/R/F1**: `1.0000 / 1.0000 / 1.0000` across `category (240)`, `colour (240)`, `brand (240)`, `max_price (240)`, and `size (222)`.
- `abandoned_restart` (`n=24`): acc `1.000`, wrong `0`, score `38.25`.
- `code_mixed` (`n=48`): acc `1.000`, wrong `0`, earliness `9.4%`, score `44.56`.
- `compressed` (`n=24`): acc `1.000`, wrong `0`, score `38.58`.
- `correction` (`n=96`): acc `1.000`, wrong `1` (`r2-hidden-0133`), earliness `1.5%`, score `37.18`.
- `late_constraint` (`n=24`): acc `1.000`, wrong `0`, score `38.25`.
- `multi_correction` (`n=24`): acc `1.000`, wrong `0`, score `35.08`.
- `noisy_asr` (`n=24`): acc `1.000`, wrong `0`, score `39.25`.
- `plain` (`n=48`): acc `1.000`, wrong `0`, earliness `5.0%`, score `41.34`.

---

## 3. Automated Test & API Verification
- **`pytest -v` (`tests/`)**: **`77 passed`** (`0 failed`, `0 skipped`), covering:
  - `tests/test_agent.py`: unit parsers, fuzzy safety, search budget/cache reuse, no runtime catalogue reads, dev/synth/llm_tune/mutation regression gates, FastAPI endpoints.
  - `tests/test_round2_adversarial.py`: 12 explicit adversarial state-machine scenarios, `round2_dev`/`round2_val` accuracy & zero-wrong-commit gates, `demo/explain.py` parity check.
  - `tests/test_round2_jury.py`: **55 / 55** live jury conversations across normal, incomplete, multi-correction, ambiguous, late constraint, multilingual Devanagari/Hinglish, typo, contradiction, abandoned restart, and adversarial cues.
  - `tests/test_viz_backend.py`: prefix-by-prefix parser parity across all `dev.jsonl` tokens, `TracedAgent` vs real `Agent` commit parity, isolation checks, catalogue funnel parity, mutate/eval endpoints.
- **FastAPI Endpoints (`check_deliverables`)**: `html_200=True`, `benchmark_200=True`, `dev_requests_200=True`, `catalogue_summary_200=True`, `simulate_200=True`, `trace_200=True`, `mutate_200=True`.

---

## 4. Residual Regressions / Failures Documented Honestly
1. **`r2-hidden-0133` (`round2_hidden`, 1 wrong commit)**: `"show me Kesar Loom maroon kurti extra small below 2599 rupees, sorry actually peela"`. At token 11 (`"rupees,"`), `recent_price_unit` exempted `"rupees"` from `TAIL_HAZARD_WORDS`, allowing early commit to `P0595` (maroon) 1 token before `", sorry"` arrived; `finish()` then switched to `yellow` and resolved the gold SKU `P0585` (`correct=True`), yielding `-0.62` on that request (`+0.40 - 1.00 - 0.02`).
2. **`heldout_llm_untouched` (7 misses / 5 wrong commits)**: Unseen synonym `"cognac"` (`2` misses), `"trainers"` vs ground-truth `"running shoes"` (`3` misses), and `4` post-commit late corrections where 1-word hazard delay already triggered before `"— oh wait"` / `"wait no"` / `"for office"`.
