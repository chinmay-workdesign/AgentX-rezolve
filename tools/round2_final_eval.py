"""Phase 8 Final Evaluation & Regression Verification Script.

Evaluates the finalized Shelfward agent across all 8 suites (including the
previously untouched `round2_hidden.jsonl` and `heldout_llm_untouched.jsonl`),
abstention probes, deliverables endpoints, and paired comparison vs
`reports/round2/baseline/baseline_metrics.json`.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
for p in (str(ROOT), str(FILES_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import search as S  # noqa: E402
from tools.round2_baseline_eval import (  # noqa: E402
    check_deliverables,
    evaluate_abstention_probes,
    evaluate_suite,
)


def main():
    cat_rows = S.load_catalogue()
    suites = [
        ("dev", FILES_DIR / "dev.jsonl"),
        ("heldout_synth", ROOT / "tests" / "heldout_synth.jsonl"),
        ("heldout_llm_tune", ROOT / "tests" / "heldout_llm_tune.jsonl"),
        ("heldout_llm_untouched", ROOT / "tests" / "heldout_llm_untouched.jsonl"),
        ("mutation", ROOT / "tests" / "mutation.jsonl"),
        ("round2_dev", ROOT / "reports" / "round2" / "datasets" / "round2_dev.jsonl"),
        ("round2_val", ROOT / "reports" / "round2" / "datasets" / "round2_val.jsonl"),
        ("round2_hidden", ROOT / "reports" / "round2" / "datasets" / "round2_hidden.jsonl"),
    ]

    baseline_path = ROOT / "reports" / "round2" / "baseline" / "baseline_metrics.json"
    baseline_data = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else {}
    base_suites = baseline_data.get("suites", {})

    final_suites = {}
    paired_deltas = {}
    for name, p in suites:
        res = evaluate_suite(name, p, cat_rows)
        final_suites[name] = res
        if name in base_suites:
            b = base_suites[name]
            paired_deltas[name] = {
                "before_acc": b["correctness"]["accuracy"],
                "after_acc": res["correctness"]["accuracy"],
                "delta_acc": round(res["correctness"]["accuracy"] - b["correctness"]["accuracy"], 4),
                "before_wrong": b["correctness"]["wrong_commits"],
                "after_wrong": res["correctness"]["wrong_commits"],
                "before_score": b["score"],
                "after_score": res["score"],
                "delta_score": round(res["score"] - b["score"], 2),
                "before_searches": b["efficiency"]["searches_per_req"],
                "after_searches": res["efficiency"]["searches_per_req"],
            }

    out = {
        "suites": final_suites,
        "paired_vs_pre_round2_baseline": paired_deltas,
        "abstention_probes": evaluate_abstention_probes(),
        "deliverables_health": check_deliverables(),
    }

    out_path = ROOT / "reports" / "round2" / "final_metrics.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"Saved {out_path}")
    for name, res in final_suites.items():
        c = res["correctness"]
        a = res["anticipation"]
        ef = res["efficiency"]
        ci = res["score_ci95"]
        base = res["baseline_agent"]
        print(
            f"  {name:<22} N={res['requests']:>3} acc={c['accuracy']:.4f} "
            f"wrong={c['wrong_commits']} early={a['early_share']:.4f} "
            f"srch={ef['searches_per_req']:.2f} score={res['score']:.2f} CI={ci} "
            f"(BaseAgent: acc={base['accuracy']:.4f}, score={base['score']:.2f})"
        )
    print("Abstention probes:", out["abstention_probes"]["passed"], "/", out["abstention_probes"]["total"])
    print("Deliverables health:", out["deliverables_health"])


if __name__ == "__main__":
    main()
