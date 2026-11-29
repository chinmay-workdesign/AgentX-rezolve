"""Phase 2: Systematic adversarial probe of hidden assumptions (a through n)."""
import json
import math
from pathlib import Path
import random
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
sys.path.insert(0, str(FILES_DIR))

import agent_core  # noqa: E402
import evaluate as E  # noqa: E402
import lex  # noqa: E402
import my_agent as MA  # noqa: E402
import search as S  # noqa: E402


def wilson_ci(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def bootstrap_ci(scores, n_boot=1000, seed=42):
    rng = random.Random(seed)
    n = len(scores)
    means = []
    for _ in range(n_boot):
        sample = [scores[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def main():
    cat = S.load_catalogue()
    with open(FILES_DIR / "dev.jsonl", encoding="utf-8") as fh:
        dev = [json.loads(line) for line in fh if line.strip()]

    print("=== [b] TOKENIZATION PROBES ===")
    b_cases = [
        ("glued_UK10", "black sneakers UK10 under 3000"),
        ("glued_9uk", "black sneakers 9uk under 3000"),
        ("glued_size9", "black sneakers size-9 under 3000"),
        ("punct_combo", "size 8, M. ₹1,000. Rs. 2.5k,"),
        ("emoji_glued", "black👟 sneakers🔥 size 9"),
        ("devanagari_digits", "black sneakers size ९ under १५००"),
        ("devanagari_hindi", "काला sneakers size 9"),
        ("repeated_words", "black black sneakers size 9 9 under 3000"),
    ]
    for name, txt in b_cases:
        sl, m = agent_core.parse(txt.split())
        print(f"  {name:20} -> slots={sl} unk={m['unknown_tokens']}")

    print("\n=== [c] SIZE PARSING & NON-SIZED CATEGORIES ===")
    c_cases = [
        ("non_sized_small_bag", "small black Carrafel backpack under 2000"),
        ("non_sized_large_watch", "large gold Tikkra watch under 5000"),
        ("size_vs_price_under", "black running shoes under 2000 rupees"),
        ("triple_xl", "triple XL black hoodie"),
        ("jeans_waist_28", "blue jeans 28 waist"),
    ]
    for name, txt in c_cases:
        sl, m = agent_core.parse(txt.split())
        hits = S.search("", sl, k=5)
        print(f"  {name:22} -> slots={sl} direct_hits={len(hits)} lc={m['low_confidence']}")

    print("\n=== [d] PRICE PARSING & min_price ===")
    d_cases = [
        ("around_2000", "black sneakers around 2000"),
        ("between_1k_2k", "black sneakers between 1000 and 2000"),
        ("at_least_1500", "black sneakers at least 1500"),
        ("above_3000", "black running shoes above 3000"),
        ("over_2500", "navy hoodie over 2500"),
    ]
    for name, txt in d_cases:
        sl, m = agent_core.parse(txt.split())
        print(f"  {name:18} -> slots={sl} unk={m['unknown_tokens']}")

    print("\n=== [e] COLOUR/BRAND/CATEGORY CONTEXT TRAPS ===")
    e_cases = [
        ("dark_grey", "dark grey hoodie size M"),
        ("gold_gift_context", "black watch as gold gift under 4000"),
        ("black_friday_trap", "blue kurta black friday deal size M"),
        ("large_quantity_trap", "shirt in blue for a large group"),
        ("brand_typo_pacevoo", "black Pacevoo running shoes size 9 under 4000"),
    ]
    for name, txt in e_cases:
        sl, m = agent_core.parse(txt.split())
        print(f"  {name:22} -> slots={sl} unk={m['unknown_tokens']} lc={m['low_confidence']}")

    print("\n=== [f] CORRECTION & AMBIGUITY TRAPS ===")
    f_cases = [
        ("cant_wait_fp", "black Pacevo running shoes size 9 under 4000 can't wait"),
        ("do_you_have_hindi_2", "do you have black Pacevo running shoes size 9 under 4000"),
        ("no_brand_pref", "black sneakers size 9 under 3000 no brand preference"),
        ("or_ambiguity_col", "Loomsy black or navy sneakers size 7 under 4500 for travel"),
        ("or_ambiguity_size", "Loomsy navy sneakers size 7 or 8 under 4500 please"),
        ("markerless_edit", "black, white Pacevo running shoes size 9 under 4000"),
        ("markerless_size", "XS, L Loomsy dress in maroon under 2500"),
    ]
    for name, txt in f_cases:
        tools = E.Tools()
        ag = MA.Agent(tools, delay=1, min_slots=4)
        ag.start(name)
        commits = []
        for idx, w in enumerate(txt.split(), 1):
            out = ag.observe(w)
            if out and out.get("commit"):
                commits.append((idx, out["commit"]))
        sl, m = agent_core.parse(txt.split())
        print(f"  {name:22} -> slots={sl} oc={m['open_corr']} lc={m['low_confidence']} commits={commits}")

    print("\n=== [g] LATE CONSTRAINT CONTRADICTION AFTER COMMIT ===")
    tools = E.Tools()
    ag = MA.Agent(tools, delay=1, min_slots=4)
    ag.start("contradict")
    # First commits P0086, then user says "actually white" or "in green"
    seq = "hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it actually in green".split()
    commits = []
    for idx, w in enumerate(seq, 1):
        out = ag.observe(w)
        if out and out.get("commit"):
            commits.append((idx, out["commit"], w))
    fin = ag.finish()
    print(f"  commits={commits}, finish()={fin}")

    print("\n=== [h] POLICY STATS: BOOTSTRAP CI, P(trailing corr | unique), 5-FOLD CV ===")
    res_d0, _ = E.run(lambda t: MA.Agent(t, delay=0, min_slots=4), dev)
    res_d1, _ = E.run(lambda t: MA.Agent(t, delay=1, min_slots=4), dev)
    sc_d0 = [100 * r["score"] for r in res_d0]
    sc_d1 = [100 * r["score"] for r in res_d1]
    print(f"  DELAY=0 dev score={sum(sc_d0)/len(sc_d0):.2f} 95% CI={tuple(round(x,2) for x in bootstrap_ci(sc_d0))} wrong={sum(r['wrong_commits'] for r in res_d0)}")
    print(f"  DELAY=1 dev score={sum(sc_d1)/len(sc_d1):.2f} 95% CI={tuple(round(x,2) for x in bootstrap_ci(sc_d1))} wrong={sum(r['wrong_commits'] for r in res_d1)}")

    # Estimate P(trailing correction | unique state reached early at DELAY=0)
    unique_reached = 0
    trailing_wrong = 0
    terminal_filler_when_unique = []
    for r, req in zip(res_d0, dev):
        if r["commits"]:
            unique_reached += 1
            t_commit = r["commits"][0][0]
            w_at = agent_core.clean(req["words"][t_commit - 1]).lower()
            is_wrong = r["wrong_commits"] > 0
            if is_wrong:
                trailing_wrong += 1
            has_punct = req["words"][t_commit - 1].endswith((".", ",", "!", "?"))
            terminal_filler_when_unique.append((is_wrong, w_at, has_punct, req["id"]))
    p_hat = trailing_wrong / max(1, unique_reached)
    ci = wilson_ci(trailing_wrong, unique_reached)
    # Break-even: max earliness gain if right ~ 0.6 * 0.25 = 0.15; loss if wrong = 1.0 + 0.15 = 1.15
    breakeven_p = 0.15 / (1.0 + 0.15)
    print(f"  P(trailing_corr | unique at DELAY=0) = {trailing_wrong}/{unique_reached} = {p_hat:.3f}, 95% Wilson CI=({ci[0]:.3f}, {ci[1]:.3f}), break-even p < {breakeven_p:.3f}")

    # 5-fold CV by request checking whether terminal cue (period/please/thanks) predicts safety
    rng = random.Random(42)
    idxs = list(range(len(terminal_filler_when_unique)))
    rng.shuffle(idxs)
    cv_wrong = 0
    for fold in range(5):
        test_i = set(idxs[fold::5])
        for i in test_i:
            is_wrong, w_at, has_punct, _ = terminal_filler_when_unique[i]
            # Suppose a heuristic commits at DELAY=0 only if terminal word is please/thanks/period
            if w_at in ("please", "thanks", "thank") and is_wrong:
                cv_wrong += 1
    print(f"  Terminal please/thanks heuristic 5-fold CV wrong commits: {cv_wrong}")

    print("\n=== [i] CATALOGUE UNIQUENESS & TIE-BREAKS ===")
    # Check how many (cat, col, brand, size) have >1 price
    from collections import defaultdict
    groups = defaultdict(list)
    for p in cat:
        groups[(p["category"], p["colour"], p["brand"], p["size"])].append(p)
    multi = sum(1 for v in groups.values() if len(v) > 1)
    exact_price_ties = sum(1 for v in groups.values() if len(v) > len({x["price"] for x in v}))
    print(f"  (cat,col,brand,size) groups with >1 product: {multi}; with identical price: {exact_price_ties}")

    print("\n=== [l] MULTI-REQUEST STATE LEAKAGE & [m] EXTREME ROBUSTNESS ===")
    tools = E.Tools()
    ag = MA.Agent(tools)
    # Run normal request then empty, 1-word, 100-word
    ag.start("r1")
    for w in "black Pacevo running shoes size 9 under 4000 please".split():
        ag.observe(w)
    f1 = ag.finish()
    ag.start("r2_empty")
    f2 = ag.finish()
    ag.start("r3_oneword")
    ag.observe("sneakers")
    f3 = ag.finish()
    ag.start("r4_100words")
    t0 = time.perf_counter()
    for _ in range(95):
        ag.observe("um")
    for w in "navy Pacevo sneakers size 8 under 4000".split():
        ag.observe(w)
    dt_ms = (time.perf_counter() - t0) * 1000
    f4 = ag.finish()
    print(f"  r1={f1}, r2_empty={f2} (must be None, not leaked!), r3_oneword={f3}, r4_100words={f4} ({dt_ms:.2f} ms total)")


if __name__ == "__main__":
    main()
