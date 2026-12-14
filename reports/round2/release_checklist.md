# Shelfward — Round 2 Release & Safety Checklist

| Check | Requirement | Verification Evidence | Status |
|---|---|---|---|
| **Branch Hygiene** | Dedicated branch `round-2-engineering`, `pre-round2-baseline` tagged | `git rev-parse --abbrev-ref HEAD`, tag `pre-round2-baseline` on `f3817ac` | PASS |
| **Frozen Starter Files** | No edits to `evaluate.py`, `search.py`, `catalogue.csv`, `dev.jsonl` | Checked before & after final edits (`git diff main -- files/...`) | PASS |
| **Zero Leakage Runtime** | Agent never reads `dev.jsonl` or `catalogue.csv` for lookup during inference | `test_no_runtime_catalogue_or_dataset_reads`, `test_agent_isolation_files_never_imports_demo` | PASS |
| **Parser Parity** | `demo/explain.py` matches `agent_core.parse()` across all `dev` & `round2_dev` prefixes | `test_explain_prefix_parity_all_dev_requests`, `test_explain_parity_on_round2_dev_sample` | PASS |
| **Original Suite Pass** | All original unit, safety, endpoint & regression tests green | `pytest -v` (`120 passed, 0 failed`) | PASS |
| **Adversarial & Jury Suites** | 12 adversarial scenarios + 55 live jury cases pass | `test_adversarial_12_scenarios`, `test_live_jury_55_conversations` (`55/55`) | PASS |
| **Evaluate Baseline Beat** | `dev` accuracy >= baseline (`0.527`), score >> baseline (`20.0`) | `files/evaluate.py`: acc `1.000`, wrong `0`, score `44.3` | PASS |
| **Deliverables & Logs** | Updated `files/results/dev_log.jsonl`, reports, docs, pitch | Generated post-final-edit and read/verified on disk | PASS |
| **API & Demo Compatibility** | Demo FastAPI endpoints return 200 & real traces match `Agent` | `check_deliverables` 7/7 True + `test_traced_agent_matches_real_simulate_parity` | PASS |
| **Latency & Cost Measured** | Real `P50/P95/P99`, concurrency, memory & explicit cost model documented | `reports/round2/latency_results.json`, `performance_report.md`, `cost_analysis.md` | PASS |
