# Shelfward — Anticipatory Commerce Agent (AgentX Challenge 1)

Incremental, zero-LLM-cost shopping assistant that predicts structured filters word by word, handles Hindi–English code-mixing and mid-sentence/trailing corrections, abstains under ambiguity, and commits early only after a hazard-gated stability window.

## Quick Start

```bash
pip install -r deliverables/requirements.txt

# 1. Official evaluation on development set
cd files && python evaluate.py --agent my_agent.py --log results/dev_log.jsonl

# 2. Full CI check (120 pytest checks + dev + trace + all 5 benchmarks with 95% CIs)
bash scripts/check_all.sh

# 3. Launch the Shelfward live streaming, voice, and Under-the-hood web demo
python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000
```

Visit `http://127.0.0.1:8000` (pass `?viz=0` to hide the **Under the hood** telemetry section).

## Results (`baseline-v1` vs Final)

To measure generalisation honestly without overfitting to `dev.jsonl`, an independent `400`-request unseen-paraphrase benchmark (`tests/heldout_llm.jsonl`) was generated solely from `catalogue.csv` and `README.md`, then split 50/50 into `heldout_llm_tune` (`200`) and a strictly one-shot untouched exam `heldout_llm_untouched` (`200`).

| Dataset | Role | `n` | `baseline-v1` Acc / Wrong / Score | Final Acc | Final Wrong | Earliness | Searches | ms/w | Final Score (95% CI) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| `files/dev.jsonl` | Development data | 300 | `1.000` / `0` / `41.66` | **1.000** | **0** | 7.4% | 1.05 | 0.227 | **44.33** `(43.74..44.94)` |
| `tests/heldout_synth.jsonl` | Template paraphrases | 350 | `1.000` / `0` / `41.22` | **1.000** | **0** | 8.6% | 1.10 | 0.258 | **44.96** `(44.43..45.49)` |
| `tests/heldout_llm_tune.jsonl` | Unseen tuning half | 200 | `0.770` / `0` / `30.66` | **0.995** | **0** | 6.4% | 1.06 | 0.296 | **43.52** `(42.64..44.37)` |
| `tests/mutation.jsonl` | 6 label-preserving mutations | 600 | `0.975` / `0` / `40.83` | **1.000** | **0** | 8.1% | 1.05 | 0.269 | **44.77** `(44.32..45.23)` |
| **`tests/heldout_llm_untouched.jsonl`** | **Unbiased hidden-set estimate** | **200** | `0.765` / `1` / `29.74` | **0.980** | **5** | **5.3%** | **1.06** | **0.317** | **39.74** `(36.89..42.06)` |

- Starter `BaselineAgent` on `dev.jsonl`: accuracy `0.527`, score `20.0`.
- Filter accuracy on `dev.jsonl` (`300` requests): `category 1.00`, `colour 1.00`, `size 1.00`, `brand 1.00`, `max_price 1.00`.

## Policy & Semantic Ablations

- **Commit Policy Grid (`DELAY=1, MIN_SLOTS=4` chosen; measured on the Round 1 agent)**:
  - `DELAY=1, MIN_SLOTS=4`: `dev` `41.33` (`0` wrong), `heldout_llm_tune` `40.51` (`0` wrong), `mutation` `41.46` (`0` wrong).
  - `DELAY=2, MIN_SLOTS=4`: `dev` `39.89` (`0` wrong), `heldout_llm_tune` `39.54` (`0` wrong), `mutation` `39.97` (`0` wrong).
  - `DELAY=1, MIN_SLOTS=5`: `dev` `41.05` (`0` wrong), `heldout_llm_tune` `39.94` (`0` wrong), `mutation` `40.99` (`0` wrong).
- **Optional Embedding Fallback (`SHELFWARD_SEMANTIC_FALLBACK=1`, OFF by default)**: Dropped `heldout_llm_tune` accuracy from `0.985 -> 0.970` (`40.51 -> 39.85`) and increased latency from `0.291 -> 1.331 ms/word`; kept disabled by default.

## Audit & Repository Artifacts

- [demo/explain.py](../demo/explain.py) & [demo/traced_agent.py](../demo/traced_agent.py) — read-only parser/execution trace wrappers verified across all `300` `dev.jsonl` prefixes in [tests/test_viz_backend.py](../tests/test_viz_backend.py)
- [AUDIT/ARCHITECTURE_MAP.md](../AUDIT/ARCHITECTURE_MAP.md) — end-to-end streaming & UI parity map
- [AUDIT/trace_report.md](../AUDIT/trace_report.md) — prefix-level error taxonomy & oracle gap analysis (`49.78` oracle vs `44.63` no-lookahead ceiling)
- [AUDIT/REPORT.md](../AUDIT/REPORT.md) — full `a`–`n` hidden-assumption audit, root causes recovered, and residual risks
- [AUDIT/JURY_CHEAT_SHEET.md](../AUDIT/JURY_CHEAT_SHEET.md) — 15 verified live-demo test cases
- [DESIGN.md](DESIGN.md), [DEMO_SCRIPT.md](DEMO_SCRIPT.md) & [screenshots/](screenshots/) — Shelfward blue editorial design system, 3-minute demo guide, and responsive UI captures (`1440px`, `1024px`, `390px`)
