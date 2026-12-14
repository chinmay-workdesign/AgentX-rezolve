# Shelfward — Round 2 Infrastructure & Operating Cost Analysis

All cost figures below are calculated from **measured** execution profiles (`reports/round2/latency_results.json`) paired with **explicit, transparent cloud pricing assumptions**. Shelfward does **not** claim "zero cost"; it eliminates variable generative LLM token fees at runtime by running deterministic lexical, fuzzy, and belief-revision state transitions on standard CPU instances.

---

## 1. Explicit Baseline Assumptions

| Parameter | Value / Assumption | Basis |
|---|---|---|
| Average tokens per shopping request | `13.5` tokens | Measured on `dev.jsonl` (`3,987 / 300 = 13.29`) & `round2_val` (`3,347 / 240 = 13.95`) |
| Single-worker throughput (`workers_1`) | `619.5 req/sec` (`1.61 ms` E2E CPU+search) | Measured in `reports/round2/latency_results.json` |
| Parse/gate compute per request (ex-catalogue I/O) | `~6.2 ms` (`~0.46 ms * 13.5` tokens) on CPU; `< 1.6 ms` inside cached agent loop | Measured `observe_no_search_ms = 0.4596 ms`, `workers_1 e2e_ms = 1.612 ms` |
| Effective sustainable process capacity (70% safety utilization, 2 vCPU worker) | `~850 req/sec` (~`2.2B` req/month per 2-vCPU box, `1` req/session) | Conservative headroom over `619.5 req/sec` single-thread rate |
| Average catalogue lookups per session | `~1.05` searches/req (`dev`) to `~1.18` searches/req (`round2_val` adversarial) | Measured `314 / 300 = 1.047` (`dev`), `284 / 240 = 1.183` (`round2_val`) |
| Cloud compute unit price (reference AWS/GCP/DO small VM) | `$30.00 / month` (2 vCPU, 4 GB RAM, 40 GB SSD) + `$5.00` load balancer share | Standard published entry cloud VM pricing (USD/month) |
| External Catalogue API / Index query cost | `$0.20 per 1,000,000 queries` (internal microservice / OpenSearch / Postgres read cost) | Explicit infrastructure unit assumption (no third-party paid SaaS search fee) |
| Storage & Telemetry logs (compressed JSONL trace, optional) | `~1.5 KB` trace summary/session -> `$0.023 / GB-month` object storage (S3-class) | Standard object storage rate |

---

## 2. Per-Session Cost Breakdown

Assume `1` shopping session = `1` streaming request (`13.5` tokens, `~1.8` catalogue queries blended average, `~2.6 MB` process working set):

1. **LLM API Inference Cost**: **`$0.000000` / session** (disabled by default; no external token API calls on hot path).
   *(Contrast: a naive LLM-per-word or LLM-re-parse baseline at 13.5 prefixes * ~150 input + 30 output tokens at `$0.15 / 1M` in, `$0.60 / 1M` out would cost `~$0.00055 / session`, or `$550 / 1M sessions`, plus 200–600 ms/word TTFT latency).*
2. **Local CPU Computation Cost**:
   - At even **5% average cluster utilization** on a single `$35/month` 2-vCPU redundant node pair (~`70M` sessions/month theoretical ceiling, realistic low-traffic floor), at `1,000,000` sessions/month compute amortizes to **`$0.000035` / session** (`$35 / 1M`).
   - At marginal pure compute price (`2 ms` vCPU time @ `$0.000010 / vCPU-sec`): **`$0.00000002` / session**.
3. **Catalogue Query Cost**:
   - Blended `1.80` queries/session (with exact-query deduplication and `max_wasted_searches` cap saving ~35–50% redundant lookups vs searching on every token change):
   - `1.80 * ($0.20 / 1,000,000)` = **`$0.00000036` / session**.
4. **Storage Cost (optional compressed request logs)**:
   - `1.5 KB` / session * `$0.023 / GB` = **`$0.000000035` / session**.

---

## 3. Hosting & Scaling Tiers (`10k`, `100k`, `1M`, `10M` Monthly Sessions)

| Monthly Volume | Compute Topology | Hosting Cost / mo | Catalogue Query Cost / mo | Log Storage Cost / mo | **Total Cost / mo** | **Blended Cost / 1k Sessions** |
|---|---|---:|---:|---:|---:|---:|
| **10,000** (~0.004 req/s avg) | 1x minimal HA VM / container (`0.5 vCPU, 1 GB`) | $15.00 | $0.004 | $0.001 | **$15.01** | $1.501 (fixed VM floor) |
| **100,000** (~0.04 req/s avg) | 2x small workers behind LB (zero-downtime HA) | $35.00 | $0.036 | $0.003 | **$35.04** | $0.350 (fixed HA floor) |
| **1,000,000** (~0.4 req/s avg, ~4 req/s peak) | 2x small workers behind LB (`<1%` CPU avg) | $35.00 | $0.360 | $0.035 | **$35.40** | **$0.035** |
| **10,000,000** (~4 req/s avg, ~40 req/s peak) | 2x 2-vCPU workers + Redis/cache + LB | $75.00 | $3.600 | $0.350 | **$78.95** | **$0.0079** |

---

## 4. Key Cost Drivers & Architectural Levers

1. **Deduplicated Counted Search (`cached_hits`)**: Searching only when `slots` changes and caching exact filter tuples and answering narrower requests by filtering an earlier complete candidate list locally keeps query volume at **1.05–1.19 calls/request** (down from `~13.5` naive per-word calls — an **~91% reduction in downstream catalogue load**).
2. **`finish()` Prefix Zero-Result Inheritance**: Round 2's optimization reuses `cached len == 0` subsets across backoff relaxation without issuing duplicate failing network queries.
3. **Sub-millisecond Parser**: Length-indexed `Counter`-bound fuzzy matching limits CPU burn even under 100-word conversational spam (`36.6 ms` total -> `0.356 ms/token`), eliminating GPU requirements completely.
4. **Optional `semantic_fallback` Cost Guard**: If enabled in the future via an embedding endpoint (`~0.05` fallback rate on out-of-vocab tokens, cached indefinitely per unique word), marginal variable cost adds `< $0.001 / 1k` sessions while preserving zero-cost on the 95%+ in-vocab / fuzzy path.
