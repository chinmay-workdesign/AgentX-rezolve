# Shelfward: security, bug and hidden-state audit

**Date:** 2026-12-13 · **Branch:** `round-2-engineering` (on top of `8f85f97` + the uncommitted Hindi/Hinglish lexicon edits)

**Scope:** the agent (`files/agent_core.py`, `files/lex.py`, `files/my_agent.py`, `files/semantic_fallback.py`), the demo backend (`demo/app.py`, `demo/traced_agent.py`, `demo/explain.py`) and the demo UI (`demo/static/index.html`).

**Policy:** fix only real errors (crashes, wrong slot values, injection/DoS). Behaviours that are conservative and cost only earliness are documented here but left unchanged.

## Outcome at a glance

| | Before | After |
|---|---|---|
| `pytest -q` | 90 passed | **110 passed** (20 new audit regressions) |
| `evaluate.py --agent my_agent.py` (dev, 300) | 1.000 acc · 0 wrong · **41.5** | 1.000 acc · 0 wrong · **41.5** |
| 8-suite sweep (2,570 requests) | see below | **identical on every suite** (no new misses, no new wrong commits) |
| Crash on a 309+ digit token | `OverflowError` (agent + `/api/simulate` 500) | handled as junk, no slot |
| `"…sandals… made of jute…"` | commits the right SKU, then **final = wrong SKU** | final = committed SKU |

8-suite sweep, before → after:

| Suite | n | Acc | Wrong | Score |
|---|---:|---|---|---|
| dev | 300 | 1.000 → 1.000 | 0 → 0 | 41.53 → 41.53 |
| heldout_synth | 350 | 1.000 → 1.000 | 0 → 0 | 40.85 → 40.85 |
| heldout_llm_tune | 200 | 0.985 → 0.985 | 0 → 0 | 41.11 → 41.11 |
| heldout_llm_untouched | 200 | 0.965 → 0.965 | 5 → 5 | 37.49 → 37.49 |
| mutation | 600 | 1.000 → 1.000 | 0 → 0 | 42.02 → 42.02 |
| round2_dev | 240 | 1.000 → 1.000 | 0 → 0 | 39.47 → 39.47 |
| round2_val | 240 | 1.000 → 1.000 | 0 → 0 | 38.98 → 38.98 |
| round2_hidden | 240 | 1.000 → 1.000 | 1 → 1 | 39.41 → 39.41 |

`round2_hidden` and `heldout_llm_untouched` were only measured. No threshold was tuned on them.

---

## 1. Bugs in the agent (these affect grading)

| # | Sev. | Finding | Repro (before) | Status |
|---|---|---|---|---|
| **B1** | High | **`OverflowError` crash.** `float()` of a 309+ digit token returns `inf`, and the later `int(inf)` raises. There are four paths: the price number, the `I wear N` size, the price range `A-B`, and the `k`/`thousand` multipliers. The shadow parser in `demo/explain.py` had the same paths. | `parse("sneakers under 999…(400 digits)".split())` → `OverflowError` | **Fixed.** `math.isfinite` guards in `parse()`; a non-finite number is skipped like any junk token. Mirrored in `explain.py`. |
| **B2** | High | **Uncommitted lexicon regression.** `"jute"` → sneakers and `"pile"` → yellow are English homographs (jute is a material; pile is a fabric). Because slots are last-mention-wins, they silently overwrite correct values. | `black Strydo sandals size 9 made of jute under 3000 thanks` → commits **P0206 (correct)**, then `finish()` returns **P0113** (sneakers). `white hoodie with soft pile lining…` → colour = yellow. | **Fixed.** Both entries removed. `joote/joota/jootey/juta` and `peele` are kept. |
| **B3** | Med | **Older homographs (pre-existing).** `"lower than 2500"` → category = track pants. `"watch the budget"` → category = watches. Neither raises a hazard flag. | `black Urbanyx hoodie size M price lower than 2500` → `track pants` | **Fixed narrowly.** New `_is_verbal_homograph()` skips the word only for `lower` + {than, price(s), priced, budget, cost(s)}, `watch out`, and `watch the/my/your/our` + {budget, price, cost, spend…}, and never across a comma or sentence end. `a watch for my dad` and `black lower 1500` (Indian usage) still parse as the category. |
| **B4** | Med | `forget/no/skip/drop/remove/clear/without [the] price/budget` cleared only `max_price`, so `min_price` survived. | `Strydo sneakers 1000-3000 forget the price` → `min_price=1000` | **Fixed.** Clearing price/budget now drops both bounds and records a clear event for each. Mirrored in `explain.py`. |
| **B5** | Low | The Devanagari danda `।`/`॥` was not punctuation. `"है।"` became an unknown token, set `low_confidence`, and blocked every commit on a Devanagari sentence end. | `मुझे काले जूते चाहिए साइज 9 है।` → `unknown=['है।']` | **Fixed.** `।॥` added to `PUNCT`, and `SENT_END` now includes them (shared with `explain.py`). |
| B6 | Low | `finish()` has no search cap, so it can run 1 + 5 + 6 = 12 searches. Post-commit "contradiction" lookups spend counted searches that only feed telemetry and the `committed_contradicted` flag. | A correction after a commit used 10 searches (−0.18). | Documented only. The penalty is capped at 10 per request and rare. |
| B7 | Low | The `start over` / `scratch everything` cues reset slots, but not the sticky `ambiguous` and `unknown_tokens` latches. `"red or blue … actually blue"` stays ambiguous for the rest of the request. | After a restart the agent can never commit early. | Documented only. This is conservative: it costs earliness and never causes a wrong commit. |
| B8 | Info | `parse()` re-reads every prefix, so a request costs O(n²). 1,600 words took 48 s. | `observe` loop timings: 200 words → 0.8 s, 800 → 12 s, 1,600 → 48 s | Fine for grader-length requests. The demo is now bounded (S1). |
| B9 | Info | `_preprocess` had a dead variable `parts`. The `semantic_fallback` docstring described "local model first, `local_files_only`", but the code called Gemini first and could download the model. | Read in code | **Fixed** (code removed; order and docstring now match). |

Remaining low-risk homographs, noted but not changed: `nile` (blue), `kale` (black), `do` (= 2 in `NUMW`; it only becomes a size with explicit size context), `char`, `das`.

## 2. Security (mostly the demo server; the graded agent is local-only)

| # | Sev. | Finding | Status |
|---|---|---|---|
| **S1** | High | **Unbounded-input DoS.** `text` was unbounded on `/api/simulate`, `/api/trace` and `/api/baseline`. The trace endpoint repeats `observe`, `explain_prefix` and the 1,074-row `matching_indices` work on every word, so cost and response size are O(n²). `/api/funnel` accepted an unbounded `filter_steps` list. `/api/eval_run` could start any number of threads, and `_EVAL_JOBS` was never evicted. | **Fixed.** Requests are capped at 2,000 characters and 200 words (422 above that). `filter_steps` is capped at 500. Only one eval run may run at a time (409 otherwise), and the server keeps the last 20 jobs. |
| **S2** | Med | **DOM XSS.** The timeline inspector put the raw user word into `innerHTML`, so a single token such as `<img/src=x/onerror=…>` executed on hover, focus or click. The product card rendered catalogue `title`, `description` and `brand` unescaped, which matters for an external hidden catalogue CSV. Slot values in the slot pills and the rail popover were also unescaped. | **Fixed.** Every listed sink now goes through the existing `escHtml()`. |
| **S3** | Med | **Clients could set `use_semantic_fallback`**, which led to three problems: (a) when `GEMINI_API_KEY` or `GOOGLE_API_KEY` was present, user tokens went out to Gemini on the server's key (cost abuse and data egress); (b) fastembed could download a model at runtime; (c) untrusted tokens were written to `files/semantic_cache.json` without bound. Those writes were non-atomic, so concurrent writes could corrupt the file, and poisoned entries persisted into later runs. | **Fixed.** The demo returns 403 unless `SHELFWARD_DEMO_ALLOW_SEMANTIC=1`. Gemini additionally requires `SHELFWARD_ALLOW_REMOTE_LLM=1`, so a key alone never triggers network calls. The local embedding is tried first with `local_files_only=True`. Cache writes use a lock and `tempfile` + `os.replace`, and the cache is capped at 5,000 entries. |
| S4 | Low-Med | There was no Host-header validation, so a DNS-rebinding page could drive the localhost server and chain S1 and S3. | **Fixed.** `TrustedHostMiddleware` allows only `127.0.0.1` and `localhost`. Add hosts for a LAN demo with `SHELFWARD_ALLOWED_HOSTS="192.168.x.y,demo.local"`. |
| S5 | Low | Generic env names (`DELAY`, `MIN_SLOTS`, `MAX_WASTED_SEARCHES`) were read at import time. A grader shell with `DELAY=0` would silently make commits more aggressive, and a non-integer value crashed the import. | **Fixed.** The agent now reads `SHELFWARD_DELAY`, `SHELFWARD_MIN_SLOTS`, `SHELFWARD_MAX_WASTED_SEARCHES` and `SHELFWARD_SEMANTIC_FALLBACK`, with defaults 1/4/4/off. A bad value falls back to the default. No repo script used the old names. |
| S6 | Info | `/api/funnel` ignored `min_price`, so its counts disagreed with the agent and trace. A non-numeric price produced a 500 error. The final-product lookup used `search(k=2000)`. `/api/dev_requests` exposes gold targets, which is acceptable for a local demo; never run the grader inside the demo process. | **Fixed:** `min_price` is honoured, a bad price returns 422, and the lookup uses the cached catalogue rows. |

The poisoned local `files/semantic_cache.json` still exists and is gitignored. It is only read when the fallback is enabled; do not ship it in a submission zip.

---

## 3. Hidden state machines

### 3.1 Commit FSM: `my_agent.Agent.observe`

```mermaid
stateDiagram-v2
    [*] --> Collecting : start()
    Collecting --> Collecting : len(slots) < MIN_SLOTS
    Collecting --> Searching : slots ≥ MIN_SLOTS and no hard hazard
    Searching --> Collecting : hits ≠ 1 (uniq_* reset)
    Searching --> BudgetExhausted : searches_used ≥ MAX_WASTED (uniq_* kept, stale)
    BudgetExhausted --> Searching : slots return to a cached key
    Searching --> UniqueHold : exactly 1 hit → uniq_at = t
    UniqueHold --> UniqueHold : soft tail_hazard (frozen, not reset)
    UniqueHold --> Collecting : hard hazard (pending / open_corr / low_confidence) → reset
    UniqueHold --> UniqueHold : slots changed → uniq_at re-armed
    UniqueHold --> Committed : t − uniq_at ≥ DELAY
    Committed --> Committed : absorbing; slot change → counted lookup → committed_contradicted
    Committed --> [*] : finish()
```

Points that are easy to miss:
- `prev_slots_key` updates on hazard frames as well, so the first clean frame after a hazard re-arms `uniq_at` and needs one more word.
- `COMMITTED` never re-commits. A post-commit correction can only change the final answer, and the −1.0 is already incurred.
- The post-commit monitor spends counted searches (B6).

### 3.2 Finish FSM: `my_agent.Agent.finish`

```mermaid
flowchart LR
    A[exact slots] -->|cached len==1 and not contradicted| R[return]
    A -->|else counted search k=1 with full-text query| R
    A -->|0 hits| B[drop-one: min_price, max_price, colour, brand, size]
    B -->|hit| R
    B -->|none| C[cumulative backoff: min, max, colour, size, brand, category]
    C -->|hit| R
    C -->|none| D[return committed]
```

### 3.3 Parser latches inside `agent_core.parse()`

Each latch is rebuilt from the prefix on every word, but within one parse it carries state:

| Latch | Opened by | Closed by | Effect |
|---|---|---|---|
| `marker_idx` / `open_corr` | any `MARKERS` word, `not that one`, `wrong one`, `start over` | any later slot event (including clear events with value `None`) | hard hazard |
| `compound_col` | a compound colour head (`navy`, `dark`, `forest`, …) | its pair within 4 tokens; cancelled by a marker, `,`/`.`, or another slot | upgrades to the compound colour |
| `ambiguous` | the same slot set twice joined by `or` with no marker between | **never** (sticky; B7) | `low_confidence` |
| `unknown_tokens` | out-of-vocabulary alphabetic tokens of 3+ characters | **never** (sticky; B7) | `low_confidence` |
| `pending` | a dangling phrase start, budget word or size keyword at the tail | the next word | hard hazard |
| `tail_hazard` | last word in `TAIL_HAZARD_WORDS`, a hedge at −2, an empty raw tail | the next word | soft hazard |
| `price_contradiction` | `min_price > max_price` | a correction of either bound | `low_confidence` |

### 3.4 Process-global and cross-request state

- `semantic_fallback._SHARED_MAPPER`: an in-memory cache backed by `files/semantic_cache.json`. With the fallback on, `parse()` output depends on history, so it is not deterministic across runs. It is OFF by default and now locked, atomic and bounded.
- `search._catalogue`: a lazily built index; immutable after it is built.
- Demo caches: `_CATALOGUE_ROWS`, `traced_agent._CATALOGUE_CACHE`, `_DEV_REQUESTS_CACHE`, and `_EVAL_JOBS` (now bounded).
- `TracedTools._phase` / `_word_idx`: per-request labels, mutated by the tracer.
- Import-time configuration from the `SHELFWARD_*` env vars.

---

## 4. Files changed

- `files/agent_core.py`: B1, B3, B4, B5 and dead-code removal. New `SENT_END` and `_is_verbal_homograph()`.
- `files/lex.py`: removed `jute` and `pile` (B2).
- `files/my_agent.py`: namespaced, crash-proof env config (S5).
- `files/semantic_fallback.py`: S3 hardening, plus the order and docstring fix (B9).
- `demo/explain.py`: mirrors B1, B3, B4 and B5. Parity with all 300 dev requests still passes.
- `demo/app.py`: S1, S3, S4, S6.
- `demo/static/index.html`: S2 escaping.
- `tests/test_agent.py`, `tests/test_viz_backend.py`: 20 audit regressions.
- `docs/ROUND2_ARCHITECTURE.md`, `docs/ROUND2_FAILURE_MODES.md`, `deliverables/README.md`, `AUDIT/ARCHITECTURE_MAP.md`: env var renamed to `SHELFWARD_SEMANTIC_FALLBACK`.
