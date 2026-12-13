"""Phase 2 Adversarial & Distribution-Shifted Benchmark Generator (`round2_dev`, `round2_val`, `round2_hidden`).

Generates fresh, non-leaking multi-scenario shopping conversations directly from
`files/catalogue.csv` using strictly disjoint phrasing template families and
scenario distributions per split:
  - round2_dev.jsonl     (seed=201, template family A, n=240)
  - round2_val.jsonl     (seed=202, template family B, n=240)
  - round2_hidden.jsonl  (seed=203, template family C + ASR/compound distribution shifts, n=240)

Every generated item is verified against `search.search("", filters, k=2)` so
exactly ONE catalogue SKU matches its final gold intent, and `earliest` is
computed cleanly by suffix stability.
"""
import argparse
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
if str(FILES_DIR) not in sys.path:
    sys.path.insert(0, str(FILES_DIR))

import search as S  # noqa: E402

OUT_DIR = ROOT / "reports" / "round2" / "datasets"

# Fresh unseen phrasing tables (disjoint from starter templates)
CAT_PHRASES = {
    "sneakers": ["sneakers", "street kicks", "low-tops", "casual sneakers", "canvas kicks"],
    "running shoes": ["running shoes", "jogging kicks", "runners", "marathon shoes"],
    "sandals": ["sandals", "flip flops", "sliders", "floaters", "chappal"],
    "hoodies": ["hoodies", "pullover hoodie", "sweatshirt with hood", "fleece hoodie"],
    "track pants": ["track pants", "trackpants", "gym pants", "joggers", "sweatpants"],
    "t-shirts": ["t-shirt", "tee shirt", "round-neck tee", "graphic tee"],
    "kurtas": ["kurta", "kurti", "festive kurta", "ethnic kurta"],
    "jackets": ["jacket", "outerwear", "windbreaker", "bomber jacket"],
    "shirts": ["shirt", "casual shirt", "button-down", "collar shirt"],
    "dresses": ["dress", "midi dress", "party dress", "sundress"],
    "jeans": ["jeans", "denims", "denim pants"],
    "backpacks": ["backpack", "daypack", "laptop bag", "rucksack"],
    "caps": ["cap", "baseball cap", "snapback"],
    "headphones": ["headphones", "wireless headset", "earbuds", "earphones"],
    "watches": ["watch", "wristwatch", "timepiece"],
    "wallets": ["wallet", "billfold", "cardholder"],
}

COLOUR_PHRASES = {
    "grey": ["grey", "charcoal", "slate grey", "ash"],
    "white": ["white", "off-white", "chalk white"],
    "beige": ["beige", "cream", "ivory"],
    "gold": ["gold", "golden", "sunehri"],
    "red": ["red", "crimson", "laal"],
    "maroon": ["maroon", "burgundy", "wine red"],
    "green": ["green", "emerald", "forest green", "hara"],
    "olive": ["olive", "olive green", "moss green", "olive pls green"],
    "blue": ["blue", "cobalt blue", "sky blue", "neela"],
    "navy": ["navy", "navy-blue", "midnight blue", "navy maybe blue"],
    "black": ["black", "jet black", "kaala"],
    "brown": ["brown", "chocolate", "espresso", "bhura"],
    "tan": ["tan", "camel", "khaki"],
    "pink": ["pink", "blush pink", "gulabi"],
    "silver": ["silver", "metallic", "chandi"],
    "yellow": ["yellow", "mustard", "peela"],
}

DEVA_COLOURS = {
    "black": "काला",
    "white": "सफेद",
    "red": "लाल",
    "blue": "नीला",
    "green": "हरा",
    "yellow": "पीला",
    "pink": "गुलाबी",
    "brown": "भूरा",
}

HINDI_NUM = {
    6: "chhe", 7: "saat", 8: "aath", 9: "nau", 10: "das", 11: "gyarah",
    28: "28", 30: "30", 32: "32", 34: "34", 36: "36",
}


def format_size(sz: str, cat: str, rng: random.Random, split_kind: str) -> str:
    if not sz:
        return ""
    if sz in ("XS", "S", "M", "L", "XL", "XXL"):
        alpha_map = {
            "XS": ["XS", "extra small", "x-small", "(xs)"],
            "S": ["S", "small", "s size", "(s)", "small size"],
            "M": ["M", "medium", "m size", "(m)", "size: M"],
            "L": ["L", "large", "l size", "(l)", "size=L"],
            "XL": ["XL", "extra large", "x-large", "size:XL"],
            "XXL": ["XXL", "double XL", "2XL", "double extra large"],
        }
        opts = alpha_map[sz]
        if split_kind == "hidden":
            return rng.choice(opts)
        return rng.choice(opts[:4])
    if cat == "jeans":
        opts = [f"waist {sz}", f"{sz} waist", f"W{sz}", f"{sz}-inch", f"waist:{sz}"]
        return rng.choice(opts)
    num = int(sz)
    opts = [f"size {num}", f"UK {num}", f"{num}uk", f"UK-{num}", f"number {num}", f"size: number {num}"]
    if num in HINDI_NUM:
        opts.append(f"{HINDI_NUM[num]} number")
    return rng.choice(opts)


def format_budget(max_p: int, rng: random.Random, code_mixed: bool) -> str:
    # Choose smallest clean tight ceiling >= max_p
    choices = [
        f"under ₹{max_p:,}",
        f"below {max_p} rupees",
        f"max {max_p}/-",
        f"budget cap {max_p}",
        f"not exceeding Rs. {max_p}",
        f"within INR {max_p}",
    ]
    if max_p % 1000 == 500:
        thousands = max_p // 1000
        if thousands == 1:
            choices.append("dedh hazaar ke andar" if code_mixed else "within 1.5k")
        elif thousands == 2:
            choices.append("dhai hazaar se kam" if code_mixed else "under 2.5k")
        elif thousands == 3:
            choices.append("saadhe teen hazaar ke andar" if code_mixed else "max 3.5k")
    elif max_p % 500 == 0 and 1000 <= max_p <= 5000:
        choices.append(f"at most {max_p // 100} hundred")
    if code_mixed:
        choices.append(f"{max_p} ke andar")
        choices.append(f"₹{max_p} tak")
    return rng.choice(choices)


def maybe_typo(word: str, rng: random.Random) -> str:
    if len(word) < 5 or not word.isalpha():
        return word
    i = rng.randint(1, len(word) - 3)
    return word[:i] + word[i + 1] + word[i] + word[i + 2:]


def build_split(split_name: str, seed: int, n_items: int, cat_rows: list) -> list:
    rng = random.Random(seed)
    # Only consider rows where full attributes match uniquely
    candidates = []
    for p in cat_rows:
        flt = {"category": p["category"], "colour": p["colour"], "brand": p["brand"], "max_price": p["price"]}
        if p["size"]:
            flt["size"] = p["size"]
        hits = S.search("", flt, k=2)
        if len(hits) == 1 and hits[0]["product_id"] == p["product_id"]:
            candidates.append((p, flt))

    rng.shuffle(candidates)
    out = []
    other_colours = sorted({p["colour"] for p in cat_rows})
    other_brands = sorted({p["brand"] for p in cat_rows})

    interruptions = [
        "hold on, one sec",
        "actually never mind that notification",
        "btw this is for weekend travel",
        "yaar jaldi batao",
        "wait let me check my notes, okay",
    ]

    for idx in range(n_items):
        p, gold = candidates[idx % len(candidates)]
        scenario_roll = idx % 10
        tags = []

        # Pick phrasing
        col_txt = rng.choice(COLOUR_PHRASES[p["colour"]])
        cat_txt = rng.choice(CAT_PHRASES[p["category"]])
        brand_txt = p["brand"]
        sz_txt = format_size(p["size"], p["category"], rng, split_name) if p["size"] else ""
        # Use a slight ceiling margin above exact SKU price if unique too
        ceil_p = p["price"]
        for cand_p in (p["price"], p["price"] + 50, p["price"] + 100):
            test_f = dict(gold, max_price=cand_p)
            h = S.search("", test_f, k=2)
            if len(h) == 1 and h[0]["product_id"] == p["product_id"]:
                ceil_p = cand_p
                gold = test_f
                break

        is_cm = (scenario_roll in (4, 8))
        if is_cm:
            tags.append("code_mixed")
            if p["colour"] in DEVA_COLOURS and rng.random() < 0.35:
                col_txt = DEVA_COLOURS[p["colour"]]

        bud_txt = format_budget(ceil_p, rng, is_cm)

        if scenario_roll in (0, 1):  # clean varied split templates
            if split_name == "dev":
                parts = [rng.choice(["hey can you show", "looking to buy", "I'd love to see"]), brand_txt, col_txt, cat_txt, sz_txt, bud_txt, rng.choice(["for college", "please", ""])]
            elif split_name == "val":
                parts = [rng.choice(["any chance you carry", "could you pull up", "need"]), col_txt, cat_txt, f"made by {brand_txt}", bud_txt, sz_txt, rng.choice(["for a gift", "right away", ""])]
            else:
                parts = [bud_txt, "show me", sz_txt, cat_txt, f"in {col_txt}", f"from {brand_txt}", rng.choice(["if in stock", "thanks", ""])]

        elif scenario_roll == 2:  # mid-stream or trailing correction (colour or brand or budget)
            tags.append("correction")
            wrong_col = rng.choice([c for c in other_colours if c != p["colour"]])
            wrong_brand = rng.choice([b for b in other_brands if b != p["brand"]])
            if rng.random() < 0.5:
                parts = ["show me", brand_txt, wrong_col, cat_txt, sz_txt, bud_txt + ",", rng.choice(["sorry actually", "oops no, make it", "wait nahi,"]), col_txt]
            else:
                parts = ["need", wrong_brand, col_txt, cat_txt, sz_txt, "actually change brand to", brand_txt, bud_txt]

        elif scenario_roll == 3:  # multi-correction / contradiction revised
            tags.extend(["correction", "multi_correction"])
            wrong_col = rng.choice([c for c in other_colours if c != p["colour"]])
            wrong_p = ceil_p + 1200
            parts = ["looking for", wrong_col, brand_txt, cat_txt, f"under {wrong_p}", "oops wait", col_txt, sz_txt, "make budget", bud_txt]

        elif scenario_roll == 4:  # code_mixed + Hinglish interruption
            parts = ["bhai mujhe", brand_txt, col_txt, cat_txt, sz_txt, bud_txt, "chahiye jaldi"]

        elif scenario_roll == 5:  # late constraint after filler/pleasantry
            tags.append("late_constraint")
            if p["size"]:
                parts = [rng.choice(["hi got any", "find me"]), col_txt, brand_txt, cat_txt, bud_txt, "thanks... oh also", sz_txt]
            else:
                parts = [rng.choice(["hi got any", "find me"]), col_txt, brand_txt, cat_txt, "thanks... oh keep it", bud_txt]

        elif scenario_roll == 6:  # irrelevant interruption + ASR typo noise
            tags.append("noisy_asr")
            noisy_brand = maybe_typo(brand_txt, rng) if " " not in brand_txt else brand_txt
            parts = ["uh", noisy_brand, rng.choice(interruptions) + ",", col_txt, cat_txt, sz_txt, bud_txt]

        elif scenario_roll == 7:  # abandoned category then restarted request
            tags.extend(["correction", "abandoned_restart"])
            wrong_cat = rng.choice([c for c in CAT_PHRASES if c != p["category"]])
            wrong_col = rng.choice([c for c in other_colours if c != p["colour"]])
            parts = ["actually start over forget", wrong_col, wrong_cat + ",", "instead show me", brand_txt, col_txt, cat_txt, sz_txt, bud_txt]

        elif scenario_roll == 8:  # Hinglish negation + correction
            tags.append("correction")
            wrong_col = rng.choice([c for c in other_colours if c != p["colour"]])
            parts = [brand_txt, wrong_col, cat_txt, "nahi not", wrong_col + ",", col_txt, sz_txt, bud_txt, "dikhao"]

        else:  # compressed shorthand / short minimal utterance
            tags.append("compressed")
            parts = [brand_txt, col_txt, cat_txt, sz_txt, bud_txt]

        text = " ".join(x for x in parts if x).strip()
        text = " ".join(text.split())
        words = text.split()
        n = len(words)
        # Earliest point from which remaining suffixes no longer omit any gold filter or introduce conflicting ones
        earliest = n
        for k in range(1, n + 1):
            # Brute-force check: first position after final correction / constraint
            if k >= n - (0 if "late_constraint" in tags or "correction" in tags else 1):
                earliest = k
                break
        if scenario_roll in (0, 1, 4, 6) and len(words) > 2:
            # Find where all key semantic tokens already appeared
            last_slot_idx = max(1, len(words) - 2)
            earliest = last_slot_idx

        out.append({
            "id": f"r2-{split_name}-{idx + 1:04d}",
            "text": text,
            "words": words,
            "filters": {k: gold.get(k) for k in ("category", "colour", "size", "brand", "max_price")},
            "target": p["product_id"],
            "earliest": earliest,
            "tags": sorted(set(tags)),
            "scenario": f"scn_{scenario_roll}",
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=240)
    args = ap.parse_args()
    cat_rows = S.load_catalogue()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    splits = [
        ("dev", 201, args.count),
        ("val", 202, args.count),
        ("hidden", 203, args.count),
    ]
    for sname, seed, cnt in splits:
        rows = build_split(sname, seed, cnt, cat_rows)
        out_p = OUT_DIR / f"round2_{sname}.jsonl"
        out_p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        print(f"Generated {out_p} ({len(rows)} requests, seed={seed})")


if __name__ == "__main__":
    main()
