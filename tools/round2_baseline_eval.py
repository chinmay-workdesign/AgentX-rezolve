"""Phase 1 Baseline Measurement & Deliverables Audit Script (read-only).

Measures A (Correctness & Slot P/R/F1), B (Anticipation), C (Efficiency &
Latency/Memory), D (Robustness by tag & mutation), and E (Deliverables health)
across all existing datasets without modifying any agent code.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import statistics
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
for p in (str(ROOT), str(FILES_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import agent_core  # noqa: E402
import evaluate as E  # noqa: E402
import my_agent as MA  # noqa: E402
import search as S  # noqa: E402


class AuditingTools:
    """Wraps `evaluate.Tools` to record search call keys, timings, and hit counts."""

    def __init__(self, cat_rows):
        self.searches = 0
        self.cat_rows = cat_rows
        self.calls = []

    def search(self, query="", filters=None, k=10):
        self.searches += 1
        hits = S.search(query, filters, k)
        key = tuple(sorted((k2, str(v2).lower()) for k2, v2 in (filters or {}).items() if v2 is not None))
        total_match = _count_matches(self.cat_rows, filters or {})
        self.calls.append((key, total_match, len(hits)))
        return hits

    def record_search(self, n=1):
        self.searches += n


def _count_matches(rows, filters):
    want = {k: str(filters[k]).lower() for k in S.FILTER_FIELDS if filters.get(k) is not None}
    mp = filters.get("max_price")
    mnp = filters.get("min_price")
    c = 0
    for r in rows:
        if any(r[k].lower() != v for k, v in want.items()):
            continue
        if mp is not None and r["price"] > mp:
            continue
        if mnp is not None and r["price"] < mnp:
            continue
        c += 1
    return c


def boot_ci(vals, n_boot=1000, seed=42):
    rng = random.Random(seed)
    n = len(vals)
    if not n:
        return (0.0, 0.0)
    means = [sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot)]
    means.sort()
    return (round(means[int(0.025 * n_boot)], 2), round(means[int(0.975 * n_boot)], 2))


def percentile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(q * (len(sorted_vals) - 1))))
    return sorted_vals[idx]


def evaluate_suite(name, path: Path, cat_rows):
    reqs = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    tracemalloc.start()
    tools = AuditingTools(cat_rows)
    agent = MA.Agent(tools)

    results = []
    word_lat_ms = []
    exact_filter_matches = 0
    slot_tp = Counter()
    slot_fp = Counter()
    slot_fn = Counter()

    first_search_tokens = []
    first_search_shares = []
    search_leads = []
    premature_search_reqs = 0
    duplicate_search_calls = 0
    missed_early_commits = 0
    helped_early = 0
    caused_wasted = 0
    oracle_total_score = 0.0

    slot_keys = ("category", "colour", "size", "brand", "max_price", "min_price")

    for req in reqs:
        tools.searches = 0
        tools.calls.clear()
        agent.start(req["id"])
        words = req["words"]
        n = len(words)
        gold = {k: v for k, v in req.get("filters", {}).items() if v is not None}

        commits = []
        current = None
        reported = None
        first_search_t = None
        req_premature = False
        seen_keys_req = Counter()
        search_events = []  # (t, key, total_match)

        for t, w in enumerate(words, 1):
            c_before = len(tools.calls)
            t0 = time.perf_counter_ns()
            out = agent.observe(w)
            word_lat_ms.append((time.perf_counter_ns() - t0) / 1e6)
            for key, total_match, _ in tools.calls[c_before:]:
                if first_search_t is None:
                    first_search_t = t
                seen_keys_req[key] += 1
                search_events.append((t, key, total_match))
            if out and isinstance(out, dict):
                if out.get("commit") and out["commit"] != current:
                    current = out["commit"]
                    commits.append((t, current))
                if out.get("filters") is not None:
                    reported = out["filters"]

        c_fin = len(tools.calls)
        final = agent.finish() or current
        for key, total_match, _ in tools.calls[c_fin:]:
            if first_search_t is None:
                first_search_t = n
            seen_keys_req[key] += 1

        duplicate_search_calls += sum(max(0, cnt - 1) for cnt in seen_keys_req.values())
        final_slots = {k: v for k, v in (reported or {}).items() if v is not None}
        final_key = tuple(sorted((k2, str(v2).lower()) for k2, v2 in final_slots.items()))
        for _, skey, smatch in search_events:
            if smatch == 0 or skey != final_key:
                req_premature = True
        if req_premature:
            premature_search_reqs += 1

        rec = E.score_one(req, commits, final, tools.searches, reported)
        results.append(rec)

        earliest = req.get("earliest", n)
        oracle_total_score += 100.0 * (E.W_CORRECT + E.W_EARLY * ((n - earliest) / n))
        first_commit_t = commits[0][0] if commits else None
        if earliest < n and (first_commit_t is None or first_commit_t > earliest):
            missed_early_commits += 1
        if rec["early_words"] > 0:
            helped_early += 1
        if rec["wasted"] > 0:
            caused_wasted += 1

        if first_search_t is not None:
            first_search_tokens.append(first_search_t)
            first_search_shares.append(first_search_t / n)
            search_leads.append(n - first_search_t)
        else:
            first_search_tokens.append(n)
            first_search_shares.append(1.0)
            search_leads.append(0)

        norm_rep = {k: str(final_slots[k]).lower() for k in final_slots}
        norm_gold = {k: str(gold[k]).lower() for k in gold}
        if norm_rep == norm_gold:
            exact_filter_matches += 1
        for k in slot_keys:
            rv = norm_rep.get(k)
            gv = norm_gold.get(k)
            if rv is not None and gv is not None:
                if rv == gv:
                    slot_tp[k] += 1
                else:
                    slot_fp[k] += 1
                    slot_fn[k] += 1
            elif rv is not None and gv is None:
                slot_fp[k] += 1
            elif rv is None and gv is not None:
                slot_fn[k] += 1

    _, peak_mem_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # BaselineAgent paired comparison
    base_res, base_lat = E.run(E.BaselineAgent, reqs)
    base_sum = E.summarise(base_res)

    s = E.summarise(results)
    lat_sorted = sorted(word_lat_ms)
    n_req = len(reqs)

    slot_prf = {}
    for k in slot_keys:
        tp, fp, fn = slot_tp[k], slot_fp[k], slot_fn[k]
        if tp + fp + fn == 0:
            continue
        prec = tp / (tp + fp) if (tp + fp) else 1.0
        rec_s = tp / (tp + fn) if (tp + fn) else 1.0
        f1 = (2 * prec * rec_s / (prec + rec_s)) if (prec + rec_s) else 0.0
        slot_prf[k] = {"precision": round(prec, 4), "recall": round(rec_s, 4), "f1": round(f1, 4), "tp": tp, "fp": fp, "fn": fn}

    by_tag = {}
    tags = sorted({t for r in results for t in r.get("tags", [])}) + ["plain"]
    for tag in tags:
        sub = [r for r in results if (tag in r.get("tags", [])) or (tag == "plain" and not r.get("tags"))]
        if sub:
            st = E.summarise(sub)
            st["score_ci95"] = boot_ci([100.0 * r["score"] for r in sub])
            by_tag[tag] = st

    # Mutation breakdown if mut_type present
    by_mut = {}
    if any("mut_type" in r for r in reqs):
        mut_groups = defaultdict(list)
        for req_obj, res_obj in zip(reqs, results):
            mut_groups[req_obj.get("mut_type", "unknown")].append(res_obj)
        for mname, sub in sorted(mut_groups.items()):
            ms = E.summarise(sub)
            ms["score_ci95"] = boot_ci([100.0 * r["score"] for r in sub])
            by_mut[mname] = ms

    fa = E.filter_accuracy(results)
    return {
        "dataset": name,
        "path": str(path.relative_to(ROOT)),
        "requests": n_req,
        "correctness": {
            "accuracy": round(s["accuracy"], 4),
            "exact_gold_filter_match_rate": round(exact_filter_matches / n_req, 4),
            "wrong_commits": s["wrong_commits"],
            "requests_with_wrong_commit": s["requests_with_wrong_commit"],
            "missed_early_commit_rate": round(missed_early_commits / n_req, 4),
            "premature_search_request_rate": round(premature_search_reqs / n_req, 4),
            "filter_accuracy": {k: round(v, 4) for k, v in fa[1].items()} if fa else None,
            "slot_prf": slot_prf,
        },
        "anticipation": {
            "early_share": round(s["early_share"], 4),
            "oracle_share": round(s["oracle_share"], 4) if s["oracle_share"] is not None else None,
            "oracle_score": round(oracle_total_score / n_req, 2),
            "early_words_mean": round(s["early_words"], 3),
            "avg_first_search_token": round(statistics.mean(first_search_tokens), 2),
            "avg_first_search_share": round(statistics.mean(first_search_shares), 4),
            "search_lead_time_words": round(statistics.mean(search_leads), 2),
            "helped_early_rate": round(helped_early / n_req, 4),
            "caused_wasted_rate": round(caused_wasted / n_req, 4),
        },
        "efficiency": {
            "searches_per_req": round(s["searches"], 3),
            "wasted_per_req": round(s["wasted"], 3),
            "duplicate_search_calls": duplicate_search_calls,
            "latency_ms_mean": round(statistics.mean(lat_sorted), 4),
            "latency_ms_p50": round(percentile(lat_sorted, 0.50), 4),
            "latency_ms_p95": round(percentile(lat_sorted, 0.95), 4),
            "latency_ms_p99": round(percentile(lat_sorted, 0.99), 4),
            "peak_memory_kb": round(peak_mem_bytes / 1024.0, 2),
        },
        "score": round(s["score"], 2),
        "score_ci95": boot_ci([100.0 * r["score"] for r in results]),
        "baseline_agent": {
            "accuracy": round(base_sum["accuracy"], 4),
            "wrong_commits": base_sum["wrong_commits"],
            "searches": round(base_sum["searches"], 3),
            "score": round(base_sum["score"], 2),
            "latency_ms_mean": round(1000.0 * statistics.mean(base_lat), 4) if base_lat else 0.0,
        },
        "by_tag": by_tag,
        "by_mut": by_mut,
    }


def evaluate_abstention_probes():
    """Evaluate safety abstention behavior on ambiguous, incomplete, & trapping prefixes."""
    probes = [
        ("ambiguous_colour_or", "Loomsy black or navy sneakers size 7 under 4500 for travel", False),
        ("ambiguous_size_or", "Loomsy navy sneakers size 7 or 8 under 4500 please", False),
        ("open_correction_tail", "Loomsy navy sneakers size 7 under 4500 oops", False),
        ("unknown_token_hold", "Loomsy navy zorbax sneakers size 7 under 4500 please", False),
        ("incomplete_number", "Loomsy navy sneakers size 7 under forty", False),
        ("negation_hold", "Loomsy sneakers size 7 under 4500 not black", False),
        ("tail_hazard_word", "Loomsy navy sneakers under 4500 size 7 i", False),
        ("clean_commit_ok", "hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it", True),
    ]
    passed = 0
    details = []
    for name, txt, expect_commit in probes:
        tools = E.Tools()
        ag = MA.Agent(tools)
        ag.start(name)
        commits = []
        for idx, w in enumerate(txt.split(), 1):
            out = ag.observe(w)
            if out and out.get("commit"):
                commits.append((idx, out["commit"]))
        ok = (bool(commits) == expect_commit)
        if ok:
            passed += 1
        details.append({"probe": name, "expect_commit": expect_commit, "commits": commits, "passed": ok})
    return {"passed": passed, "total": len(probes), "rate": round(passed / len(probes), 4), "details": details}


def check_deliverables():
    from fastapi.testclient import TestClient
    from demo.app import app

    client = TestClient(app)
    checks = {}
    checks["html_200"] = client.get("/").status_code == 200
    checks["benchmark_200"] = client.get("/api/benchmark").status_code == 200
    checks["dev_requests_200"] = client.get("/api/dev_requests").status_code == 200
    checks["catalogue_summary_200"] = client.get("/api/catalogue_summary").status_code == 200
    sim = client.post("/api/simulate", json={"text": "black Pacevo running shoes size 9 under 4000"})
    checks["simulate_200"] = sim.status_code == 200 and sim.json().get("final_pid") is not None
    tr = client.post("/api/trace", json={"text": "black Pacevo running shoes size 9 under 4000", "include_baseline": True})
    checks["trace_200"] = tr.status_code == 200 and len(tr.json().get("frames", [])) > 0
    mut = client.post("/api/mutate", json={"text": "black Pacevo running shoes size 9 under 4000", "mutation": "typo"})
    checks["mutate_200"] = mut.status_code == 200
    return checks


def main():
    cat_rows = S.load_catalogue()
    suites = [
        ("dev", FILES_DIR / "dev.jsonl"),
        ("heldout_synth", ROOT / "tests" / "heldout_synth.jsonl"),
        ("heldout_llm_tune", ROOT / "tests" / "heldout_llm_tune.jsonl"),
        ("heldout_llm_untouched", ROOT / "tests" / "heldout_llm_untouched.jsonl"),
        ("mutation", ROOT / "tests" / "mutation.jsonl"),
    ]
    report = {
        "suites": {name: evaluate_suite(name, p, cat_rows) for name, p in suites},
        "abstention_probes": evaluate_abstention_probes(),
        "deliverables_health": check_deliverables(),
    }
    out_path = ROOT / "reports" / "round2" / "baseline" / "baseline_metrics.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved {out_path}")
    for name, s in report["suites"].items():
        print(
            f"{name:22} acc={s['correctness']['accuracy']:.3f} exact_f={s['correctness']['exact_gold_filter_match_rate']:.3f} "
            f"wrong={s['correctness']['wrong_commits']} early={s['anticipation']['early_share']:.1%} "
            f"srch={s['efficiency']['searches_per_req']:.2f} p50={s['efficiency']['latency_ms_p50']:.3f}ms "
            f"p95={s['efficiency']['latency_ms_p95']:.3f}ms score={s['score']:.2f} (base={s['baseline_agent']['score']:.2f})"
        )


if __name__ == "__main__":
    main()
