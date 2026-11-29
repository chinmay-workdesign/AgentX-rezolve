# Shelfward — AgentX Challenge 1: Anticipatory Commerce

Streaming shopping assistant that predicts structured product filters (`category`, `colour`, `size`, `brand`, `max_price`, `min_price`) word by word, handles Hindi–English code-mixing and mid-sentence or trailing corrections, abstains under ambiguity, and commits early only when hazard gates confirm safety.

## Quick Start

```bash
pip install -r deliverables/requirements.txt

# Evaluate on dev.jsonl
cd files && python evaluate.py --agent my_agent.py --log results/dev_log.jsonl

# Run unit/regression tests and all benchmark suites
bash scripts/check_all.sh

# Start the live streaming & voice demo
python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000
```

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
- `demo/` — FastAPI server (`app.py`) and Shelfward editorial UI (`static/index.html`) with Web Speech voice input, token timeline, candidate funnel, and policy tuning drawer.
- `tests/` — `pytest` unit/regression suite (`test_agent.py`) plus synthetic, mutation, and independent held-out datasets.
- `tools/` & `AUDIT/` — prefix-level tracer (`trace.py`), hidden-assumption probe suite (`audit_assumptions.py`), and audit reports (`REPORT.md`, `ARCHITECTURE_MAP.md`, `trace_report.md`, `JURY_CHEAT_SHEET.md`).
- `deliverables/` — competition abstract (`ABSTRACT.md`), 1-page architecture (`ARCHITECTURE.md`), 3-minute demo script (`DEMO_SCRIPT.md`), design doc (`DESIGN.md`), screenshots, and dev evaluation log.
