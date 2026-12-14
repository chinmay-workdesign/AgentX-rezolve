# Shelfward — Innovation & Empirical Anticipatory Proof

## 1. Why Conventional Assistants Fail Challenge 1
A standard LLM or end-of-utterance slot filler treats shopping requests as **complete sentences**:
1. Waiting until `finish()` caps score on clear requests by forfeiting the `+0.60 * earliness` term AND fails completely (`0.2375–0.5267` accuracy) on Hinglish numbers (`saadhe teen hazaar`), typos (`Pacevoo`, `runing shoos`), or self-corrections (`black oops, grey`).
2. Naively committing as soon as catalogue cardinality hits `1` causes catastrophic `-1.00` penalties whenever a shopper revises an attribute at the tail (`"... size 8. sorry, I meant 9"` — 17 wrong commits on `dev.jsonl` without hazard gating).
3. Calling an LLM on every incoming word adds hundreds of milliseconds per token and 10–15x API token cost.

---

## 2. Seven Pillars of Anticipatory Intelligence in Shelfward

| Property | Implementation in `files/` | Measurable Proof |
|---|---|---|
| **1. Partial Observability Modeling** | Every prefix `w[0..t]` recomputes 5 slot hypotheses + hazard metadata (`pending`, `open_corr`, `tail_hazard`, `low_confidence`, `ambiguous`) without future lookahead. | `test_explain_prefix_parity_all_dev_requests` verifies exact prefix determinism across all `3,987` dev tokens. |
| **2. Incremental Belief Revision** | Last-mention-wins slot timeline plus explicit markers (`oops`, `actually`, `nahi`, `matlab`), full restarts (`start over`), slot clearing (`skip size`), and negations (`not black`). | **100%** correction recovery on `dev`, `heldout_synth`, `mutation`, `round2_dev`, `round2_val`, `round2_hidden` and `heldout_llm_tune`. |
| **3. Cost-Aware Sequential Search** | Only issues `tools.search` when normalized filter tuples change and enough slots are known (bounded by `max_wasted_searches`). Candidate lists (`k=50`) are cached; narrower requests are answered by filtering an earlier complete list locally, and once brand + category + colour are known one search fetches the whole product line. | **1.05** queries/req on `dev` (vs ~13.3 naive per-token queries = **92% query reduction**). |
| **4. Uncertainty-Aware Abstention** | 7-gate turnstile blocks commit whenever an out-of-vocab modifier (`zorbax`), `"or"` ambiguity, contradiction (`min_price > max_price`), hedge (`maybe`), or incomplete phrase (`under forty`) appears. | **8 / 8** abstention probes pass; **55 / 55** jury cases preserve safety/revision guarantees. |
| **5. Asymmetric-Risk Hazard Delay** | `DELAY = 1` survival check derived from break-even math: wrong commit penalty (`-1.0`) is `2.5x` accuracy reward (`+0.4`), requiring `P(trailing edit) < ~0.04` before committing. | Cuts dev wrong commits cleanly to **`0 / 300`** while scoring **44.33** (committing at first uniqueness, `DELAY = 0`, scores 42.8 with 16 wrong commits). |
| **6. Multilingual & Domain Normalization** | Length-indexed fuzzy matching (`_FUZZY_BY_LEN`, `_fuzzy_phrase2`), Devanagari transliteration (`Dev -> ISO/Latin`), Indian mixed-fraction grammar (`dedh/dhai/saadhe/sawa/paune`), cross-domain size rejection (`CATEGORY_VALID_SIZES`). | `code_mixed` (`n=48`) on `round2_hidden`: **1.000** acc, **0** wrong, **9.4%** earliness, **45.64** score. |
| **7. Zero-Leakage Verified Verification (`finish`)** | Cached empty (`len == 0`) supersets prevent wasted retries during progressive constraint relaxation, verifying final SKU match after utterance termination. | `finish_ms` P50 **`0.83 ms`**; `round2_hidden` final accuracy **`1.000`** (`240 / 240`). |

---

## 3. Head-to-Head Comparison vs Conventional End-of-Utterance Baseline

| Dataset | Requests | Baseline Acc | Shelfward Acc | Baseline Score | Shelfward Score | **Advantage** | Useful Anticipation | Search Precision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev.jsonl` | 300 | 0.5267 | **1.0000** | 20.00 | **44.33** | **+24.33** | 49.7% | 100.0% |
| `heldout_synth` | 350 | 0.2857 | **1.0000** | 10.82 | **44.96** | **+34.14** | 67.7% | 92.5% |
| `heldout_llm_tune` | 200 | 0.3550 | **0.9950** | 13.26 | **43.52** | **+30.26** | 44.5% | 96.2% |
| `mutation` | 600 | 0.4317 | **1.0000** | 16.16 | **44.77** | **+28.61** | 50.7% | 100.0% |
| `round2_dev` | 240 | 0.3125 | **1.0000** | 10.32 | **41.25** | **+30.93** | 24.6% | 87.0% |
| `round2_val` | 240 | 0.2708 | **1.0000** | 8.96 | **41.50** | **+32.54** | 27.9% | 89.1% |
| `round2_hidden` (untouched) | 240 | 0.2375 | **1.0000** | 7.42 | **40.96** | **+33.54** | 22.9% | 100.0% final (`1` early mismatch) |

### Honest Trade-Offs
- **Earliness vs Safety**: On clean short sentences Shelfward waits `DELAY=1` extra word past uniqueness, trading ~`5.5` theoretical oracle points on `dev` to prevent catastrophic `-1.0` trailing-correction penalties.
- **Unseen Conceptual Synonyms**: Deterministically, completely novel fashion slang outside lexicon/fuzzy distance (e.g., `"cognac"` without `--semantic` embedding fallback) triggers `unknown_token` abstention rather than guessing, protecting against premature wrong commits while occasionally reducing recall on unmapped terms (`heldout_llm_untouched`: `0.980` accuracy).
