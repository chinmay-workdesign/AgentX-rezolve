"""Phase 3 Adversarial Corrections, Late Constraints, & State-Integrity Test Suite.

Covers all 12 core adversarial scenarios + multilingual equivalents, plus logs
full token-by-token belief trajectories to `reports/round2/adversarial_trace.json`
and verifies `demo/explain.py` parity across `round2_dev.jsonl`.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
for p in (str(ROOT), str(FILES_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import agent_core  # noqa: E402
from demo.explain import explain_prefix  # noqa: E402
import evaluate as E  # noqa: E402
import my_agent as MA  # noqa: E402


def _run_trace(name: str, text: str):
    tools = E.Tools()
    agent = MA.Agent(tools)
    agent.start(name)
    words = text.split()
    steps = []
    commits = []
    for t, w in enumerate(words, 1):
        before_s = tools.searches
        out = agent.observe(w)
        slots, meta = agent_core.parse(words[:t])
        if out and out.get("commit"):
            commits.append((t, out["commit"]))
        steps.append(
            {
                "t": t,
                "word": w,
                "slots": dict(slots),
                "confidence": meta["confidence"],
                "hazards": {k: meta[k] for k in ("pending", "open_corr", "tail_hazard", "low_confidence", "ambiguous")},
                "search_delta": tools.searches - before_s,
                "commit": out.get("commit") if isinstance(out, dict) else None,
            }
        )
    final = agent.finish()
    return {
        "name": name,
        "text": text,
        "steps": steps,
        "commits": commits,
        "final_pid": final,
        "final_slots": steps[-1]["slots"] if steps else {},
        "searches": tools.searches,
        "would_be_contradictions": agent.would_be_contradictions,
        "committed_contradicted": agent.committed_contradicted,
    }


def test_adversarial_12_scenarios(tmp_path):
    """Verify all 12 adversarial conversation patterns & export structured trace."""
    cases = [
        ("01_colour_after_search", "Loomsy olive sneakers size 7 under 4500 actually navy"),
        ("02_budget_after_search", "Loomsy navy sneakers size 7 under 1500 wait budget 4500"),
        ("03_brand_change", "Zentrail olive slides size 6 under 1000 sorry Urbanyx"),
        ("04_very_late_size", "Loomsy navy sneakers within forty five hundred thanks oh size 7"),
        ("05_contradict_earlier", "Loomsy black sneakers size 7 under 4500 not black, navy"),
        ("06_retract_constraint", "Urbanyx olive slides size 6 under 1000 skip brand"),
        ("07_not_that_one", "Loomsy navy sneakers size 7 under 4500 actually, not that one"),
        ("08_multi_revision", "Tanaro maroon kurta size S oops M wait L sorry XS max 1500"),
        ("09_ambiguous_correction", "Loomsy navy sneakers size 7 under 4500 actually navy or black"),
        ("10_middle_interruption", "Loomsy navy sneakers btw hang on one sec, size 7 under 4500"),
        ("11_contradictory_price_bounds", "Loomsy navy sneakers size 7 under 2000 above 3000"),
        ("12_abandon_and_restart", "gold Tikkra watch start over forget gold watch show me Loomsy navy sneakers size 7 under 4500"),
        ("13_hinglish_multilingual", "mujhe Pacevo kaala runners 9 number nahi aath number chahiye saadhe teen hazaar ke andar"),
        ("14_negation_without_replacement", "Pacevo black running shoes size 9 under 4000, not black"),
    ]
    traces = [_run_trace(name, txt) for name, txt in cases]

    by_name = {t["name"]: t for t in traces}
    assert by_name["01_colour_after_search"]["final_slots"]["colour"] == "navy"
    assert by_name["01_colour_after_search"]["final_pid"] == "P0086"

    assert by_name["02_budget_after_search"]["final_slots"]["max_price"] == 4500
    assert by_name["02_budget_after_search"]["final_pid"] == "P0086"

    assert by_name["03_brand_change"]["final_slots"]["brand"] == "Urbanyx"
    assert by_name["03_brand_change"]["final_pid"] == "P0171"

    assert by_name["04_very_late_size"]["final_slots"]["size"] == "7"
    assert by_name["04_very_late_size"]["final_pid"] == "P0086"

    assert by_name["05_contradict_earlier"]["final_slots"]["colour"] == "navy"
    assert by_name["05_contradict_earlier"]["final_pid"] == "P0086"

    assert "brand" not in by_name["06_retract_constraint"]["final_slots"]

    assert by_name["07_not_that_one"]["steps"][-1]["hazards"]["open_corr"] is True
    assert by_name["07_not_that_one"]["commits"] == []

    assert by_name["08_multi_revision"]["final_slots"]["size"] == "XS"
    assert by_name["08_multi_revision"]["final_pid"] == "P0553"

    assert by_name["09_ambiguous_correction"]["steps"][-1]["hazards"]["ambiguous"] is True
    assert by_name["09_ambiguous_correction"]["commits"] == []

    assert by_name["10_middle_interruption"]["final_pid"] == "P0086"

    assert by_name["11_contradictory_price_bounds"]["steps"][-1]["hazards"]["low_confidence"] is True
    assert by_name["11_contradictory_price_bounds"]["commits"] == []

    assert by_name["12_abandon_and_restart"]["final_slots"]["category"] == "sneakers"
    assert by_name["12_abandon_and_restart"]["final_pid"] == "P0086"

    assert by_name["13_hinglish_multilingual"]["final_slots"]["size"] == "8"
    assert by_name["13_hinglish_multilingual"]["final_slots"]["max_price"] == 3500

    assert "colour" not in by_name["14_negation_without_replacement"]["final_slots"]
    assert by_name["14_negation_without_replacement"]["steps"][-1]["hazards"]["open_corr"] is True
    assert by_name["14_negation_without_replacement"]["commits"] == []

    # Export reproducible artifact under reports/round2/
    out_p = ROOT / "reports" / "round2" / "adversarial_trace.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(traces, indent=2, ensure_ascii=False), encoding="utf-8")
    assert out_p.exists()


def test_round2_dev_and_val_gates():
    """New Round 2 dev & val suites hold >= 0.99 accuracy with zero wrong commits."""
    for name in ("round2_dev.jsonl", "round2_val.jsonl"):
        p = ROOT / "reports" / "round2" / "datasets" / name
        reqs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        res, _ = E.run(MA.Agent, reqs)
        s = E.summarise(res)
        assert s["wrong_commits"] == 0, f"{name}: got wrong commits {s['wrong_commits']}"
        assert s["accuracy"] >= 0.99, f"{name}: accuracy dropped to {s['accuracy']}"


def test_explain_parity_on_round2_dev_sample():
    """demo/explain.py stays 100% consistent with agent_core.parse() on Round 2 prefixes."""
    p = ROOT / "reports" / "round2" / "datasets" / "round2_dev.jsonl"
    reqs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    for req in reqs[:60]:
        words = req["words"]
        for k in range(1, len(words) + 1):
            slots, _ = agent_core.parse(words[:k])
            exp = explain_prefix(words[:k])
            assert exp["slots_explained"] == slots, f"{req['id']} pref {k}"
