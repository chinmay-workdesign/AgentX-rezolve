# Shelfward — Round 2 Finals Submission Package Index

**Track**: Techfest IIT Bombay · AgentX Challenge 1: Anticipatory Commerce  
**Branch**: `round-2-engineering` (baseline snapshot tagged `pre-round2-baseline` at `f3817ac`)  
**Core Thesis**: Sub-millisecond incremental belief revision + risk-calibrated delayed commitment under partial observability (`-1.0` wrong-commit penalty vs `+0.40` correctness + up to `+0.60` earliness).

---

## Criterion Mapping (A–F)

| Evaluation Criterion | Primary Evidence & Artifacts | Key Verified Highlights |
|---|---|---|
| **A. Benchmark Performance** | [final_metrics.json](../../reports/round2/final_metrics.json), [regression_report.md](../../reports/round2/regression_report.md), [INNOVATION_AND_BENCHMARK_BRIEF.md](INNOVATION_AND_BENCHMARK_BRIEF.md) | `dev`: **1.000** acc / **0** wrong / **41.53** score (vs Baseline **20.00**); `round2_hidden` (untouched, `N=240`): **1.000** acc / **39.41** CI `[38.29, 40.24]` (vs **7.42**); `heldout_llm_untouched` (`N=200`): **0.965** acc (+2.0% over Round 1). |
| **B. Technical Depth** | [ROUND2_ARCHITECTURE.md](../ROUND2_ARCHITECTURE.md), [ROUND2_STATE_MACHINE.md](../ROUND2_STATE_MACHINE.md), [ROUND2_DESIGN_DECISIONS.md](../ROUND2_DESIGN_DECISIONS.md), [ROUND2_FAILURE_MODES.md](../ROUND2_FAILURE_MODES.md) | Complete module boundary diagram, deterministic prefix re-parse architecture, 7-gate safety turnstile, constraint-domain validation (`CATEGORY_VALID_SIZES`), explicit failure-mode catalog. |
| **C. Robustness & Adversarial Stress** | [test_round2_adversarial.py](../../tests/test_round2_adversarial.py), [test_round2_jury.py](../../tests/test_round2_jury.py), [jury_eval_report.md](../../reports/round2/jury_eval_report.md), [adversarial_trace.json](../../reports/round2/adversarial_trace.json) | `pytest -v`: **77 / 77 passed** (`0` failures); **55 / 55** live jury conversations passed across multi-correction, contradictions, Devanagari, Indian fractions, typos, and abandoned restarts; `mutation` (`N=600`): **1.000** acc / **0** wrong. |
| **D. Innovation & Anticipatory Intelligence** | [INNOVATION_AND_BENCHMARK_BRIEF.md](INNOVATION_AND_BENCHMARK_BRIEF.md), [latency_results.json](../../reports/round2/latency_results.json) | Quantitative comparison vs end-of-utterance `BaselineAgent`: **+21.53 to +31.99 score advantage**, **90.2%–100.0%** search precision, **17.5%–41.7%** early-commit win rate, zero runtime LLM dependence. |
| **E. Feasibility, Cost & Scale** | [performance_report.md](../../reports/round2/performance_report.md), [cost_analysis.md](../../reports/round2/cost_analysis.md) | Measured CPU latency: **0.46 ms** mean / **0.94 ms** P95 per non-search token (`workers_1`: **619.5 req/s**); **$0.035 / 1k sessions** at 1M req/month; **1.55–2.04** catalogue searches/req (~85% query reduction vs per-word polling). |
| **F. Presentation & Live Jury Prep** | [PITCH_10MIN.md](../../presentation/round2/PITCH_10MIN.md), [LIVE_DEMO_SCRIPT.md](../../presentation/round2/LIVE_DEMO_SCRIPT.md), [TECHNICAL_5_QUESTIONS_AND_QA.md](../../presentation/round2/TECHNICAL_5_QUESTIONS_AND_QA.md) | 10-minute deck structure, reliable live UI flow ("Under the hood" word-by-word telemetry), 5 deep technical Q&As, honest failure-mode disclosure. |
