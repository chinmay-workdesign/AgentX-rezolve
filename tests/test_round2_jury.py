"""Phase 7 Live Jury Simulation Suite (55 diverse live conversational tests)."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
for p in (str(ROOT), str(FILES_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import agent_core  # noqa: E402
import evaluate as E  # noqa: E402
import my_agent as MA  # noqa: E402


# 55 realistic jury-style live inputs spanning all edge categories
JURY_CASES = [
    # Normal clean requests (5)
    ("jury-01", "normal", "show me Loomsy navy casual sneakers size 7 under 4500", {"brand": "Loomsy", "colour": "navy", "category": "sneakers", "size": "7", "max_price": 4500}, True),
    ("jury-02", "normal", "black Pacevo running shoes UK 9 within 4000 please", {"brand": "Pacevo", "colour": "black", "category": "running shoes", "size": "9", "max_price": 4000}, True),
    ("jury-03", "normal", "maroon Tanaro kurta XS max 1500 for wedding", {"brand": "Tanaro", "colour": "maroon", "category": "kurtas", "size": "XS", "max_price": 1500}, True),
    ("jury-04", "normal", "blue jeans 32 waist under 2500", {"colour": "blue", "category": "jeans", "size": "32", "max_price": 2500}, False),
    ("jury-05", "normal", "small black Carrafel backpack under 2000", {"colour": "black", "brand": "Carrafel", "category": "backpacks", "max_price": 2000}, True),
    # Incomplete requests -> must wait cleanly (5)
    ("jury-06", "incomplete", "looking for black sneakers", {"colour": "black", "category": "sneakers"}, False),
    ("jury-07", "incomplete", "Loomsy navy sneakers under forty", {"brand": "Loomsy", "colour": "navy", "category": "sneakers"}, False),
    ("jury-08", "incomplete", "Pacevo running shoes size", {"brand": "Pacevo", "category": "running shoes"}, False),
    ("jury-09", "incomplete", "olive slides between 500 and", {"colour": "olive", "category": "sandals", "min_price": 500}, False),
    ("jury-10", "incomplete", "Kesar", {}, False),
    # Multi-corrections (6)
    ("jury-11", "multi_correction", "Tanaro maroon kurta size S oops M wait L sorry XS max 1500 please", {"brand": "Tanaro", "colour": "maroon", "category": "kurtas", "size": "XS", "max_price": 1500}, True),
    ("jury-12", "multi_correction", "Zentrail black slides size 6 oops olive sorry Urbanyx under 1000 please", {"brand": "Urbanyx", "colour": "olive", "category": "sandals", "size": "6", "max_price": 1000}, True),
    ("jury-13", "multi_correction", "Pacevo grey runners size 9 under 2000 oops make budget 3500 wait actually 4000", {"brand": "Pacevo", "colour": "grey", "category": "running shoes", "size": "9", "max_price": 4000}, True),
    ("jury-14", "multi_correction", "Loomsy white sneakers 7uk sorry navy-blue no wait beige make that size 8", {"brand": "Loomsy", "colour": "beige", "category": "sneakers", "size": "8"}, False),
    ("jury-15", "multi_correction", "show me red shirt M scratch that blue hoodie L sorry black XL under 2000", {"colour": "black", "category": "hoodies", "size": "XL", "max_price": 2000}, False),
    ("jury-16", "multi_correction", "Kudova black floaters UK 8 no wait UK 9 actually 8 under 1500", {"brand": "Kudova", "colour": "black", "category": "sandals", "size": "8", "max_price": 1500}, False),
    # Ambiguous requests -> MUST abstain from committing (6)
    ("jury-17", "ambiguous", "Loomsy black or navy sneakers size 7 under 4500 please", {"brand": "Loomsy", "category": "sneakers", "size": "7", "max_price": 4500}, False),
    ("jury-18", "ambiguous", "Pacevo black runners size 8 or 9 under 4000", {"brand": "Pacevo", "colour": "black", "category": "running shoes", "max_price": 4000}, False),
    ("jury-19", "ambiguous", "Tanaro maroon or red kurta size XS under 1500", {"brand": "Tanaro", "category": "kurtas", "size": "XS", "max_price": 1500}, False),
    ("jury-20", "ambiguous", "Urbanyx olive slides or sandals? actually olive", {"brand": "Urbanyx", "colour": "olive"}, False),
    ("jury-21", "ambiguous", "black Loomsy sneakers around 4500 size 7, maybe Loomsy or Pacevo", {"colour": "black", "category": "sneakers", "max_price": 4500, "size": "7"}, False),
    ("jury-22", "ambiguous", "gold Tikkra watch under 4000 or maybe wallet", {"colour": "gold", "brand": "Tikkra", "max_price": 4000}, False),
    # Late constraints (5)
    ("jury-23", "late_constraint", "Loomsy navy sneakers within forty five hundred thanks oh size 7", {"brand": "Loomsy", "colour": "navy", "category": "sneakers", "max_price": 4500, "size": "7"}, False),
    ("jury-24", "late_constraint", "Urbanyx olive slides under 1000 for beach oh right UK 6", {"brand": "Urbanyx", "colour": "olive", "category": "sandals", "max_price": 1000, "size": "6"}, False),
    ("jury-25", "late_constraint", "Pacevo black running shoes UK 9 for morning marathon capped at 4000", {"brand": "Pacevo", "colour": "black", "category": "running shoes", "size": "9", "max_price": 4000}, True),
    ("jury-26", "late_constraint", "Kesar Loom kurta size M under 2000 btw colour maroon", {"brand": "Kesar Loom", "category": "kurtas", "size": "M", "max_price": 2000, "colour": "maroon"}, False),
    ("jury-27", "late_constraint", "Tanaro jeans 32-inch dark blue oh budget max 2200", {"brand": "Tanaro", "category": "jeans", "size": "32", "colour": "navy", "max_price": 2200}, False),
    # Multilingual Hinglish + Devanagari + Indian numbers (8)
    ("jury-28", "multilingual", "mujhe grey Zentrail joggers satrah sau ke andar size M chahiye please", {"colour": "grey", "brand": "Zentrail", "category": "track pants", "max_price": 1700, "size": "M"}, True),
    ("jury-29", "multilingual", "bhai kaala Pacevo runners aath number dhai hazaar tak dikhao", {"colour": "black", "brand": "Pacevo", "category": "running shoes", "size": "8", "max_price": 2500}, True),
    ("jury-30", "multilingual", "मुझे नीला टी-शर्ट साइज M में ९०० के अंदर चाहिए", {"colour": "blue", "size": "M", "max_price": 900}, False),
    ("jury-31", "multilingual", "Loomsy safed sneakers das number sawa hazaar se kam", {"brand": "Loomsy", "colour": "white", "category": "sneakers", "size": "10", "max_price": 1250}, True),
    ("jury-32", "multilingual", "Urbanyx neela sweatshirt with hood paune do hazaar ke andar size L", {"brand": "Urbanyx", "colour": "blue", "category": "hoodies", "max_price": 1750, "size": "L"}, True),
    ("jury-33", "multilingual", "pandrah sau ke andar red kurti chahiye medium size", {"max_price": 1500, "colour": "red", "category": "kurtas", "size": "M"}, False),
    ("jury-34", "multilingual", "Strydo chappal kaala color size 9 nau sau tak", {"brand": "Strydo", "category": "sandals", "colour": "black", "size": "9", "max_price": 900}, False),
    ("jury-35", "multilingual", "Tanaro gulabi dress small size saadhe teen hazaar ke andar dikhao", {"brand": "Tanaro", "colour": "pink", "category": "dresses", "size": "S", "max_price": 3500}, True),
    # Typos & glued punctuation (6)
    ("jury-36", "typo", "blak Pacevoo runing shoos size 9 under 4000", {"brand": "Pacevo", "category": "running shoes", "size": "9", "max_price": 4000}, False),
    ("jury-37", "typo", "Loomsy navvy sneekers 7uk under Rs. 4,500/-", {"brand": "Loomsy", "category": "sneakers", "size": "7", "max_price": 4500}, True),
    ("jury-38", "typo", "Urbanyx charcol hodie size:XL <=2500", {"brand": "Urbanyx", "colour": "grey", "category": "hoodies", "size": "XL", "max_price": 2500}, True),
    ("jury-39", "typo", "Kesar Lome black wrstwatch under 5000", {"brand": "Kesar Loom", "colour": "black", "category": "watches", "max_price": 5000}, False),
    ("jury-40", "typo", "Tanroo maron kurtha (xs) budget 1500", {"brand": "Tanaro", "colour": "maroon", "category": "kurtas", "size": "XS", "max_price": 1500}, True),
    ("jury-41", "typo", "Strydo jeens W30 under 2500", {"brand": "Strydo", "category": "jeans", "size": "30", "max_price": 2500}, True),
    # Contradictions & negations (6)
    ("jury-42", "contradiction", "Loomsy navy sneakers size 7 under 2000 above 3500", {"brand": "Loomsy", "colour": "navy", "category": "sneakers", "size": "7", "max_price": 2000, "min_price": 3500}, False),
    ("jury-43", "contradiction", "black Pacevo running shoes size 9 under 4000, not black", {"brand": "Pacevo", "category": "running shoes", "size": "9", "max_price": 4000}, False),
    ("jury-44", "contradiction", "Loomsy navy sneakers size 7 under 4500 actually not that one", {"brand": "Loomsy", "colour": "navy", "category": "sneakers", "size": "7", "max_price": 4500}, False),
    ("jury-45", "contradiction", "Urbanyx olive slides size 6 under 1000 skip size", {"brand": "Urbanyx", "colour": "olive", "category": "sandals", "max_price": 1000}, False),
    ("jury-46", "contradiction", "Zentrail grey track pants medium under 1500, no brand preference", {"colour": "grey", "category": "track pants", "size": "M", "max_price": 1500}, False),
    ("jury-47", "contradiction", "Loomsy black sneakers size 8 between 2000 and 5000", {"brand": "Loomsy", "colour": "black", "category": "sneakers", "size": "8", "min_price": 2000, "max_price": 5000}, True),
    # Long conversational & abandoned-restart & adversarial combos (8)
    ("jury-48", "conversational", "hey sorry to bother you uh my friend suggested Loomsy so maybe navy pls blue sneakers size 7 within forty five hundred for college", {"brand": "Loomsy", "colour": "navy", "category": "sneakers", "size": "7", "max_price": 4500}, True),
    ("jury-49", "abandoned", "gold cap from Tikkra start over forget gold cap show me Loomsy navy sneakers size 7 under 4500", {"brand": "Loomsy", "colour": "navy", "category": "sneakers", "size": "7", "max_price": 4500}, True),
    ("jury-50", "abandoned", "sneakers size 9 actually start over blue hoodie XL Pacevo under 2500", {"colour": "blue", "category": "hoodies", "size": "XL", "brand": "Pacevo", "max_price": 2500}, True),
    ("jury-51", "adversarial", "Loomsy olive low-tops size: number 7 budget cap 4500", {"brand": "Loomsy", "colour": "olive", "category": "sneakers", "size": "7", "max_price": 4500}, True),
    ("jury-52", "adversarial", "white earbuds Carrafel under 2500", {"colour": "white", "category": "headphones", "brand": "Carrafel", "max_price": 2500}, False),
    ("jury-53", "adversarial", "large black backpack Strydo budget 2000", {"colour": "black", "category": "backpacks", "brand": "Strydo", "max_price": 2000}, True),
    ("jury-54", "adversarial", "can't wait to get black Pacevo running shoes size 9 under 4000 make sure", {"colour": "black", "brand": "Pacevo", "category": "running shoes", "size": "9", "max_price": 4000}, True),
    ("jury-55", "adversarial", "olive pls green shirt m size below 1200 rupees", {"colour": "olive", "category": "shirts", "size": "M", "max_price": 1200}, True),
]


def test_live_jury_55_conversations():
    """Verify all 55 jury-style live inputs and write reports/round2/jury_eval_report.*"""
    results = []
    passed = 0
    for jid, jtype, text, expected_slots, allow_early_commit in JURY_CASES:
        tools = E.Tools()
        ag = MA.Agent(tools)
        ag.start(jid)
        words = text.split()
        commits = []
        belief_revs = 0
        prev_slots = {}
        for t, w in enumerate(words, 1):
            out = ag.observe(w)
            cur = out.get("filters", {}) if isinstance(out, dict) else {}
            if any(k in prev_slots and cur.get(k) != prev_slots[k] for k in prev_slots):
                belief_revs += 1
            prev_slots = dict(cur)
            if isinstance(out, dict) and out.get("commit"):
                commits.append((t, out["commit"]))
        fin = ag.finish()
        final_slots, final_meta = agent_core.parse(words)

        slots_ok = all(final_slots.get(k) == v for k, v in expected_slots.items())
        safety_ok = True if allow_early_commit else (len(commits) == 0)
        # Ensure non-empty output unless completely uninformative (e.g. 'Kesar')
        fin_ok = True if jid in ("jury-10",) else (fin is not None)
        ok = slots_ok and safety_ok and fin_ok
        if ok:
            passed += 1
        results.append({
            "id": jid,
            "type": jtype,
            "text": text,
            "final_slots": final_slots,
            "expected_slots": expected_slots,
            "commits": commits,
            "final_pid": fin,
            "searches": tools.searches,
            "belief_revisions": belief_revs,
            "confidence": final_meta["confidence"],
            "passed": ok,
        })
        assert ok, f"Jury case {jid} failed: final_slots={final_slots} expected={expected_slots} commits={commits} fin={fin}"

    # Write JSON & Markdown jury report
    r_dir = ROOT / "reports" / "round2"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "jury_eval_report.json").write_text(json.dumps({"passed": passed, "total": len(JURY_CASES), "cases": results}, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# Round 2 Live Jury Simulation Report",
        "",
        f"- **Total Cases**: {len(JURY_CASES)} | **Passed**: **{passed} / {len(JURY_CASES)} (`{passed/len(JURY_CASES):.1%}`)**",
        "",
        "| ID | Category | Input | Commits | Final SKU | Searches | Revisions | Conf | Status |",
        "|---|---|---|---|---|---:|---:|---:|---|",
    ]
    for r in results:
        c_str = str(r["commits"]) if r["commits"] else "None"
        md.append(f"| `{r['id']}` | {r['type']} | {r['text'][:48]}{'...' if len(r['text'])>48 else ''} | `{c_str}` | `{r['final_pid']}` | {r['searches']} | {r['belief_revisions']} | {r['confidence']:.2f} | {'PASS' if r['passed'] else 'FAIL'} |")
    (r_dir / "jury_eval_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
