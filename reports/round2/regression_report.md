# Shelfward — Round 2 Regression & Generalisation Report

**Branch**: `round-2-engineering` (vs tagged `pre-round2-baseline` / `main`)  
**Verifier Runs**: `pytest -v` (`77 / 77 PASSED`), `tools/round2_final_eval.py` (`8` suites), `files/evaluate.py --agent files/my_agent.py`.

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
