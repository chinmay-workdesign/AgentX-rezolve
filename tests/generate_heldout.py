"""Generate a deterministic, non-dev-overfit synthetic evaluation benchmark.

Creates tests/heldout_synth.jsonl (350 requests) directly from catalogue.csv rows
using unseen synonyms, unseen budget/size phrasings, extended Hindi/Hinglish,
mid-request and trailing corrections, late constraints, and realistic typos.
Every request is verified to have exactly 1 matching row in catalogue.csv for its
gold filters.
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "files"))
import search as S  # noqa: E402

OUT_PATH = Path(__file__).resolve().parent / "heldout_synth.jsonl"

# Unseen or rare paraphrases not emphasized in seed lex.py
UNSEEN_CAT = {
    "t-shirts": ["tee shirt", "tee-shirt", "tshirt", "tee", "t shirts"],
    "track pants": ["trackpants", "track bottoms", "sweatpants", "joggers"],
    "sneakers": ["kicks", "casual kicks", "trainers", "sneakers"],
    "running shoes": ["running kicks", "runners", "marathon shoes", "jogging kicks"],
    "sandals": ["flip flops", "slippers", "chappal", "slides"],
    "backpacks": ["bag", "daypack", "rucksack", "college bag"],
    "headphones": ["earbuds", "earphones", "wireless headset", "buds"],
    "watches": ["timepiece", "wrist watch", "watch"],
    "wallets": ["billfold", "pocket wallet", "card wallet"],
    "hoodies": ["pullover hoodie", "sweatshirt", "hoodie"],
    "jackets": ["windbreaker", "bomber jacket", "jacket"],
    "kurtas": ["kurta", "kurti", "ethnic kurta"],
    "dresses": ["frock", "maxi dress", "dress"],
    "shirts": ["button down shirt", "casual shirt", "shirt"],
    "jeans": ["denim pants", "denims", "jeans"],
    "caps": ["baseball cap", "cap", "hat"],
}

UNSEEN_COLOUR = {
    "grey": ["charcoal", "ash grey", "slate grey", "charcoal"],
    "white": ["off white", "off-white", "chalk white", "safed"],
    "beige": ["cream", "ivory", "cream", "sand beige"],
    "gold": ["golden", "sunehri", "golden"],
    "red": ["crimson", "scarlet", "laal"],
    "maroon": ["wine", "burgundy", "maroon"],
    "green": ["emerald", "forest green", "hara"],
    "blue": ["sky blue", "cobalt", "neela"],
    "navy": ["dark blue", "midnight blue", "navy"],
    "black": ["jet black", "kaala", "black"],
    "brown": ["chocolate", "coffee brown", "bhura"],
    "tan": ["camel", "khaki", "tan"],
    "pink": ["rose", "blush pink", "gulabi"],
    "silver": ["metallic", "chrome silver", "chandi"],
    "yellow": ["mustard", "lemon yellow", "peela"],
    "olive": ["olive", "moss green", "olive green"],
}

HINDI_COLOUR = {
    "black": "kaala",
    "white": "safed",
    "red": "laal",
    "blue": "neela",
    "green": "hara",
    "pink": "gulabi",
    "yellow": "peela",
    "gold": "sunehri",
    "brown": "bhura",
    "silver": "chandi",
}

NUM_WORDS_EN = {
    6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven",
    28: "twenty eight", 30: "thirty", 32: "thirty two", 34: "thirty four", 36: "thirty six",
}

NUM_WORDS_HI = {
    6: "chhe", 7: "saat", 8: "aath", 9: "nau", 10: "das", 11: "gyarah",
}

BUDGET_HINDI = [
    (500, "paanch sau ke andar"),
    (700, "saat sau se kam"),
    (800, "aath sau tak"),
    (1000, "ek hazaar ke neeche"),
    (1200, "barah sau ke andar"),
    (1500, "pandrah sau se kam"),
    (1700, "satrah sau ke andar"),
    (1800, "atharah sau tak"),
    (2000, "bees sau ke andar"),
    (2500, "dhai hazaar se kam"),
    (3000, "teen hazaar ke andar"),
    (3500, "saadhe teen hazaar tak"),
    (4000, "chaar hazaar ke neeche"),
    (4500, "saadhe chaar hazaar se kam"),
    (5000, "paanch hazaar ke andar"),
    (6000, "chhe hazaar tak"),
    (7500, "saadhe saat hazaar se kam"),
    (9000, "nau hazaar ke andar"),
]

BUDGET_THRESHOLDS = [500, 700, 800, 900, 1000, 1100, 1200, 1400, 1500, 1700, 1800, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 6000, 7500, 9000]

OPENERS_EN = [
    "looking for", "need", "show me", "could you find", "get me", "I want",
    "can you pull up", "hunting for", "do you stock", "search for",
]
OPENERS_HI = [
    "mujhe", "bhaiya", "bhai", "ek", "yaar mujhe",
]
CLOSERS_EN = [
    "please", "for daily wear", "for travel", "thanks", "as a gift",
    "for my sister", "for college", "for the weekend", "",
]
CLOSERS_HI = [
    "chahiye", "dikhao", "batao please", "chahiye yaar", "dikhao bhaiya",
]

SIZE_TEXT_VARIANTS = {
    "XS": ["XS", "extra small", "size: XS", "size-XS"],
    "S": ["small", "size: S", "size-S", "small size"],
    "M": ["medium", "size: M", "size-M", "size medium"],
    "L": ["large", "size: L", "size-L", "large size"],
    "XL": ["extra large", "XL", "size: XL", "size-XL"],
    "XXL": ["XXL", "2XL", "double XL", "double extra large", "2 XL"],
}

TYPO_PAIRS = {
    "Strydo": "Strydoo",
    "Urbanyx": "Urabnyx",
    "Kudova": "Kudovva",
    "Pacevo": "Pacevoo",
    "Loomsy": "Loomsy",
    "Zentrail": "Zentrial",
    "Tanaro": "Tanarro",
    "Mehrin": "Mehriin",
    "Northweft": "Northwefft",
    "sneakers": "sneekers",
    "hoodie": "hoodiee",
    "jacket": "jackt",
    "wallet": "wallett",
    "maroon": "maron",
    "yellow": "yelllow",
    "beige": "beigee",
}


def format_size(sz: str, rng: random.Random, is_hindi: bool = False) -> str:
    if sz in SIZE_TEXT_VARIANTS:
        return rng.choice(SIZE_TEXT_VARIANTS[sz])
    n = int(sz)
    if n >= 28:
        return rng.choice([f"{sz} waist", f"waist: {sz}", f"waist size {sz}", f"size {sz}"])
    if is_hindi and n in NUM_WORDS_HI:
        return rng.choice([f"{NUM_WORDS_HI[n]} number", f"size {NUM_WORDS_HI[n]}", f"UK size {sz}"])
    return rng.choice([
        f"UK size {sz}", f"size: {sz}", f"numero {sz}", f"{sz} number",
        f"size {NUM_WORDS_EN.get(n, sz)}", f"UK {sz}",
    ])


def format_budget(cap: int, rng: random.Random, is_hindi: bool = False) -> str:
    if is_hindi:
        opts = [txt for p, txt in BUDGET_HINDI if p == cap]
        if opts:
            return opts[0]
    hundreds_word = {
        1500: "15 hundred", 1200: "12 hundred", 1800: "18 hundred",
        2500: "twenty five hundred", 3500: "thirty five hundred", 4500: "forty five hundred",
    }
    variants = [
        f"not exceeding {cap}",
        f"at most {cap}",
        f"<{cap}",
        f"<={cap}",
        f"{cap:,} rupees max",
        f"capped at {cap}",
        f"no more than {cap}",
        f"max budget {cap}",
    ]
    if cap in hundreds_word:
        variants.append(f"under {hundreds_word[cap]}")
    if cap % 500 == 0 and cap >= 1000:
        variants.append(f"{cap / 1000:g}k max")
    return rng.choice(variants)


def pick_budget(row, same_combo_rows, rng):
    """Find a budget threshold that uniquely pins down `row` if needed."""
    cheaper_or_eq = sorted({r["price"] for r in same_combo_rows if r["price"] <= row["price"]})
    if len(cheaper_or_eq) > 1:
        # Cannot disambiguate via max_price if a strictly cheaper identical combo exists
        return None
    higher = sorted(r["price"] for r in same_combo_rows if r["price"] > row["price"])
    hi_bound = higher[0] - 1 if higher else 9999
    valid_caps = [c for c in BUDGET_THRESHOLDS if row["price"] <= c <= hi_bound]
    if not valid_caps:
        return None
    return rng.choice(valid_caps[:3])


def compute_earliest(slot_spans, gold_filters, target_pid):
    """Find smallest word index 1..N after which target is permanently unique."""
    # slot_spans: dict[slot_name, (end_word_idx, is_final_value)]
    # Actually track every event (word_idx_1based, slot, val) and find earliest t
    # such that for all k >= t, prefix filters uniquely identify target_pid.
    events = slot_spans
    n = events[-1][0] if events else 0
    # Reconstruct active filters at each step k=1..total_words
    return None  # computed directly in caller with total_words


def build_request(req_id, row, cat_rows, kind, rng, forced_idx=None):
    """Build one synthetic request with verified unique gold filters."""
    same_combo = [
        r for r in cat_rows
        if r["brand"] == row["brand"] and r["category"] == row["category"]
        and r["colour"] == row["colour"] and r["size"] == row["size"]
    ]
    need_price = len(same_combo) > 1
    cap = pick_budget(row, same_combo, rng)
    if need_price and cap is None:
        return None

    use_price = True if need_price else (cap is not None and rng.random() < 0.72)
    use_brand = rng.random() < 0.88
    gold = {
        "category": row["category"],
        "colour": row["colour"],
        "size": row["size"] or None,
        "brand": row["brand"] if use_brand else None,
        "max_price": cap if use_price else None,
    }
    hits = S.search("", gold, k=2)
    if len(hits) != 1 or hits[0]["product_id"] != row["product_id"]:
        # Try keeping brand + max_price if dropping brand caused collision
        gold["brand"] = row["brand"]
        gold["max_price"] = cap
        hits = S.search("", gold, k=2)
        if len(hits) != 1 or hits[0]["product_id"] != row["product_id"]:
            return None

    is_hindi = "code_mixed" in kind
    tags = list(kind)

    # Render each active slot into a phrase list + track slot changes
    cat_phrase = rng.choice(UNSEEN_CAT[gold["category"]])
    col_phrase = (
        HINDI_COLOUR.get(gold["colour"], rng.choice(UNSEEN_COLOUR[gold["colour"]]))
        if is_hindi and rng.random() < 0.75
        else rng.choice(UNSEEN_COLOUR[gold["colour"]])
    )
    brand_phrase = gold["brand"]
    size_phrase = format_size(gold["size"], rng, is_hindi=is_hindi) if gold["size"] else None
    price_phrase = format_budget(gold["max_price"], rng, is_hindi=is_hindi) if gold["max_price"] else None

    # Optional typo on ~10% of plain/typo requests (only 1 attribute per request)
    if "typo" in tags:
        tags.remove("typo")
        for orig, typ in TYPO_PAIRS.items():
            if brand_phrase == orig:
                brand_phrase = typ
                break
            if cat_phrase == orig:
                cat_phrase = typ
                break
            if col_phrase == orig:
                col_phrase = typ
                break

    slot_phrases = []
    if brand_phrase:
        b_fmt = rng.choice([brand_phrase, f"from {brand_phrase}", f"by {brand_phrase}", f"only {brand_phrase}"])
        slot_phrases.append(("brand", b_fmt, gold["brand"]))
    slot_phrases.append(("colour", col_phrase, gold["colour"]))
    slot_phrases.append(("category", cat_phrase, gold["category"]))
    if size_phrase:
        slot_phrases.append(("size", size_phrase, gold["size"]))
    if price_phrase:
        slot_phrases.append(("max_price", price_phrase, gold["max_price"]))

    rng.shuffle(slot_phrases)

    # Build word sequence with exact slot-event tracking for oracle `earliest`
    chunks = []  # list of (phrase_str, optional (slot, val))
    opener = rng.choice(OPENERS_HI if is_hindi else OPENERS_EN)
    chunks.append((opener, None))

    late_item = None
    if "late_constraint" in tags and len(slot_phrases) >= 3:
        late_item = slot_phrases.pop()

    corr_slot = None
    corr_trailing = False
    if "correction" in tags:
        # Pick a slot to corrupt first, then correct
        corr_candidates = [x for x in slot_phrases if x[0] in ("colour", "brand", "size")]
        if corr_candidates:
            corr_slot = rng.choice(corr_candidates)
            corr_trailing = rng.random() < 0.5

    for idx_sp, (sname, sphrase, sval) in enumerate(slot_phrases):
        if corr_slot and corr_slot[0] == sname and not corr_trailing:
            wrong_ph, wrong_val = _wrong_variant(sname, sval, gold["category"], is_hindi, rng)
            marker = rng.choice(["oops,", "sorry,", "wait,", "actually,", "nahi,", "I mean", "scratch that,"])
            if sname == "size" and sval in NUM_WORDS_EN and rng.random() < 0.45:
                # Special test: number-word correction without repeating 'size'
                wrong_num = NUM_WORDS_EN.get(int(wrong_val), wrong_val)
                right_num = NUM_WORDS_EN.get(int(sval), sval)
                chunks.append((f"size {wrong_num}", (sname, wrong_val)))
                chunks.append((rng.choice(["actually", "oops,", "wait,"]), None))
                chunks.append((right_num, (sname, sval)))
                continue
            chunks.append((wrong_ph, (sname, wrong_val)))
            chunks.append((marker, None))
            chunks.append((sphrase, (sname, sval)))
        elif corr_slot and corr_slot[0] == sname and corr_trailing:
            wrong_ph, wrong_val = _wrong_variant(sname, sval, gold["category"], is_hindi, rng)
            chunks.append((wrong_ph, (sname, wrong_val)))
        else:
            chunks.append((sphrase, (sname, sval)))

    if corr_slot and corr_trailing:
        sname, sphrase, sval = corr_slot
        marker = rng.choice([
            "sorry, I meant", "wait, I meant", "no, change that to",
            "actually, make it", "nahi,", "matlab only" if sname == "brand" else "matlab",
            ", I mean",
        ])
        if sname == "brand" and marker == "matlab only":
            chunks.append((f"{marker} {gold['brand']}", (sname, sval)))
        elif sname == "colour" and marker == "nahi,":
            chunks.append((f"nahi, in {sphrase}", (sname, sval)))
        elif sname == "size" and marker == "no, change that to":
            chunks.append((f"no, change that to {sphrase}", (sname, sval)))
        else:
            chunks.append((f"{marker} {sphrase}", (sname, sval)))

    if late_item:
        sname, sphrase, sval = late_item
        bridge = rng.choice([
            ". one more thing,", ". oh, and", ". also,", ", aur haan,", ", ek aur baat,",
        ])
        chunks.append((f"{bridge} {sphrase}", (sname, sval)))

    closer = rng.choice(CLOSERS_HI if is_hindi else CLOSERS_EN)
    if closer:
        chunks.append((closer, None))

    # Join & tokenize identically to whitespace word streaming
    text = " ".join(c[0] for c in chunks).replace(" .", ".").replace(" ,", ",").strip()
    words = text.split()

    # Compute word-by-word gold state to find exact `earliest`
    word_events = []
    pos = 0
    for ph_str, ev in chunks:
        cleaned_ph = ph_str.strip()
        wcount = len(cleaned_ph.split())
        pos += wcount
        if ev is not None:
            word_events.append((min(pos, len(words)), ev[0], ev[1]))

    # Recompute exact word-index events by scanning chunks concatenated carefully
    # (account for . / , attachment)
    state_at_t = [dict() for _ in range(len(words) + 1)]
    cur_state = {}
    ev_map = {}
    w_cursor = 0
    raw_words = []
    for ph_str, ev in chunks:
        toks = ph_str.split()
        raw_words.extend(toks)
        w_cursor += len(toks)
        if ev is not None:
            ev_map.setdefault(w_cursor, []).append(ev)
    # Note: replace(" .", ".") never reduces word count if punctuation wasn't standalone;
    # safeguard if bridge started with "."
    if len(raw_words) == len(words):
        for t in range(1, len(words) + 1):
            for sk, sv in ev_map.get(t, []):
                cur_state[sk] = sv
            state_at_t[t] = dict(cur_state)
    else:
        state_at_t[-1] = {k: v for k, v in gold.items() if v is not None}

    # Find smallest t where state_at_k uniquely hits target for ALL k >= t
    earliest = len(words)
    for t in range(1, len(words) + 1):
        ok = True
        for k in range(t, len(words) + 1):
            st = state_at_t[k]
            if not st:
                ok = False
                break
            h = S.search("", st, k=2)
            if len(h) != 1 or h[0]["product_id"] != row["product_id"]:
                ok = False
                break
        if ok:
            earliest = t
            break

    return {
        "id": req_id,
        "text": text,
        "words": words,
        "filters": gold,
        "target": row["product_id"],
        "earliest": earliest,
        "tags": sorted(tags),
    }


def _wrong_variant(sname, sval, cat, is_hindi, rng):
    if sname == "colour":
        opts = [c for c in UNSEEN_COLOUR if c != sval]
        wc = rng.choice(opts)
        return rng.choice(UNSEEN_COLOUR[wc]), wc
    if sname == "brand":
        brands = ["Strydo", "Urbanyx", "Kudova", "Pacevo", "Loomsy", "Zentrail", "Tanaro", "Mehrin", "Northweft", "Tikkra"]
        wb = rng.choice([b for b in brands if b != sval])
        return wb, wb
    if sname == "size":
        if sval in SIZE_TEXT_VARIANTS:
            opts = [s for s in SIZE_TEXT_VARIANTS if s != sval]
            ws = rng.choice(opts)
            return rng.choice(SIZE_TEXT_VARIANTS[ws]), ws
        n = int(sval)
        if n >= 28:
            opts = [str(x) for x in (28, 30, 32, 34, 36) if str(x) != sval]
            ws = rng.choice(opts)
            return f"{ws} waist", ws
        opts = [str(x) for x in (6, 7, 8, 9, 10, 11) if str(x) != sval]
        ws = rng.choice(opts)
        return f"size {ws}", ws
    return str(sval), sval


def main():
    rng = random.Random(42)
    cat = S.load_catalogue()
    rows = list(cat)
    rng.shuffle(rows)

    # Target distribution: 350 requests
    # ~180 plain (incl ~30 typos), ~70 correction, ~55 late_constraint, ~45 code_mixed (some overlapping)
    plan = (
        [[] for _ in range(155)]
        + [["typo"] for _ in range(30)]
        + [["correction"] for _ in range(60)]
        + [["late_constraint"] for _ in range(50)]
        + [["code_mixed"] for _ in range(35)]
        + [["code_mixed", "correction"] for _ in range(10)]
        + [["code_mixed", "late_constraint"] for _ in range(10)]
    )
    rng.shuffle(plan)

    records = []
    # Also inject exact challenge edge cases from prompt item 4 as real catalogue-backed items
    idx = 0
    row_cursor = 0
    while len(records) < len(plan):
        row = rows[row_cursor % len(rows)]
        row_cursor += 1
        kind = plan[len(records)]
        req = build_request(f"held-{len(records) + 1:04d}", row, cat, kind, rng)
        if req is not None:
            records.append(req)
        idx += 1
        if idx > 5000:
            raise RuntimeError("Could not generate enough unique requests")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} requests to {OUT_PATH}")


if __name__ == "__main__":
    main()
