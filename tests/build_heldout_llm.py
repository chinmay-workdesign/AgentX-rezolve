"""Generate an independent 400-request evaluation dataset at tests/heldout_llm.jsonl.

Uses ONLY files/catalogue.csv and files/search.py (plus Python stdlib).
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "files"))
import search  # noqa: E402

OUT_PATH = ROOT / "tests" / "heldout_llm.jsonl"
SEED = 20261130

# ---------------------------------------------------------------------------
# Lexical variations (intentionally independent of dev.jsonl lines 1-10)
# ---------------------------------------------------------------------------

CATEGORY_SYNS = {
    "running shoes": [
        "running shoes",
        "runners",
        "jogging shoes",
        "sports shoes",
        "trainers",
        "marathon shoes",
        "athletic shoes",
    ],
    "sneakers": [
        "sneakers",
        "kicks",
        "casual shoes",
        "street shoes",
        "low-tops",
        "everyday shoes",
    ],
    "sandals": [
        "sandals",
        "chappals",
        "open-toe footwear",
        "slip-on sandals",
        "monsoon sandals",
        "strap sandals",
    ],
    "backpacks": [
        "backpack",
        "rucksack",
        "daypack",
        "bagpack",
        "college bag",
    ],
    "caps": [
        "cap",
        "sun cap",
        "sports cap",
        "hat",
        "dad cap",
    ],
    "headphones": [
        "headphones",
        "headset",
        "audio headset",
        "earphones",
        "music headphones",
    ],
    "wallets": [
        "wallet",
        "pocket wallet",
        "leather wallet",
        "money purse",
        "mens purse",
    ],
    "watches": [
        "watch",
        "wristwatch",
        "wrist watch",
        "timepiece",
    ],
    "dresses": [
        "dress",
        "one-piece",
        "party dress",
        "summer dress",
        "frock",
    ],
    "hoodies": [
        "hoodie",
        "hooded pullover",
        "winter hoodie",
        "sweatshirt with hood",
    ],
    "jackets": [
        "jacket",
        "winter jacket",
        "outerwear",
        "coat",
    ],
    "jeans": [
        "jeans",
        "denim",
        "denims",
        "denim pants",
    ],
    "kurtas": [
        "kurta",
        "kurti",
        "ethnic kurta",
        "festive kurta",
    ],
    "shirts": [
        "shirt",
        "button-down",
        "collared shirt",
        "casual shirt",
    ],
    "t-shirts": [
        "t-shirt",
        "tee",
        "tshirt",
        "round-neck tee",
        "casual tee",
    ],
    "track pants": [
        "track pants",
        "joggers",
        "sweatpants",
        "trackpants",
        "gym pants",
        "lower",
    ],
}

TITLE_SUBTYPE_SYNS = {
    "running shoes": [("Drift", "tempo trainers"), ("Surge", "trail runners")],
    "sneakers": [("Canvas", "canvas shoes"), ("Retro Low", "retro low-tops"), ("Suede", "suede kicks")],
    "sandals": [("Slide", "pool slides"), ("Flip", "flip-flops"), ("Trek", "trekking sandals")],
    "backpacks": [("Laptop", "laptop bag"), ("Travel", "travel bag"), ("School", "school bag"), ("Anti-Theft", "anti-theft bag")],
    "caps": [("Baseball", "baseball cap"), ("Trucker", "trucker hat"), ("Running", "running cap")],
    "headphones": [("Over-Ear", "over-ear headphones"), ("Gaming", "gaming headset"), ("Wireless", "wireless headphones")],
    "wallets": [("Bifold", "bifold wallet"), ("Trifold", "trifold wallet"), ("Card Holder", "cardholder"), ("Zip", "zip wallet")],
    "watches": [("Analog", "analog watch"), ("Digital", "digital watch"), ("Chronograph", "chronograph watch"), ("Dress", "dress watch")],
    "dresses": [("Midi", "midi dress"), ("Wrap", "wrap dress"), ("Shirt Dress", "shirt dress")],
    "hoodies": [("Fleece", "fleece hoodie"), ("Oversized", "oversized hoodie"), ("Pullover", "pullover hoodie"), ("Zip-Through", "zip hoodie")],
    "jackets": [("Bomber", "bomber jacket"), ("Rain", "rain jacket"), ("Windcheater", "windcheater"), ("Puffer", "puffer jacket")],
    "jeans": [("Relaxed", "relaxed jeans"), ("Straight", "straight-fit denim"), ("Skinny", "skinny jeans"), ("Slim", "slim-fit jeans")],
    "kurtas": [("Cotton", "cotton kurta"), ("Printed", "printed kurta"), ("Chikankari", "chikankari kurta"), ("Pathani", "pathani kurta")],
    "shirts": [("Linen", "linen shirt"), ("Oxford", "oxford shirt"), ("Denim Shirt", "denim shirt")],
    "t-shirts": [("V-Neck", "v-neck tee"), ("Pocket", "pocket tee"), ("Graphic", "graphic tee")],
    "track pants": [("Tapered", "tapered joggers"), ("Training", "training pants"), ("Cuffed", "cuffed joggers")],
}

COLOUR_SYNS = {
    "black": ["black", "jet black", "pitch black", "charcoal black", "blk"],
    "navy": ["navy", "dark blue", "midnight blue", "navy-blue", "deep blue"],
    "grey": ["grey", "gray", "ash grey", "slate grey", "charcoal"],
    "blue": ["blue", "sky blue", "cobalt blue", "royal blue", "bright blue"],
    "white": ["white", "snow white", "crisp white", "pure white"],
    "olive": ["olive", "army green", "khaki green", "moss green", "olive-green"],
    "red": ["red", "crimson", "bright red", "cherry red", "scarlet"],
    "maroon": ["maroon", "burgundy", "wine", "wine red", "dark red"],
    "green": ["green", "emerald green", "forest green", "leaf green"],
    "beige": ["beige", "cream", "sand", "oatmeal", "ivory"],
    "brown": ["brown", "chocolate brown", "espresso", "coffee brown", "chestnut"],
    "yellow": ["yellow", "mustard", "mustard yellow", "lemon yellow"],
    "pink": ["pink", "blush pink", "rose pink", "pastel pink"],
    "tan": ["tan", "camel", "caramel", "cognac"],
    "gold": ["gold", "golden", "champagne gold", "metallic gold"],
    "silver": ["silver", "metallic silver", "chrome", "steel"],
}

NUM_WORDS = {
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
    "10": "ten",
    "11": "eleven",
}

PRICE_WORDS = {
    700: "seven hundred",
    800: "eight hundred",
    900: "nine hundred",
    1000: "one thousand",
    1200: "twelve hundred",
    1500: "fifteen hundred",
    1800: "eighteen hundred",
    2000: "two thousand",
    2200: "twenty two hundred",
    2500: "twenty five hundred",
    3000: "three thousand",
    3500: "thirty five hundred",
    4000: "four thousand",
    4500: "forty five hundred",
    5000: "five thousand",
    6000: "six thousand",
    7000: "seven thousand",
    8000: "eight thousand",
    9000: "nine thousand",
}

SINGLE_TYPOS = {
    "running": "runing",
    "sneakers": "sneekers",
    "sandals": "sandls",
    "hoodie": "hoodei",
    "jacket": "jackt",
    "kurta": "kurtha",
    "jeans": "jeens",
    "wallet": "walet",
    "headphones": "hedphones",
    "backpack": "backpck",
    "watch": "watche",
    "shirt": "shrt",
    "dress": "dres",
    "joggers": "jogers",
    "black": "blck",
    "white": "whte",
    "maroon": "maron",
    "olive": "oliv",
    "yellow": "yellw",
    "silver": "slver",
    "beige": "bege",
    "brown": "brwn",
    "Loomsy": "Lomsy",
    "Strydo": "Strdo",
    "Pacevo": "Pacvo",
    "Kudova": "Kudva",
    "Tanaro": "Tanro",
    "Zentrail": "Zentral",
    "Northweft": "Northwet",
    "Mehrin": "Mehin",
    "Sonquil": "Sonqul",
    "Audora": "Audra",
    "Horavo": "Horvo",
    "Tikkra": "Tikra",
    "Carrafel": "Carafel",
    "Packwise": "Packwse",
    "Ledgerly": "Ledgrly",
    "Wavlo": "Wvalo",
    "Urbanyx": "Urbnyx",
}

HINDI_OPENERS = [
    "mujhe",
    "bhai ek",
    "yaar",
    "dost ek",
    "pls",
    "arre ek",
    "sunno, ek",
    "bro",
    "office ke liye",
    "college ke liye",
    "gifting ke liye ek",
    "gym ke liye",
    "wedding ke liye ek",
    "daily wear ke liye",
]

HINDI_CLOSERS = [
    "chahiye",
    "dikhao",
    "mil jayega kya",
    "dekhna tha",
    "hai kya",
    "lena hai",
    "suggest karo",
    "bhejo pls",
    "chahiye jaldi",
    "hai toh dikhao",
]

# Openers paired with whether an indefinite article ("a"/"an") is grammatical right after them
ENG_OPENERS = [
    ("Need", True),
    ("Looking for", True),
    ("Grab me", True),
    ("Can you pull up", True),
    ("Hunt down", True),
    ("Could you check for", True),
    ("Trying to find", True),
    ("Hey, got any", False),
    ("Searching for", True),
    ("I'd like", True),
    ("Want to buy", True),
    ("Please locate", True),
    ("Any chance you carry", False),
    ("Recommend me", True),
    ("", False),
]

ENG_CLOSERS = [
    "for daily use",
    "for office wear",
    "for a weekend trip",
    "for college",
    "for morning workouts",
    "as a gift",
    "for monsoon weather",
    "thanks",
    "pls",
    "right away",
    "for a party",
    "if available",
]


def round_price_choices(min_p: int, upper_limit: int | None) -> list[int]:
    """Return human-friendly integer price caps p such that min_p <= p < upper_limit."""
    candidates = [
        400, 500, 600, 700, 750, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500,
        1600, 1700, 1800, 2000, 2200, 2400, 2500, 2800, 3000, 3200, 3500, 3800,
        4000, 4200, 4500, 5000, 5500, 6000, 6500, 7000, 7500, 8000, 8500, 9000,
    ]
    out = [
        c for c in candidates
        if c >= min_p and (upper_limit is None or c < upper_limit)
    ]
    if not out:
        c = ((min_p + 49) // 50) * 50
        if upper_limit is None or c < upper_limit:
            out.append(c)
        elif min_p < upper_limit:
            out.append(min_p)
    return out


def cat_phrase(row: dict, rng: random.Random) -> str:
    cat = row["category"]
    options = list(CATEGORY_SYNS[cat])
    title = row["title"]
    for key, syn in TITLE_SUBTYPE_SYNS.get(cat, []):
        if key.lower() in title.lower():
            options.append(syn)
    return rng.choice(options)


def col_phrase(colour: str, rng: random.Random, prep: bool = False) -> str:
    c = rng.choice(COLOUR_SYNS[colour])
    if prep:
        return rng.choice([f"in {c}", f"in {c} shade", f"{c} colour"])
    return c


def brand_phrase(brand: str, rng: random.Random, prep: bool = False, hindi: bool = False, allow_poss: bool = True) -> str:
    b = brand.lower() if rng.random() < 0.15 else brand
    if hindi:
        if prep:
            return rng.choice([f"{b} ka", f"{b} wali", f"{b} brand mein", f"from {b}"])
        return rng.choice([b, f"{b} ka", f"{b} brand"])
    if prep:
        return rng.choice([f"by {b}", f"from {b}", f"brand: {b}", f"made by {b}"])
    if allow_poss and rng.random() < 0.25:
        return f"{b}'s"
    return b


def size_phrase(size: str, category: str, rng: random.Random, prep: bool = False, hindi: bool = False) -> str:
    if category in ("running shoes", "sneakers", "sandals"):
        forms = [
            f"UK{size}",
            f"UK-{size}",
            f"UK {size}",
            f"size-{size}",
            f"{size}UK",
            f"{size}-UK",
            f"no. {size}",
            f"number {size}",
            f"shoe size {size}",
            f"size {NUM_WORDS.get(size, size)}",
        ]
        if hindi:
            forms += [f"{size} number", f"UK{size} mein", f"size {size} mein"]
    elif category == "jeans":
        forms = [
            f"{size} waist",
            f"waist {size}",
            f"waist-{size}",
            f"W{size}",
            f"W-{size}",
            f"size-{size}",
            f"{size}-inch",
            f"{size}W",
        ]
        if hindi:
            forms += [f"{size} waist mein", f"{size} kamar", f"size {size} wala"]
    else:
        map_words = {
            "XS": ["XS", "extra small", "x-small", "extra-small", "size-XS", "XS-size"],
            "S": ["S", "small", "size-S", "S-size", "small size"],
            "M": ["M", "medium", "size-M", "M-size", "med"],
            "L": ["L", "large", "size-L", "L-size", "large size"],
            "XL": ["XL", "extra large", "x-large", "size-XL", "XL-size"],
            "XXL": ["XXL", "double XL", "2XL", "size-XXL", "XX-large"],
        }
        forms = list(map_words[size])
        if hindi:
            forms += [f"{size} size mein", f"size {size} ka", f"{size} mein"]
    choice = rng.choice(forms)
    if prep and "size" not in choice.lower() and not any(choice.startswith(p) for p in ("in ", "waist", "shoe")):
        return rng.choice([f"in {choice}", f"size: {choice}", f"({choice})", choice])
    return choice


def price_phrase(p: int, rng: random.Random, hindi: bool = False) -> str:
    forms = [
        f"below {p}",
        f"at most {p}",
        f"{p}/-",
        f"Rs {p} max",
        f"Rs. {p} cap",
        f"max ₹{p}",
        f"<= {p}",
        f"under INR {p}",
        f"nothing over {p}",
        f"capped at {p}",
        f"budget: {p}",
        f"no higher than {p}",
    ]
    if p >= 1000:
        comma_p = f"{p:,}"
        forms += [
            f"at most {comma_p}",
            f"under ₹{comma_p}",
            f"below Rs {comma_p}",
            f"budget cap {comma_p}",
        ]
    if p % 1000 == 0:
        k = p // 1000
        forms += [f"below {k}k", f"under {k}k", f"max {k}k", f"<= {k}k", f"ceiling {k}k"]
    elif p % 500 == 0 and p >= 1500:
        k = p / 1000
        forms += [f"below {k:g}k", f"under {k:g}k", f"upto {k:g}k"]
    if p % 100 == 0 and 1100 <= p <= 2900:
        h = p // 100
        forms += [f"under {h} hundred", f"max {h} hundred", f"{h} hundred max"]
    if p in PRICE_WORDS:
        pw = PRICE_WORDS[p]
        forms += [f"under {pw}", f"at most {pw}"]

    if hindi:
        h_forms = [
            f"{p} tak",
            f"{p} ke andar",
            f"{p} se kam",
            f"{p}/- tak",
            f"{p} ke neeche",
            f"budget {p} tak",
        ]
        if p % 1000 == 0:
            k = p // 1000
            h_forms += [f"{k}k ke andar", f"{k}k tak", f"{k}k se kam"]
        elif p % 500 == 0 and p >= 1500:
            k = p / 1000
            h_forms += [f"{k:g}k ke under", f"{k:g}k tak"]
        forms = h_forms + forms[:3]

    return rng.choice(forms)


def fix_articles(tokens: list[str]) -> list[str]:
    """Fix 'a' -> 'an' before vowel sounds without changing token count."""
    out = list(tokens)
    for i in range(len(out) - 1):
        low = out[i].lower()
        nxt = out[i + 1].lower().lstrip("\"'(")
        if low in ("a", "an") and nxt:
            starts_vowel = nxt[0] in "aeiou"
            if nxt.startswith(("one", "uk", "uni", "use")):
                starts_vowel = False
            if nxt.startswith(("xs", "xl", "xxl", "x-")):
                starts_vowel = True
            if low == "a" and starts_vowel:
                out[i] = "An" if out[i][0].isupper() else "an"
            elif low == "an" and not starts_vowel:
                out[i] = "A" if out[i][0].isupper() else "a"
    return out


def apply_single_typo(spans: list[tuple[str, dict | None]], rng: random.Random) -> list[tuple[str, dict | None]]:
    """Introduce exactly one realistic single-char typo in one span, preserving word count."""
    eligible = []
    for idx, (txt, eff) in enumerate(spans):
        if eff is None:
            continue
        words = txt.split()
        for w_idx, w in enumerate(words):
            clean = re.sub(r"[^A-Za-z]", "", w)
            if clean in SINGLE_TYPOS:
                eligible.append((idx, w_idx, w, clean, SINGLE_TYPOS[clean]))
            elif clean.lower() in SINGLE_TYPOS:
                repl = SINGLE_TYPOS[clean.lower()]
                if clean[0].isupper():
                    repl = repl.capitalize()
                eligible.append((idx, w_idx, w, clean, repl))
    if not eligible:
        return spans
    idx, w_idx, orig_w, clean, repl = rng.choice(eligible)
    new_w = orig_w.replace(clean, repl, 1)
    words = spans[idx][0].split()
    words[w_idx] = new_w
    new_spans = list(spans)
    new_spans[idx] = (" ".join(words), spans[idx][1])
    return new_spans


def spans_to_record(
    req_id: str,
    spans: list[tuple[str, dict | None]],
    gold_filters: dict,
    target: str,
    tags: list[str],
) -> dict | None:
    """Flatten spans into text/words, validate uniqueness, and brute-force compute earliest."""
    raw_words: list[str] = []
    updates_at_word: dict[int, list[dict]] = defaultdict(list)

    for txt, eff in spans:
        wlist = txt.split()
        if not wlist:
            continue
        raw_words.extend(wlist)
        if eff is not None:
            updates_at_word[len(raw_words)].append(eff)

    words = fix_articles(raw_words)
    text = " ".join(words)
    if words != text.split():
        return None

    N = len(words)
    cur = {"category": None, "colour": None, "size": None, "brand": None, "max_price": None}
    states: dict[int, dict] = {}
    for k in range(1, N + 1):
        for upd in updates_at_word.get(k, []):
            cur = dict(cur)
            cur.update(upd)
        states[k] = cur

    if states[N] != gold_filters:
        return None

    def uniquely_matches(f: dict) -> bool:
        res = search.search("", f, k=2)
        return len(res) == 1 and res[0]["product_id"] == target

    if not uniquely_matches(gold_filters):
        return None

    match_flags = [uniquely_matches(states[k]) for k in range(1, N + 1)]
    earliest = None
    for t in range(1, N + 1):
        if all(match_flags[k - 1] for k in range(t, N + 1)):
            earliest = t
            break

    if earliest is None:
        return None

    return {
        "id": req_id,
        "text": text,
        "words": words,
        "filters": gold_filters,
        "target": target,
        "earliest": earliest,
        "tags": tags,
    }


def build_candidate_pool(rows: list[dict], rng: random.Random) -> list[tuple[dict, dict]]:
    """Build valid (row, gold_filters) pairs with diverse null patterns."""
    pool: list[tuple[dict, dict]] = []
    groups = defaultdict(list)
    for r in rows:
        groups[(r["category"], r["colour"], r["size"] or None, r["brand"])].append(r)

    for r in rows:
        sz = r["size"] or None
        base = {
            "category": r["category"],
            "colour": r["colour"],
            "size": sz,
            "brand": r["brand"],
            "max_price": None,
        }
        if len(search.search("", base, k=2)) == 1:
            pool.append((r, dict(base)))

        peers = sorted(groups[(r["category"], r["colour"], sz, r["brand"])], key=lambda x: x["price"])
        if len(peers) == 1:
            caps = round_price_choices(r["price"], None)
        elif r["product_id"] == peers[0]["product_id"] and peers[0]["price"] < peers[1]["price"]:
            caps = round_price_choices(r["price"], peers[1]["price"])
        else:
            caps = []
        if caps:
            pool.append((r, dict(base, max_price=rng.choice(caps[:3]))))

        nb = dict(base, brand=None)
        if len(search.search("", nb, k=2)) == 1:
            pool.append((r, nb))

        nb_all = sorted(search.search("", nb, k=100), key=lambda x: x["price"])
        if len(nb_all) >= 2 and nb_all[0]["product_id"] == r["product_id"] and nb_all[0]["price"] < nb_all[1]["price"]:
            nb_caps = round_price_choices(r["price"], nb_all[1]["price"])
            if nb_caps:
                pool.append((r, dict(nb, max_price=rng.choice(nb_caps[:2]))))
        elif len(nb_all) == 1:
            nb_caps = round_price_choices(r["price"], None)
            if nb_caps:
                pool.append((r, dict(nb, max_price=rng.choice(nb_caps[:3]))))

        nc = dict(base, colour=None)
        nc_all = sorted(search.search("", nc, k=100), key=lambda x: x["price"])
        if len(nc_all) == 1:
            pool.append((r, nc))
        elif len(nc_all) >= 2 and nc_all[0]["product_id"] == r["product_id"] and nc_all[0]["price"] < nc_all[1]["price"]:
            nc_caps = round_price_choices(r["price"], nc_all[1]["price"])
            if nc_caps:
                pool.append((r, dict(nc, max_price=rng.choice(nc_caps[:2]))))

    return pool


def maybe_lowercase_spans(spans: list[tuple[str, dict | None]], rng: random.Random) -> list[tuple[str, dict | None]]:
    """Lowercase sentence opener/words sometimes while preserving uppercase apparel/UK codes mostly."""
    if rng.random() >= 0.40:
        return spans
    keep_upper = {"I'd", "UK", "XS", "S", "M", "L", "XL", "XXL", "W"}
    out = []
    for txt, eff in spans:
        toks = txt.split()
        new_toks = []
        for t in toks:
            stripped = t.strip(",.?!():-")
            if stripped in keep_upper and rng.random() < 0.7:
                new_toks.append(t)
            else:
                new_toks.append(t.lower())
        out.append((" ".join(new_toks), eff))
    return out


def render_plain_or_codemixed(
    row: dict,
    filters: dict,
    rng: random.Random,
    hindi: bool = False,
    allow_trailing_q: bool = True,
) -> list[tuple[str, dict | None]]:
    """Render a natural English or Hinglish request with varied slot orders and punctuation."""
    spans: list[tuple[str, dict | None]] = []

    if hindi:
        opener = rng.choice(HINDI_OPENERS)
        allow_art = False
    else:
        opener, allow_art = rng.choice(ENG_OPENERS)
    if opener:
        spans.append((opener, None))

    cat_txt = cat_phrase(row, rng)
    cat_span = (cat_txt, {"category": filters["category"]})

    def col_s(prep: bool = False):
        if filters["colour"] is None:
            return None
        return (col_phrase(filters["colour"], rng, prep=prep), {"colour": filters["colour"]})

    def brand_s(prep: bool = False, allow_poss: bool = True):
        if filters["brand"] is None:
            return None
        return (brand_phrase(filters["brand"], rng, prep=prep, hindi=hindi, allow_poss=allow_poss), {"brand": filters["brand"]})

    def size_s(prep: bool = False):
        if filters["size"] is None:
            return None
        return (size_phrase(filters["size"], filters["category"], rng, prep=prep, hindi=hindi), {"size": filters["size"]})

    price_span = (price_phrase(filters["max_price"], rng, hindi=hindi), {"max_price": filters["max_price"]}) if filters["max_price"] is not None else None

    pattern = rng.randint(0, 5)
    plural_cat = filters["category"] in ("running shoes", "sneakers", "sandals", "headphones", "jeans", "track pants")
    use_indef = (not hindi) and allow_art and (not plural_cat) and rng.random() < 0.45

    if pattern == 0:
        # [a] [brand] [colour] [category] [size] [price]
        if use_indef:
            spans.append(("a", None))
        bs = brand_s(prep=False, allow_poss=True)
        cs = col_s(prep=False)
        if bs:
            spans.append(bs)
        if cs:
            spans.append(cs)
        spans.append(cat_span)
        sz = size_s(prep=True)
        if sz:
            spans.append(sz)
        if price_span:
            spans.append(price_span)
    elif pattern == 1:
        # [a] [colour] [brand] [category] [size] [price]
        if use_indef:
            spans.append(("a", None))
        cs = col_s(prep=False)
        bs = brand_s(prep=False, allow_poss=(cs is None))
        if cs:
            spans.append(cs)
        if bs:
            spans.append(bs)
        spans.append(cat_span)
        sz = size_s(prep=True)
        if sz:
            spans.append(sz)
        if price_span:
            spans.append(price_span)
    elif pattern == 2:
        # [a] [category] [by brand] [in colour] [price] [size]
        if use_indef:
            spans.append(("a", None))
        spans.append(cat_span)
        bs = brand_s(prep=True)
        cs = col_s(prep=True)
        if bs:
            spans.append(bs)
        if cs:
            spans.append(cs)
        if price_span:
            spans.append(price_span)
        sz = size_s(prep=True)
        if sz:
            spans.append(sz)
    elif pattern == 3:
        # [colour] [category] [size] [by brand] [price]
        cs = col_s(prep=False)
        if cs:
            spans.append(cs)
        spans.append(cat_span)
        sz = size_s(prep=True)
        if sz:
            spans.append(sz)
        bs = brand_s(prep=True)
        if bs:
            spans.append(bs)
        if price_span:
            spans.append(price_span)
    elif pattern == 4:
        # [price], [colour] [brand] [category] [size]
        if price_span:
            spans.append(price_span)
        cs = col_s(prep=False)
        bs = brand_s(prep=False, allow_poss=(cs is None))
        if cs:
            spans.append(cs)
        if bs:
            spans.append(bs)
        spans.append(cat_span)
        sz = size_s(prep=True)
        if sz:
            spans.append(sz)
    else:
        # [brand] [category] [in colour] [size] [price]
        bs = brand_s(prep=False, allow_poss=True)
        if bs:
            spans.append(bs)
        spans.append(cat_span)
        cs = col_s(prep=True)
        if cs:
            spans.append(cs)
        sz = size_s(prep=True)
        if sz:
            spans.append(sz)
        if price_span:
            spans.append(price_span)

    if hindi:
        spans.append((rng.choice(HINDI_CLOSERS), None))
    elif rng.random() < 0.55:
        spans.append((rng.choice(ENG_CLOSERS), None))

    if rng.random() < 0.35 and len(spans) >= 3:
        eligible_mids = [
            i for i in range(1, len(spans) - 1)
            if spans[i][0].lower() not in ("a", "an")
            and not spans[i][0].endswith((",", ".", "?", "!", "—", ":"))
        ]
        if eligible_mids:
            mid = rng.choice(eligible_mids)
            t, e = spans[mid]
            spans[mid] = (t + ",", e)

    spans = maybe_lowercase_spans(spans, rng)
    if allow_trailing_q and rng.random() < 0.18 and spans:
        t, e = spans[-1]
        spans[-1] = (t.rstrip(".,?!") + rng.choice(["?", "...", "!"]), e)

    return spans


def render_late_constraint(
    row: dict,
    filters: dict,
    rng: random.Random,
) -> list[tuple[str, dict | None]] | None:
    """Build a request that sounds finished, is still ambiguous, then adds the decisive late constraint."""
    candidates = []
    for slot in ("colour", "brand", "size", "max_price"):
        if filters[slot] is None:
            continue
        partial = dict(filters)
        partial[slot] = None
        if len(search.search("", partial, k=2)) > 1:
            candidates.append(slot)
    if not candidates:
        return None

    late_slot = rng.choice(candidates)
    partial = dict(filters)
    partial[late_slot] = None

    hindi = rng.random() < 0.22
    base_spans = render_plain_or_codemixed(row, partial, rng, hindi=hindi, allow_trailing_q=False)

    # Smooth punctuation at end of base clause before late connector
    if base_spans:
        lt, le = base_spans[-1]
        if not lt.endswith((",", "...", "—")):
            base_spans[-1] = (lt + rng.choice([",", "..."]), le)

    connectors = [
        "oh and",
        "btw",
        "also make sure it's",
        "forgot to add,",
        "oh right,",
        "plus",
        "one more thing —",
    ]
    if hindi:
        connectors = ["aur haan,", "btw", "bhool gaya,", "ek aur cheez,"]

    conn = rng.choice(connectors)

    if late_slot == "colour":
        late_txt = col_phrase(filters["colour"], rng, prep=True)
    elif late_slot == "brand":
        late_txt = brand_phrase(filters["brand"], rng, prep=True, hindi=hindi)
    elif late_slot == "size":
        late_txt = size_phrase(filters["size"], filters["category"], rng, prep=True, hindi=hindi)
    else:
        late_txt = price_phrase(filters["max_price"], rng, hindi=hindi)

    spans = list(base_spans) + [(conn, None), (late_txt, {late_slot: filters[late_slot]})]
    if rng.random() < 0.45:
        spans.append((rng.choice(["please", "for my brother", "if in stock", "thanks", "yaar"] if hindi else ["please", "for my sister", "if in stock", "thanks", "for gifting"]), None))

    return spans


def render_correction(
    row: dict,
    filters: dict,
    rng: random.Random,
    subtype: str,
    rows: list[dict],
) -> list[tuple[str, dict | None]] | None:
    """Build a grammatical correction request (mid, trailing, comma, or double)."""
    possible_slots = [s for s in ("colour", "size", "brand", "max_price") if filters[s] is not None]
    if not possible_slots:
        return None

    slot = rng.choice(possible_slots)

    def pick_wrong_values(need_count: int) -> list:
        if slot == "colour":
            alts = [c for c in COLOUR_SYNS if c != filters["colour"]]
            rng.shuffle(alts)
            return alts[:need_count]
        if slot == "size":
            cat = filters["category"]
            if cat in ("running shoes", "sneakers", "sandals"):
                alts = [s for s in ("6", "7", "8", "9", "10", "11") if s != filters["size"]]
            elif cat == "jeans":
                alts = [s for s in ("28", "30", "32", "34", "36") if s != filters["size"]]
            else:
                alts = [s for s in ("XS", "S", "M", "L", "XL", "XXL") if s != filters["size"]]
            rng.shuffle(alts)
            return alts[:need_count]
        if slot == "brand":
            cat_brands = sorted({r["brand"] for r in rows if r["category"] == filters["category"] and r["brand"] != filters["brand"]})
            if len(cat_brands) < need_count:
                cat_brands = sorted({r["brand"] for r in rows if r["brand"] != filters["brand"]})
            rng.shuffle(cat_brands)
            return cat_brands[:need_count]
        gold_p = row["price"]
        lows = [p for p in (300, 400, 500, 600, 700, 800, 1000, 1200, 1500, 2000, 2500, 3000) if p < gold_p]
        if len(lows) < need_count:
            return []
        rng.shuffle(lows)
        return lows[:need_count]

    need = 2 if subtype == "double" else 1
    wrongs = pick_wrong_values(need)
    if len(wrongs) < need:
        return None

    def fmt_slot(val, prep: bool = False) -> str:
        if slot == "colour":
            return col_phrase(val, rng, prep=prep)
        if slot == "size":
            return size_phrase(val, filters["category"], rng, prep=prep)
        if slot == "brand":
            return brand_phrase(val, rng, prep=prep, allow_poss=False)
        return price_phrase(val, rng)

    markers = [
        "actually",
        "wait no,",
        "sorry make that",
        "scratch that,",
        "no wait,",
        "I meant",
        "my bad,",
        "change that to",
    ]

    spans: list[tuple[str, dict | None]] = []
    opener, _ = rng.choice(ENG_OPENERS)
    if opener:
        spans.append((opener, None))

    # Build remaining slots cleanly: pre-noun (none/bare) vs post-noun (always after category)
    cat_span = (cat_phrase(row, rng), {"category": filters["category"]})

    post_slots = []
    for s in ("colour", "brand", "size", "max_price"):
        if s == slot or filters[s] is None:
            continue
        if s == "colour":
            post_slots.append((col_phrase(filters["colour"], rng, prep=True), {"colour": filters["colour"]}))
        elif s == "brand":
            post_slots.append((brand_phrase(filters["brand"], rng, prep=True), {"brand": filters["brand"]}))
        elif s == "size":
            post_slots.append((size_phrase(filters["size"], filters["category"], rng, prep=True), {"size": filters["size"]}))
        else:
            post_slots.append((price_phrase(filters["max_price"], rng), {"max_price": filters["max_price"]}))
    rng.shuffle(post_slots)

    if subtype == "trailing":
        # Put category first, then initial wrong value + other post slots, then closer, then trailing correction
        spans.append(cat_span)
        wrong_span = (fmt_slot(wrongs[0], prep=(slot in ("colour", "brand", "size"))), {slot: wrongs[0]})
        insert_idx = rng.randint(0, len(post_slots))
        combined = post_slots[:insert_idx] + [wrong_span] + post_slots[insert_idx:]
        spans.extend(combined)
        if rng.random() < 0.4:
            spans.append((rng.choice(["please", "for college", "for office"]), None))
        tail_marker = rng.choice(["— oh wait make that", "sorry I meant", "actually change that to", "wait no, make it"])
        spans.append((tail_marker, None))
        spans.append((fmt_slot(filters[slot], prep=False), {slot: filters[slot]}))
    else:
        # Place category first, then insert the correction block among post-noun slots
        # OR if slot is colour/brand and placed before category, keep bare (prep=False)!
        place_pre_noun = (slot in ("colour", "brand") and subtype in ("mid", "comma") and rng.random() < 0.45)

        if subtype == "comma":
            corr_spans = [
                (fmt_slot(wrongs[0], prep=False) + ",", {slot: wrongs[0]}),
                (fmt_slot(filters[slot], prep=False) + ",", {slot: filters[slot]}),
            ]
        elif subtype == "double":
            m1, m2 = rng.sample(["no", "wait", "actually", "sorry make it", "no wait,"], 2)
            corr_spans = [
                (fmt_slot(wrongs[0], prep=(slot in ("colour", "brand") and not place_pre_noun)) + ",", {slot: wrongs[0]}),
                (m1, None),
                (fmt_slot(wrongs[1], prep=False) + ",", {slot: wrongs[1]}),
                (m2, None),
                (fmt_slot(filters[slot], prep=False), {slot: filters[slot]}),
            ]
        else:
            corr_spans = [
                (fmt_slot(wrongs[0], prep=(slot in ("colour", "brand") and not place_pre_noun)) + rng.choice([",", " —"]), {slot: wrongs[0]}),
                (rng.choice(markers), None),
                (fmt_slot(filters[slot], prep=False), {slot: filters[slot]}),
            ]

        if place_pre_noun:
            spans.extend(corr_spans)
            spans.append(cat_span)
            spans.extend(post_slots)
        else:
            spans.append(cat_span)
            insert_idx = rng.randint(0, len(post_slots))
            spans.extend(post_slots[:insert_idx])
            spans.extend(corr_spans)
            spans.extend(post_slots[insert_idx:])

        if rng.random() < 0.45:
            spans.append((rng.choice(ENG_CLOSERS), None))

    spans = maybe_lowercase_spans(spans, rng)
    return spans


def main():
    rng = random.Random(SEED)
    rows = search.load_catalogue()
    pool = build_candidate_pool(rows, rng)

    by_cat = defaultdict(list)
    no_colour_pool = []
    for r, f in pool:
        by_cat[r["category"]].append((r, f))
        if f["colour"] is None:
            no_colour_pool.append((r, f))
    for c in by_cat:
        rng.shuffle(by_cat[c])
    rng.shuffle(no_colour_pool)

    plan_tags: list[tuple[str, str | None]] = (
        [("code_mixed", None)] * 100
        + [("correction", "mid")] * 28
        + [("correction", "trailing")] * 20
        + [("correction", "comma")] * 14
        + [("correction", "double")] * 10
        + [("late_constraint", None)] * 64
        + [("plain", None)] * 164
    )
    assert len(plan_tags) == 400
    rng.shuffle(plan_tags)

    typo_eligible = [i for i, (kind, sub) in enumerate(plan_tags) if kind in ("plain", "code_mixed", "late_constraint") or sub == "mid"]
    typo_indices = set(rng.sample(typo_eligible, 32))

    # Reserve ~14 indices among plain/code_mixed for colour=None candidates
    no_col_eligible = [i for i, (kind, _) in enumerate(plan_tags) if kind in ("plain", "code_mixed")]
    no_col_indices = set(rng.sample(no_col_eligible, min(14, len(no_colour_pool))))

    categories = sorted(by_cat.keys())
    cat_cycle = []
    for c in categories:
        n_c = max(14, round(400 * sum(1 for r in rows if r["category"] == c) / len(rows)))
        cat_cycle.extend([c] * n_c)
    while len(cat_cycle) < 400:
        cat_cycle.append(rng.choice(categories))
    rng.shuffle(cat_cycle)
    cat_cycle = cat_cycle[:400]

    records = []
    seen_texts = set()
    used_product_tag = set()
    cat_pointers = defaultdict(int)
    nc_ptr = 0

    for idx in range(400):
        kind, sub = plan_tags[idx]
        cat = cat_cycle[idx]
        candidates = by_cat[cat]

        rec = None
        for attempt in range(len(candidates) * 2):
            if idx in no_col_indices and attempt == 0 and nc_ptr < len(no_colour_pool):
                r, f = no_colour_pool[nc_ptr]
                nc_ptr += 1
            elif attempt < len(candidates):
                p = (cat_pointers[cat] + attempt) % len(candidates)
                r, f = candidates[p]
            else:
                r, f = rng.choice(pool)

            if attempt < len(candidates) and idx not in no_col_indices and (r["product_id"], kind) in used_product_tag:
                continue

            if kind == "plain":
                spans = render_plain_or_codemixed(r, f, rng, hindi=False)
                tags = []
            elif kind == "code_mixed":
                spans = render_plain_or_codemixed(r, f, rng, hindi=True)
                tags = ["code_mixed"]
            elif kind == "late_constraint":
                spans = render_late_constraint(r, f, rng)
                tags = ["late_constraint"]
            else:
                spans = render_correction(r, f, rng, sub, rows)
                tags = ["correction"]

            if spans is None:
                continue

            if idx in typo_indices:
                spans = apply_single_typo(spans, rng)

            req_id = f"heldout-{idx + 1:04d}"
            cand_rec = spans_to_record(req_id, spans, f, r["product_id"], tags)
            if cand_rec is None:
                continue
            if cand_rec["text"] in seen_texts:
                continue

            rec = cand_rec
            cat_pointers[cat] = (cat_pointers[cat] + 1) % len(candidates)
            used_product_tag.add((r["product_id"], kind))
            seen_texts.add(rec["text"])
            break

        if rec is None:
            raise RuntimeError(f"Failed to generate item {idx} ({kind}, {sub}, {cat})")
        records.append(rec)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    tag_counts = Counter(tuple(r["tags"]) for r in records)
    cat_counts = Counter(r["filters"]["category"] for r in records)
    null_counts = Counter(k for r in records for k, v in r["filters"].items() if v is None)
    avg_len = sum(len(r["words"]) for r in records) / len(records)
    avg_earliest_share = sum(r["earliest"] / len(r["words"]) for r in records) / len(records)
    distinct_targets = len({r["target"] for r in records})

    print(f"Wrote {len(records)} items to {OUT_PATH}")
    print(f"Distinct target products: {distinct_targets}")
    print(f"Tag counts: {dict(tag_counts)}")
    print(f"Null filter counts: {dict(null_counts)}")
    print(f"Category counts: {dict(sorted(cat_counts.items()))}")
    print(f"Average word length: {avg_len:.2f}")
    print(f"Average oracle earliest / N: {avg_earliest_share:.3f}")


if __name__ == "__main__":
    main()
