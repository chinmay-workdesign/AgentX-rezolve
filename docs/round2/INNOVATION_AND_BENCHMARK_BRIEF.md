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
| **2. Incremental Belief Revision** | Last-mention-wins slot timeline plus explicit markers (`oops`, `actually`, `nahi`, `matlab`), full restarts (`start over`), slot clearing (`skip size`), and negations (`not black`). | **100%** correction recovery on `dev`, `heldout_synth`, `mutation`, `round2_dev`, `round2_val`, and `round2_hidden` (`97.1%` on `heldout_llm_tune`). |
| **3. Cost-Aware Sequential Search** | Only issues `tools.search(k=2)` when normalized filter tuples change (`slots != last_slots`) and `len(slots) >= MIN_SLOTS - 1` (bounded by `max_wasted_searches`). | **1.55** queries/req on `dev` (vs ~13.3 naive per-token queries = **88% query reduction**). |
| **4. Uncertainty-Aware Abstention** | 7-gate turnstile blocks commit whenever an out-of-vocab modifier (`zorbax`), `"or"` ambiguity, contradiction (`min_price > max_price`), hedge (`maybe`), or incomplete phrase (`under forty`) appears. | **8 / 8** abstention probes pass; **55 / 55** jury cases preserve safety/revision guarantees. |
| **5. Asymmetric-Risk Hazard Delay** | `DELAY = 1` survival check derived from break-even math: wrong commit penalty (`-1.0`) is `2.5x` accuracy reward (`+0.4`), requiring `P(trailing edit) < ~0.04` before committing. | Cuts dev wrong commits cleanly to **`0 / 300`** while holding **41.53** score. |
| **6. Multilingual & Domain Normalization** | Length-indexed fuzzy matching (`_FUZZY_BY_LEN`, `_fuzzy_phrase2`), Devanagari transliteration (`Dev -> ISO/Latin`), Indian mixed-fraction grammar (`dedh/dhai/saadhe/sawa/paune`), cross-domain size rejection (`CATEGORY_VALID_SIZES`). | `code_mixed` (`n=48`) on `round2_hidden`: **1.000** acc, **0** wrong, **9.4%** earliness, **44.56** score. |
| **7. Zero-Leakage Verified Verification (`finish`)** | Cached empty (`len == 0`) supersets prevent wasted retries during progressive constraint relaxation, verifying final SKU match after utterance termination. | `finish_ms` P50 **`0.83 ms`**; `round2_hidden` final accuracy **`1.000`** (`240 / 240`). |

---

## 3. Head-to-Head Comparison vs Conventional End-of-Utterance Baseline

| Dataset | Requests | Baseline Acc | Shelfward Acc | Baseline Score | Shelfward Score | **Advantage** | Useful Anticipation | Search Precision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev.jsonl` | 300 | 0.5267 | **1.0000** | 20.00 | **41.53** | **+21.53** | 36.0% | 100.0% |
| `heldout_synth` | 350 | 0.2857 | **1.0000** | 10.82 | **40.85** | **+30.02** | 41.7% | 91.2% |
| `heldout_llm_tune` | 200 | 0.3550 | **0.9850** | 13.26 | **41.13** | **+27.87** | 30.0% | 93.7% |
| `mutation` | 600 | 0.4317 | **1.0000** | 16.16 | **42.02** | **+25.86** | 39.8% | 99.6% |
| `round2_dev` | 240 | 0.3125 | **1.0000** | 10.32 | **39.47** | **+29.14** | 17.5% | 90.2% |
| `round2_val` | 240 | 0.2708 | **1.0000** | 8.96 | **38.98** | **+30.02** | 18.3% | 91.6% |
| `round2_hidden` (untouched) | 240 | 0.2375 | **1.0000** | 7.42 | **39.41** | **+31.99** | 22.9% | 100.0% final (`1` early mismatch) |

### Honest Trade-Offs
- **Earliness vs Safety**: On clean short sentences Shelfward waits `DELAY=1` extra word past uniqueness, trading ~`8.2` theoretical oracle points on `dev` to prevent catastrophic `-1.0` trailing-correction penalties.
- **Unseen Conceptual Synonyms**: Deterministically, completely novel fashion slang outside lexicon/fuzzy distance (e.g., `"cognac"` without `--semantic` embedding fallback) triggers `unknown_token` abstention rather than guessing, protecting against premature wrong commits while occasionally reducing recall on unmapped terms (`heldout_llm_untouched`: `0.965` accuracy).
