"""Phase 5 & 6 Genuine Performance, Concurrency, Anticipation & Baseline Benchmark."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import statistics
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
if str(FILES_DIR) not in sys.path:
    sys.path.insert(0, str(FILES_DIR))

import agent_core  # noqa: E402
import evaluate as E  # noqa: E402
import my_agent as MA  # noqa: E402
import search as S  # noqa: E402


def pct(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(q * (len(sorted_vals) - 1))))
    return sorted_vals[idx]


def stats_summary(vals):
    sv = sorted(vals)
    return {
        "n": len(sv),
        "mean": round(statistics.mean(sv), 4) if sv else 0.0,
        "p50": round(pct(sv, 0.50), 4),
        "p95": round(pct(sv, 0.95), 4),
        "p99": round(pct(sv, 0.99), 4),
    }


def benchmark_component_stages(reqs):
    prep_ms = []
    parse_ms = []
    obs_no_search_ms = []
    obs_with_search_ms = []
    search_call_ms = []
    finish_ms = []
    req_e2e_ms = []

    tools = E.Tools()
    agent = MA.Agent(tools)
    cat_cache = S.load_catalogue()  # warm index before measuring lookup latency

    # Micro-benchmark S.search directly inside wrapper without changing Agent
    class MeasuringTools(E.Tools):
        def search(self, query="", filters=None, k=10):
            t0 = time.perf_counter_ns()
            hits = super().search(query, filters, k)
            search_call_ms.append((time.perf_counter_ns() - t0) / 1e6)
            return hits

    mtools = MeasuringTools()
    magent = MA.Agent(mtools)

    tracemalloc.start()
    for req in reqs:
        mtools.searches = 0
        magent.start(req["id"])
        words = req["words"]
        t_req0 = time.perf_counter_ns()

        for k in range(1, len(words) + 1):
            pref = words[:k]
            t0 = time.perf_counter_ns()
            agent_core._preprocess(pref)
            prep_ms.append((time.perf_counter_ns() - t0) / 1e6)

            t1 = time.perf_counter_ns()
            agent_core.parse(pref)
            parse_ms.append((time.perf_counter_ns() - t1) / 1e6)

            s_before = mtools.searches
            t2 = time.perf_counter_ns()
            magent.observe(words[k - 1])
            dt_obs = (time.perf_counter_ns() - t2) / 1e6
            if mtools.searches > s_before:
                obs_with_search_ms.append(dt_obs)
            else:
                obs_no_search_ms.append(dt_obs)

        t3 = time.perf_counter_ns()
        magent.finish()
        finish_ms.append((time.perf_counter_ns() - t3) / 1e6)
        req_e2e_ms.append((time.perf_counter_ns() - t_req0) / 1e6)

    cur_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "preprocess_ms": stats_summary(prep_ms),
        "parse_ms": stats_summary(parse_ms),
        "observe_no_search_ms": stats_summary(obs_no_search_ms),
        "observe_with_search_ms": stats_summary(obs_with_search_ms),
        "catalogue_search_ms": stats_summary(search_call_ms),
        "finish_ms": stats_summary(finish_ms),
        "e2e_request_ms": stats_summary(req_e2e_ms),
        "memory_kb": {"current": round(cur_mem / 1024, 2), "peak": round(peak_mem / 1024, 2)},
    }


def benchmark_extreme_workloads():
    tools = E.Tools()
    ag = MA.Agent(tools)
    # 100-word conversational stream
    words_100 = ["um"] * 90 + "hi want navy Loomsy casual sneakers within 4500 size 7 please".split()
    t0 = time.perf_counter_ns()
    per_tok = []
    ag.start("long_100w")
    for w in words_100:
        ts = time.perf_counter_ns()
        ag.observe(w)
        per_tok.append((time.perf_counter_ns() - ts) / 1e6)
    fin_pid = ag.finish()
    total_100_ms = (time.perf_counter_ns() - t0) / 1e6

    # Adversarial multi-correction burst
    corr_words = "gold Urbanyx cap oops wait navy Loomsy slides sorry casual sneakers oops black size 8 nahi size 7 under 4500 please".split()
    corr_tok = []
    t1 = time.perf_counter_ns()
    ag.start("adv_corr")
    for w in corr_words:
        ts = time.perf_counter_ns()
        ag.observe(w)
        corr_tok.append((time.perf_counter_ns() - ts) / 1e6)
    ag.finish()
    total_corr_ms = (time.perf_counter_ns() - t1) / 1e6

    return {
        "long_100w": {"total_ms": round(total_100_ms, 3), "per_token_ms": stats_summary(per_tok), "final_pid": fin_pid},
        "adversarial_correction_burst": {"total_ms": round(total_corr_ms, 3), "per_token_ms": stats_summary(corr_tok)},
    }


def benchmark_concurrency(reqs, workers_list=(1, 8, 16)):
    def worker_task(req):
        t0 = time.perf_counter_ns()
        tl = E.Tools()
        ag = MA.Agent(tl)
        ag.start(req["id"])
        for w in req["words"]:
            ag.observe(w)
        ag.finish()
        return (time.perf_counter_ns() - t0) / 1e6, len(req["words"])

    out = {}
    sample = reqs[:200]
    for nw in workers_list:
        t_all0 = time.perf_counter_ns()
        if nw == 1:
            res = [worker_task(r) for r in sample]
        else:
            with ThreadPoolExecutor(max_workers=nw) as ex:
                res = list(ex.map(worker_task, sample))
        wall_s = (time.perf_counter_ns() - t_all0) / 1e9
        lats = [r[0] for r in res]
        tot_toks = sum(r[1] for r in res)
        out[f"workers_{nw}"] = {
            "requests": len(sample),
            "wall_sec": round(wall_s, 3),
            "req_per_sec": round(len(sample) / max(0.001, wall_s), 1),
            "tokens_per_sec": round(tot_toks / max(0.001, wall_s), 1),
            "e2e_ms": stats_summary(lats),
        }
    return out


def compute_anticipation_metrics(name, path: Path):
    reqs = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]

    class TrackingTools(E.Tools):
        def __init__(self):
            super().__init__()
            self.non_empty = 0

        def search(self, query="", filters=None, k=10):
            hits = super().search(query, filters, k)
            if hits:
                self.non_empty += 1
            return hits

    tools = TrackingTools()
    agent = MA.Agent(tools)
    results = []
    exact_matches = 0
    total_searches = 0
    total_non_empty = 0
    corr_total = 0
    corr_ok = 0
    oracle_sum = 0.0

    for req in reqs:
        tools.searches = 0
        tools.non_empty = 0
        agent.start(req["id"])
        commits, current, reported = [], None, None
        for t, w in enumerate(req["words"], 1):
            out = agent.observe(w)
            if out and isinstance(out, dict):
                if out.get("commit") and out["commit"] != current:
                    current = out["commit"]
                    commits.append((t, current))
                if out.get("filters") is not None:
                    reported = out["filters"]
        final = agent.finish() or current
        rec = E.score_one(req, commits, final, tools.searches, reported)
        results.append(rec)

        total_searches += tools.searches
        total_non_empty += tools.non_empty

        gold = {k: str(v).lower() for k, v in req.get("filters", {}).items() if v is not None}
        rep = {k: str(v).lower() for k, v in (reported or {}).items() if v is not None}
        if gold == rep:
            exact_matches += 1
        if "correction" in req.get("tags", []):
            corr_total += 1
            if rec["correct"] and rec["wrong_commits"] == 0:
                corr_ok += 1
        n = len(req["words"])
        oracle_sum += 100.0 * (E.W_CORRECT + E.W_EARLY * ((n - req.get("earliest", n)) / n))

    base_res, _ = E.run(E.BaselineAgent, reqs)
    bs = E.summarise(base_res)
    s = E.summarise(results)
    n_req = len(reqs)
    total_wasted = sum(r["wasted"] for r in results)

    return {
        "dataset": name,
        "requests": n_req,
        "shelfward_acc": round(s["accuracy"], 4),
        "baseline_acc": round(bs["accuracy"], 4),
        "shelfward_score": round(s["score"], 2),
        "baseline_score": round(bs["score"], 2),
        "anticipation_advantage_pts": round(s["score"] - bs["score"], 2),
        "accuracy_gain_pts": round(100.0 * (s["accuracy"] - bs["accuracy"]), 1),
        "wrong_commits": s["wrong_commits"],
        "early_share": round(s["early_share"], 4),
        "useful_anticipation_rate": round(sum(1 for r in results if r["early_words"] > 0) / n_req, 4),
        "search_precision": round(total_non_empty / max(1, total_searches), 4),
        "wasted_search_rate": round(total_wasted / max(1, total_searches), 4),
        "correction_recovery_rate": round(corr_ok / corr_total, 4) if corr_total else None,
        "constraint_satisfaction_rate": round(exact_matches / n_req, 4),
        "decision_regret_vs_oracle": round((oracle_sum / n_req) - s["score"], 2),
        "search_efficiency": round(s["accuracy"] / max(0.01, s["searches"]), 4),
    }


def main():
    dev_reqs = [json.loads(l) for l in (FILES_DIR / "dev.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    val_reqs = [json.loads(l) for l in (ROOT / "reports" / "round2" / "datasets" / "round2_val.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    # Warm catalogue load
    S.load_catalogue()

    data = {
        "component_latency_dev": benchmark_component_stages(dev_reqs),
        "component_latency_round2_val": benchmark_component_stages(val_reqs),
        "extreme_workloads": benchmark_extreme_workloads(),
        "concurrency_dev": benchmark_concurrency(dev_reqs, (1, 8, 16)),
        "anticipation_vs_baseline": {
            "dev": compute_anticipation_metrics("dev", FILES_DIR / "dev.jsonl"),
            "heldout_synth": compute_anticipation_metrics("heldout_synth", ROOT / "tests" / "heldout_synth.jsonl"),
            "heldout_llm_tune": compute_anticipation_metrics("heldout_llm_tune", ROOT / "tests" / "heldout_llm_tune.jsonl"),
            "mutation": compute_anticipation_metrics("mutation", ROOT / "tests" / "mutation.jsonl"),
            "round2_dev": compute_anticipation_metrics("round2_dev", ROOT / "reports" / "round2" / "datasets" / "round2_dev.jsonl"),
            "round2_val": compute_anticipation_metrics("round2_val", ROOT / "reports" / "round2" / "datasets" / "round2_val.jsonl"),
        },
    }

    out_p = ROOT / "reports" / "round2" / "latency_results.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Saved {out_p}")
    print("DEV E2E (ms):", data["component_latency_dev"]["e2e_request_ms"])
    print("DEV OBS (no search ms):", data["component_latency_dev"]["observe_no_search_ms"])
    print("DEV CONCURRENCY:", data["concurrency_dev"])
    for k, v in data["anticipation_vs_baseline"].items():
        print(f"  {k:18}: advantage=+{v['anticipation_advantage_pts']} score={v['shelfward_score']} vs base={v['baseline_score']}, corr_rec={v['correction_recovery_rate']}, srch_prec={v['search_precision']}")


if __name__ == "__main__":
    main()
