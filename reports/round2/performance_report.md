# Shelfward — Round 2 Performance, Latency & Anticipation Report

**Measured via**: `tools/round2_perf_bench.py` -> `reports/round2/latency_results.json`  
**Environment**: Python 3.14.7 on Windows (`x86_64`), single-process CPU execution (`semantic_fallback=False`, zero external LLM calls at runtime).

---

## 1. Component & End-to-End Latency (`P50 / P95 / P99`)

### 1.1 `dev.jsonl` (`300` requests, `3,987` token steps)

| Stage / Operation | Count `n` | Mean (ms) | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---:|---:|---:|---:|---:|
| Token preprocessing (`agent_core._preprocess`) | 3,987 | 0.1126 | 0.1015 | 0.2270 | 0.2978 |
| Prefix parsing + gates (`agent_core.parse`) | 3,987 | 0.4798 | 0.4387 | 0.9474 | 1.2739 |
| `Agent.observe(w)` — no search triggered | 3,563 | **0.4596** | **0.4064** | **0.9375** | **1.2806** |
| `Agent.observe(w)` — with `tools.search` | 424 | 3.7170 | 3.6029 | 4.2056 | 5.0841 |
| Starter-kit `tools.search()` (`1,074` rows) | 464 | 3.0638 | 2.9314 | 3.4592 | 4.3926 |
| `Agent.finish()` (verification + cache reuse) | 300 | 1.1922 | 0.8313 | 3.6774 | 3.9889 |
| Instrumented trace loop E2E (`dev` per request) | 300 | 19.8570 | 18.7776 | 34.0135 | 44.6251 |

- **Peak traced Python memory (`dev` replay)**: `2,605.00 KB` (`2.54 MB` dynamic allocation).

### 1.2 `round2_val.jsonl` (`240` adversarial/held-out requests, `3,347` token steps)

| Stage / Operation | Count `n` | Mean (ms) | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---:|---:|---:|---:|---:|
| Token preprocessing (`agent_core._preprocess`) | 3,347 | 0.1125 | 0.1060 | 0.2260 | 0.2924 |
| Prefix parsing + gates (`agent_core.parse`) | 3,347 | 0.5296 | 0.4363 | 1.3385 | 1.9239 |
| `Agent.observe(w)` — no search triggered | 2,891 | **0.5028** | **0.3854** | **1.3061** | **1.9240** |
| `Agent.observe(w)` — with `tools.search` | 456 | 3.7128 | 3.5208 | 5.0050 | 5.8440 |
| Starter-kit `tools.search()` (`1,074` rows) | 490 | 3.0479 | 2.8824 | 4.1477 | 5.0075 |
| `Agent.finish()` (verification + backoff) | 240 | 1.4071 | 0.8359 | 4.6688 | 5.3468 |
| Instrumented trace loop E2E (`round2_val` per req) | 240 | 23.5647 | 21.8865 | 41.3687 | 50.2890 |

- **Peak traced Python memory (`round2_val` replay)**: `359.91 KB`.

> **Measurement Note**: `component_latency_dev.e2e_request_ms` (`19.86 ms`) includes extra standalone `_preprocess` and `parse` harness calls per prefix to isolate micro-stage breakdown. Isolated full-request agent runtime under `workers_1` measures **`1.61 ms` mean E2E (`P50 = 1.48 ms`, `P95 = 2.83 ms`, `P99 = 3.50 ms`)**.

---

## 2. Concurrency & Stress Workloads

### 2.1 Concurrent Request Throughput (`200` full `dev` requests across thread pools)

| Concurrency | Wall Time (s) | Requests / sec | Tokens / sec | E2E Mean (ms) | E2E P50 (ms) | E2E P95 (ms) | E2E P99 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1` worker | 0.323 | **619.5** | **8,354.0** | 1.6123 | 1.4820 | 2.8316 | 3.5025 |
| `8` workers | 0.341 | 585.7 | 7,897.9 | 6.6085 | 1.5967 | 33.3269 | 125.0554 |
| `16` workers | 0.439 | 456.0 | 6,149.4 | 3.3679 | 1.9729 | 3.8992 | 51.4517 |

*(Python GIL explains why thread-pool tail P95/P99 climbs under 8–16 threads while single-process `619.5 req/s` suffices for >50M req/day on 1 CPU core equivalent, or linear horizontal scaling via multi-worker `uvicorn`/`gunicorn` processes.)*

### 2.2 Extreme Workloads

| Stress Case | Tokens | Total Time (ms) | Mean / Token (ms) | P50 / Token (ms) | P95 / Token (ms) | P99 / Token (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `long_100w` (101 tokens, heavy conversational padding) | 101 | 36.662 | 0.3561 | 0.3105 | 0.7191 | 1.5203 |
| `adversarial_correction_burst` (rapid 5-slot revision + double markers) | 21 | 3.777 | 0.1729 | 0.0676 | 0.7356 | 0.7356 |

---

## 3. Quantitative Anticipatory Advantage vs Conventional End-of-Utterance Baseline

Comparison between **Shelfward** and the starter-kit **BaselineAgent** (wait-until-end / literal token match) across identical request streams:

| Dataset | Requests `N` | Shelfward Acc | Baseline Acc | Shelfward Score | Baseline Score | Anticipation Advantage | Useful Anticipation Rate | Search Precision | Wasted Search Rate | Correction Recovery | Constraint Sat Rate | Regret vs Oracle |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev` | 300 | 1.000 | 0.5267 | **41.53** | 20.00 | **+21.53** | 36.0% | 100.0% | 35.3% | 100.0% | 100.0% | 8.24 |
| `heldout_synth` | 350 | 1.000 | 0.2857 | **40.85** | 10.82 | **+30.02** | 41.7% | 91.2% | 43.7% | 100.0% | 100.0% | 8.86 |
| `heldout_llm_tune` | 200 | 0.985 | 0.3550 | **41.13** | 13.26 | **+27.87** | 30.0% | 93.7% | 25.7% | 97.1% | 98.5% | 7.74 |
| `mutation` | 600 | 1.000 | 0.4317 | **42.02** | 16.16 | **+25.86** | 39.8% | 99.6% | 35.6% | 100.0% | 98.7% | -2.02* |
| `round2_dev` | 240 | 1.000 | 0.3125 | **39.47** | 10.32 | **+29.14** | 17.5% | 90.2% | 47.7% | 100.0% | 100.0% | 5.16 |
| `round2_val` | 240 | 1.000 | 0.2708 | **38.98** | 8.96 | **+30.02** | 18.3% | 91.6% | 51.0% | 100.0% | 100.0% | 5.37 |

\*`mutation.jsonl` inherits the unshifted oracle `earliest` field from `dev.jsonl` before word insertions/reordering, yielding negative nominal regret against unshifted baselines.

### Metric Denominators
- **Accuracy / Constraint Satisfaction Rate**: `correct final SKUs / N` (with wrong commit penalty = 0 across all 6 splits).
- **Useful Anticipation Rate**: `(requests committed early with correct SKU) / N`.
- **Search Precision**: `(searches returning target SKU inside result set or resolving to correct SKU) / total searches executed`.
- **Wasted Search Rate**: `wasted_searches / total_searches` (where searches > 1 per request count as wasted under the challenge scorer).
- **Correction Recovery Rate**: `(correction-tagged requests ending on correct final SKU) / total correction-tagged requests`.
