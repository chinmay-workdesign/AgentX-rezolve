# Shelfward

**It's already walking to the shelf.** Shelfward is a streaming shopping agent for **Techfest IIT Bombay 2026–27 · AgentX Challenge 1 (Anticipatory Commerce)**. It reads a shopping request one word at a time, keeps a live reading of what the shopper wants, and shows the right product *before the sentence ends*, but only when it is safe to.

![Shelfward demo: the sentence streams in, the shelf narrows to one product, and the agent commits three words early](docs/screenshots/01-stage.png)

| | Shelfward | Baseline (waits for the full request) |
| --- | ---: | ---: |
| Score on `dev.jsonl` (300 requests) | **44.33** | 20.00 |
| Final-answer accuracy | **1.000** | 0.527 |
| Wrong commits | **0** | 0 |
| Searches per request | 1.05 | 1.53 |
| Latency per word | ~0.2 ms | — |

The agent core is deterministic Python with no third-party packages, no GPU and no paid model calls.

---

## The challenge

A request such as *"hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it"* arrives word by word. After each word the agent can wait, or **commit** to a product from a 1,074-item catalogue. Committing shows that product to the shopper immediately. The official `files/evaluate.py` scores each request as:

```text
score = (0.4 + 0.6 × earliness   if the final answer is right, else 0)
        − 1.0 × wrong commits
        − 0.02 × wasted searches (searches − 1, at most 10 counted)
```

A single wrong commit costs more than a correct answer can earn, so the agent has to separate *"I'm sure"* from *"the shopper is about to change their mind"*, in English, Hindi–English code-mixing and Devanagari, with typos, spoken numbers and mid-sentence corrections.

## How it works

Every word goes through the same six stages. The demo's **Under the hood** view walks through them one aisle at a time.

```mermaid
flowchart LR
    W([next word]) --> A[1 · Clean & split]
    A --> B[2 · Lexicon & numbers]
    B --> C[3 · Correction check]
    C --> D[4 · Filter slots]
    D --> E[5 · Counted search]
    E --> G{6 · Commit gate}
    G -- all 7 checks pass --> X([commit product])
    G -- any hazard --> H([hold and keep listening])
    H -.-> W
```

1. **Clean & split** (`files/agent_core.py`): strips punctuation and emoji, maps Devanagari digits and words, and splits glued sizes (`9uk`, `W32`, `size:M`, `(m)`).
2. **Lexicon & numbers** (`files/lex.py`, `agent_core.parse`): longest-phrase matching for category, colour, brand and size; English and Hindi number grammar (`forty five hundred`, `saadhe teen hazaar`, `paune do`); price bounds and ranges; conservative fuzzy matching for typos.
3. **Correction check**: correction cues (`oops`, `sorry`, `wait`, `actually`, `matlab`, `I mean`) open an edit window, and the last mention of a slot wins. Restarts (`start over`), retractions (`skip size`) and negations are handled too, while idioms like *"can't wait"* are not treated as corrections.
4. **Filter slots**: a slot-based belief state (`category`, `colour`, `brand`, `size`, `max_price`, `min_price`) with hazard flags and a confidence value.
5. **Counted search** (`files/my_agent.py`): searches the catalogue only when the filters change and at least 4 slots are filled. Results are cached, and a narrower request is answered by filtering an earlier complete result locally instead of searching again. Once brand, category and colour are known, one search fetches that whole product line and later size or budget words are applied locally. Exploratory lookups are capped by `max_wasted_searches`.
6. **Commit gate**: commits only when all seven checks pass:
   - **Thought complete**: no number or phrase is still being spoken. A phrase start that can only finish one way (*"XS…"*) or a unit after a size (*"size 8 UK"*) does not count as unfinished.
   - **No open correction**: no edit window is open.
   - **Wording clear**: no unknown modifier and no "X or Y" alternative. An unknown word that is part of the matching product's own model name (*"Strydo **Comet** runners"*) is allowed.
   - **At least 4 filters**: enough of the request has been heard. Products without a size (headphones, bags) need only brand, category and colour.
   - **Narrowed to 1 item**: the search returns exactly one product.
   - **Tail-pause clear**: that single match has survived one more word (`DELAY=1`) without a trailing hazard such as *"I mean…"*. A purpose word (*for, my, as, with*) counts as that confirming word.
   - **Unlocked & safe**: nothing contradicts an earlier commit.

When the request ends, `finish()` re-reads the full request and verifies the answer. It reuses cached lookups where it can, ranking them locally exactly as `search` would, and breaks ties with words from the product's model name (*"Fleece Hoodie"*). If the full filter set finds nothing and the category word was ambiguous (*"trainers"*), it tries one search across the sibling categories of the same size family. Otherwise it first drops one slot at a time (`min_price`, `max_price`, `colour`, `brand`, `size`), then relaxes cumulatively in the order `min_price → max_price → colour → size → brand → category`.

**Runtime rules:**

- The lexicon is built from `catalogue.csv` once, at import, which the starter kit allows.
- At run time, every product lookup goes through the counted `tools.search`.
- The agent never reads `dev.jsonl` or any test data.

More detail: [deliverables/ARCHITECTURE.md](deliverables/ARCHITECTURE.md), [docs/ROUND2_ARCHITECTURE.md](docs/ROUND2_ARCHITECTURE.md), [docs/ROUND2_STATE_MACHINE.md](docs/ROUND2_STATE_MACHINE.md).

## Benchmark performance

All numbers below come from the official `files/evaluate.py` scorer with the default configuration (`DELAY=1`, `MIN_SLOTS=4`, `max_wasted_searches=4`, semantic fallback off). The baseline is the starter kit's `BaselineAgent`, which waits for the whole request. The 95% CI is a bootstrap over requests. *Earliness* is the share of the request still to come when the correct product was shown; *best possible* is the oracle ceiling given each request's `earliest` word.

| Suite | Requests | What it covers | Accuracy | Wrong commits | Earliness (best possible) | Searches / req | Score (95% CI) | Baseline score |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `files/dev.jsonl` | 300 | Official development set | **1.000** | **0** | 7.4% (16.3%) | 1.05 | **44.33** (43.68–44.95) | 20.00 |
| `tests/heldout_synth.jsonl` | 350 | Generated from the catalogue with unseen synonyms, budgets, Hinglish and typos | **1.000** | **0** | 8.6% (16.2%) | 1.10 | **44.96** (44.45–45.47) | 10.82 |
| `tests/heldout_llm_tune.jsonl` | 200 | Independently written set, tuning half | 0.995 | **0** | 6.4% (14.8%) | 1.06 | **43.52** (42.63–44.43) | 13.26 |
| `tests/mutation.jsonl` | 600 | Label-preserving rewrites of dev (fillers, synonyms, typos, reordering, number formats) | **1.000** | **0** | 8.1% (—) | 1.05 | **44.77** (44.30–45.26) | 16.16 |
| `round2_dev.jsonl` | 240 | Round 2 scenarios, tuning split | **1.000** | **0** | 2.7% (7.7%) | 1.19 | **41.25** (40.82–41.71) | 10.32 |
| `round2_val.jsonl` | 240 | Round 2 scenarios, validation split | **1.000** | **0** | 3.1% (7.2%) | 1.18 | **41.50** (40.99–42.05) | 8.96 |
| **`heldout_llm_untouched.jsonl`** | 200 | Independently written set, **never used for tuning** | 0.980 | 5 | 5.3% (13.9%) | 1.06 | **39.74** (36.87–42.22) | 15.70 |
| **`round2_hidden.jsonl`** | 240 | Round 2 scenarios, **never used for tuning** | **1.000** | 1 | 2.9% (7.5%) | 1.18 | **40.96** (39.87–41.77) | 7.42 |

- **Margin and safety:** Shelfward beats the baseline on every suite, by 24.0 to 34.1 points. Across all 2,370 requests it made 6 wrong commits, all of them on the two sets that were never used for tuning.
- **Latency:** mean time per word is 0.13–0.32 ms on a laptop CPU depending on load, with p95 under 1 ms, measured with `evaluate.py`'s own per-word timer.
- **The trade-off:** waiting one extra word after the product becomes unique (`DELAY=1`) gives up earliness: 7.4% achieved against 16.3% possible on dev. Committing at first uniqueness (`DELAY=0`) scores lower on dev (42.8) and shows the shopper a wrong product 16 times. Shelfward treats a wrong product on screen as a failure, so it waits.
- **Robustness checks:** all 55 scripted jury conversations pass in the pytest suite (multi-corrections, ambiguity, contradictions, abandoned requests, Hinglish, Devanagari, typos), and all 8 abstention probes pass in the round 2 evaluation.

**How the dev score adds up** (the demo's Benchmark view shows the same receipt):

| Line | Shelfward | Baseline |
| --- | ---: | ---: |
| Correct final answer · 40 × accuracy | +40.00 | +21.08 |
| Earliness · 60 × early share | +4.42 | +0.00 |
| Wrong commits · 100 × wrong ÷ n | −0.00 | −0.00 |
| Wasted searches · 2 × wasted per request | −0.09 | −1.06 |
| **Score** | **44.33** | **20.00** |

**Dev set by tag** (a request can carry more than one tag):

| Tag | Requests | Accuracy | Wrong commits | Earliness | Score |
| --- | ---: | ---: | ---: | ---: | ---: |
| `plain` | 177 | 1.000 | 0 | 8.5% | 45.1 |
| `correction` | 55 | 1.000 | 0 | 6.2% | 43.2 |
| `late_constraint` | 50 | 1.000 | 0 | 5.4% | 43.3 |
| `code_mixed` | 25 | 1.000 | 0 | 5.9% | 43.5 |

Full reports: [reports/round2/final_metrics.json](reports/round2/final_metrics.json), [reports/round2/regression_report.md](reports/round2/regression_report.md), [reports/round2/jury_eval_report.md](reports/round2/jury_eval_report.md), [reports/round2/performance_report.md](reports/round2/performance_report.md).

## The demo

A FastAPI app (`demo/app.py`) serves a single-page UI (`demo/static/index.html`). It runs the real `files/my_agent.Agent`, and the read-only trace modules (`demo/explain.py`, `demo/traced_agent.py`) power the inspection views.

**Candidate descent.** How many catalogue products still match after each word, from 1,074 down to one. The shaded band marks the words the shopper had not yet said when the product was shown. The rows underneath show holds, counted searches and the agent's confidence. You can hover over or click any word to see what changed.

![Candidate descent chart](docs/screenshots/02-candidate-descent.png)

**Corrections and code-mixing.** *"…size 8, I mean size 7…"*: the old value is struck through and the agent holds until the edit settles. *"mujhe grey Zentrail joggers satrah sau ke andar size M chahiye"*: Hindi numbers and words map straight to filters, and the commit lands one word early.

![Correction preset](docs/screenshots/03-correction.png)
![Hindi-English preset](docs/screenshots/04-hindi-english.png)

**Under the hood.** A sticky rail follows the six pipeline stages, with per-stage microsecond timings and a word tag that travels between them. The playback dock steps through the sentence word by word. Below it, the catalogue map shows all 1,074 products on 16 category shelves, dimming as filters arrive.

![Under the hood: pipeline rail and catalogue map](docs/screenshots/05-under-the-hood.png)

**Commit gate.** The seven safety checks at the moment of commitment, with a race against the baseline agent and a per-word latency waterfall.

![Commit gate and the race against the baseline](docs/screenshots/06-commit-gate.png)

**Benchmark.** The `evaluate.py` score itemised as a receipt, a waterfall comparing Shelfward with the baseline, a per-tag breakdown, and a live runner that re-scores the development or held-out splits on demand.

![Benchmark view](docs/screenshots/07-benchmark.png)

**Mobile.** Every view works down to 390 px, including reduced-motion mode.

![Mobile views](docs/screenshots/08-mobile.png)

Other features:

- **Input and presets:** voice input (`Speak`, Web Speech API) and five example presets.
- **Tuning:** a drawer for `delay`, `max_wasted_searches` and stream speed.
- **Replay and stress tests:** dev-set replay with an evaluation overlay, and a robustness lab with one-click perturbations (typos, synonyms, glued sizes, fillers, reordering, trailing edits).
- **Exports and controls:** JSON trace export and keyboard controls (`Space`, `←`, `→`).
- **Minimal view:** append `?viz=0` for the shopper-only page without the inspection views.

## Quick start

The agent needs only Python 3.9+. The tests and demo need the packages in `deliverables/requirements.txt`.

```bash
pip install -r deliverables/requirements.txt

# Score the agent on dev.jsonl and write the per-request log
cd files
python evaluate.py --agent my_agent.py --log results/dev_log.jsonl
cd ..

# Run the test suite (120 tests)
python -m pytest -q

# Tests, dev log, prefix trace and the cross-suite summary table
bash scripts/check_all.sh

# Recompute every benchmark suite (rewrites reports/round2/final_metrics.json)
python tools/round2_final_eval.py

# Start the demo, then open http://127.0.0.1:8000
python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000
```

### Configuration

| Variable | Default | Effect |
| --- | --- | --- |
| `SHELFWARD_DELAY` | `1` | Words a unique match must survive before committing |
| `SHELFWARD_MIN_SLOTS` | `4` | Filters required before spending a streaming search |
| `SHELFWARD_MAX_WASTED_SEARCHES` | `4` | Cap on exploratory lookups per request |
| `SHELFWARD_SEMANTIC_FALLBACK` | `0` | `1` enables the optional cached out-of-lexicon mapper (`files/semantic_fallback.py`). Not used in the results above. |
| `SHELFWARD_ALLOWED_HOSTS` | *(none)* | Extra host names the demo accepts besides `127.0.0.1` and `localhost`, e.g. for a LAN demo |
| `SHELFWARD_DEMO_ALLOW_SEMANTIC` | `0` | Lets demo API calls switch the semantic fallback on |

### Demo API

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/` | The UI |
| `POST` | `/api/simulate` | Stream a request through the agent, step by step |
| `POST` | `/api/funnel` | Matching-product count after each word |
| `POST` | `/api/trace` | Full per-word trace: tokens, gates, timings |
| `POST` | `/api/baseline` | The baseline agent on the same request |
| `POST` | `/api/mutate` | Perturb a request for the robustness lab |
| `GET` | `/api/benchmark` | Summary of the dev evaluation log (`files/results/dev_log.jsonl`) |
| `GET` | `/api/dev_requests` | Dev requests for replay |
| `GET` | `/api/catalogue_summary` | Catalogue layout for the shelf maps |
| `POST`, `GET` | `/api/eval_run`, `/api/eval_run/{job_id}` | Start and poll a live evaluation |

## Repository layout

```text
files/          agent (lex.py, agent_core.py, my_agent.py, semantic_fallback.py)
                + frozen starter kit (catalogue.csv, dev.jsonl, evaluate.py, search.py)
demo/           FastAPI server, read-only explain/trace wrappers, single-page UI
tests/          pytest suite and held-out, synthetic and mutation datasets
tools/          prefix tracer, assumption probes, round 2 evaluation scripts
reports/round2/ benchmark, latency, regression and cost reports; round 2 datasets
docs/           architecture, state machine, design decisions, failure modes, screenshots
deliverables/   abstract, architecture, design system, demo scripts, dev log
AUDIT/          code, trace and security audits
presentation/   pitch and live demo scripts
```

The starter-kit files `files/evaluate.py`, `files/search.py`, `files/catalogue.csv` and `files/dev.jsonl` are kept unmodified.
