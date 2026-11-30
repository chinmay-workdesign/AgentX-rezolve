# Shelfward — AgentX Challenge 1: Anticipatory Commerce

Streaming shopping assistant that predicts structured product filters (`category`, `colour`, `size`, `brand`, `max_price`, `min_price`) word by word, handles Hindi–English code-mixing and mid-sentence or trailing corrections, abstains under ambiguity, and commits early only when safety gates confirm stability.

## Quick Start

```bash
pip install -r deliverables/requirements.txt

# Evaluate on dev.jsonl
cd files && python evaluate.py --agent my_agent.py --log results/dev_log.jsonl

# Run full pytest suite (73 unit, parity, and regression checks)
python -m pytest -v

# Run tests, dev evaluation, trace audit, and all benchmark suites
bash scripts/check_all.sh

# Start the live streaming & inspection web demo
python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser (append `?viz=0` for the minimal shopper-only view without the **Under the hood** telemetry section).

## Demo & Inspection Capabilities

- **Streaming Stage & Voice Input (`demo/static/index.html`)**: Word-by-word token stream with slot-coloured highlights (editorial blue `#2B73D6` accent, ochre budget `#9A6208`, pine commit `#14705B`, plum edits `#7A3E65`), 5 garment-tag filter slots, `1074 -> 1` candidate funnel meter, interactive `Decision timeline`, `Speak` Web Speech input, `Tune` policy drawer (`delay`, `max_wasted_searches`, stream speed), and `Developer view`.
- **Under the hood (`?viz=1` default)**: Read-only inspection powered by `demo/explain.py` and `demo/traced_agent.py`:
  - **Transport & Keyboard Time-Travel**: `Play`/`Pause`, `Back`/`Next`, `0.5x`/`1x`/`2x` speed pills, word scrubber, `Space`/`←`/`→` shortcuts, and JSON trace export.
  - **Reasoning Strip & 6-Stage Shelf-Rail Pipeline**: Plain-English status explanation, microsecond (`µs`) stage timings, **Runtime (per word)** vs **Built offline (once)** view, hold/edit markers, and clickable stage details.
  - **Commit Gatekeeper & Counted Search Ledger**: Animated turnstile paired with the 7 real safety checks alongside a query receipt tracking search budget and `-0.02` waste penalties.
  - **1,074-Item Catalogue Shelf Field**: Canvas view of all 1,074 products across 16 category shelves narrowing live with SKU hover tooltips.
  - **Token & Number X-ray, Slot Memory & Race**: Normalized token chips, arithmetic parse trees, SVG correction arcs, microsecond Latency Waterfall, and side-by-side **Shelfward vs BaselineAgent** race lanes.
  - **Dev Set Replay, Robustness Lab & Live Evaluation Runner**: Replay any of the 300 `dev.jsonl` requests with an optional off-agent **Evaluation overlay** (oracle `earliest` & `evaluate.py` score receipt), test one-click perturbations (typos, synonyms, glued sizes, fillers, clause reordering, trailing edits), and run background evaluations with inline SVG comparison charts in the **Benchmark** view.
- **FastAPI Endpoints (`demo/app.py`)**: `GET /`, `POST /api/simulate`, `POST /api/funnel`, `GET /api/benchmark`, `POST /api/trace`, `POST /api/baseline`, `GET /api/dev_requests`, `GET /api/catalogue_summary`, `POST /api/mutate`, `POST /api/eval_run`, and `GET /api/eval_run/{job_id}`.

## Benchmark Results

| Dataset | `n` | Accuracy | Wrong Commits | Earliness | Searches / req | Latency (ms/word) | Score (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `files/dev.jsonl` (development) | 300 | 1.000 | 0 | 3.8% | 1.49 | 0.099 | 41.33 (40.88..41.78) |
| `tests/heldout_synth.jsonl` | 350 | 1.000 | 0 | 3.7% | 1.70 | 0.137 | 40.82 (40.43..41.23) |
| `tests/heldout_llm_tune.jsonl` | 200 | 0.985 | 0 | 2.9% | 1.30 | 0.281 | 40.51 (39.51..41.39) |
| `tests/mutation.jsonl` | 600 | 0.993 | 0 | 4.6% | 1.52 | 0.179 | 41.46 (40.96..41.92) |
| **`tests/heldout_llm_untouched.jsonl`** *(hidden proxy)* | **200** | **0.945** | **5** | **2.3%** | **1.25** | **0.305** | **36.18 (33.10..38.80)** |

## Project Structure

- `files/` — core agent (`lex.py`, `agent_core.py`, `my_agent.py`, optional `semantic_fallback.py`), starter kit (`catalogue.csv`, `dev.jsonl`, `evaluate.py`, `search.py`), and `results/dev_log.jsonl`.
- `demo/` — FastAPI server (`app.py`), read-only parser/agent inspection wrappers (`explain.py`, `traced_agent.py`), and Shelfward UI (`static/index.html`).
- `tests/` — `pytest` unit/regression suite (`test_agent.py`), trace-parity & endpoint tests (`test_viz_backend.py`), plus synthetic, mutation, and independent held-out datasets.
- `tools/` & `AUDIT/` — prefix-level tracer (`trace.py`), hidden-assumption probe suite (`audit_assumptions.py`), and audit reports (`REPORT.md`, `ARCHITECTURE_MAP.md`, `trace_report.md`, `JURY_CHEAT_SHEET.md`).
- `deliverables/` — competition abstract (`ABSTRACT.md`), 1-page architecture (`ARCHITECTURE.md`), 3-minute demo script (`DEMO_SCRIPT.md`), design doc (`DESIGN.md`), UI screenshots (`screenshots/01_empty_1440.png`–`07_benchmark_live_eval_1440.png`), and dev evaluation log (`results/dev_log.jsonl`).
