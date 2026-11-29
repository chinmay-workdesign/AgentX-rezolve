"""Generate label-preserving mutations of dev.jsonl (tests/mutation.jsonl).

Mutation types (each dev request gets mutated across 6 realistic axes, or sampled
deterministically so every mutation type has balanced coverage):
  1. filler_insert   : insert conversational fillers ('um', 'actually wait' NOT used; harmless 'like', 'basically', 'honestly', 'yaar', 'pls')
  2. synonym_swap    : replace exact category/colour words with unseen/varied synonyms
  3. case_punct      : uppercase/lowercase shifts, glued punctuation, hyphens/colons ('size: L', 'UK10', '9uk')
  4. slot_reorder    : reorder attribute clauses while preserving meaning & corrections
  5. single_typo     : inject 1-character realistic typo into 1 brand/colour/category (len >= 5)
  6. number_format   : convert '2k' <-> '2,000' <-> 'two thousand' <-> '2000 rupees'
"""
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "files"
sys.path.insert(0, str(FILES_DIR))
import search as S  # noqa: E402

OUT_PATH = Path(__file__).resolve().parent / "mutation.jsonl"

CAT_REWRITES = {
    "running shoes": ["running kicks", "jogging kicks", "marathon shoes"],
    "sneakers": ["trainers", "kicks", "casual kicks"],
    "sandals": ["flip flops", "slippers", "chappal"],
    "t-shirts": ["tee shirt", "tshirt", "tee-shirt"],
    "track pants": ["trackpants", "sweatpants", "track bottoms"],
    "backpacks": ["bag", "rucksack", "daypack"],
    "headphones": ["earbuds", "earphones", "headset"],
    "watches": ["timepiece", "wrist watch"],
    "wallets": ["billfold", "pocket wallet"],
    "hoodies": ["pullover", "sweatshirt"],
    "dresses": ["frock", "maxi dress"],
    "jackets": ["windbreaker", "bomber jacket"],
    "jeans": ["denim pants", "denims"],
}

COL_REWRITES = {
    "grey": ["charcoal", "slate grey"],
    "white": ["off-white", "chalk white"],
    "beige": ["cream", "ivory"],
    "gold": ["golden", "sunehri"],
    "red": ["crimson", "laal"],
    "maroon": ["burgundy", "wine"],
    "green": ["emerald", "hara"],
    "blue": ["sky blue", "neela"],
    "navy": ["dark blue", "midnight blue"],
    "black": ["jet black", "kaala"],
    "brown": ["chocolate", "bhura"],
    "tan": ["camel", "khaki"],
    "pink": ["blush pink", "gulabi"],
    "yellow": ["mustard", "peela"],
    "silver": ["metallic", "chandi"],
}


def inject_typo(word: str, rng: random.Random) -> str:
    m = re.match(r"^([A-Za-z]+)([^A-Za-z]*)$", word)
    if not m:
        return word
    core, tail = m.group(1), m.group(2)
    if len(core) < 5:
        return word
    idx = rng.randint(1, len(core) - 2)
    op = rng.choice(["dup", "swap"])
    if op == "dup":
        mut = core[:idx] + core[idx] + core[idx:]
    else:
        mut = core[:idx] + core[idx + 1] + core[idx] + core[idx + 2 :]
    return mut + tail


def mutate_request(req, mtype: str, rng: random.Random):
    words = list(req["words"])
    text = req["text"]
    gold = {k: v for k, v in req["filters"].items() if v is not None}

    if mtype == "filler_insert":
        fillers = ["basically", "honestly", "pls", "kindly", "maybe"]
        pos = min(len(words), rng.randint(1, max(1, len(words) - 2)))
        words.insert(pos, rng.choice(fillers))
        new_text = " ".join(words)
    elif mtype == "synonym_swap":
        new_text = text
        cat = gold.get("category")
        col = gold.get("colour")
        if col and col in new_text.lower() and col in COL_REWRITES:
            rep = rng.choice(COL_REWRITES[col])
            if col == "navy" and re.search(r"\bnavy\s+blue\b", new_text, flags=re.I):
                new_text = re.sub(r"\bnavy\s+blue\b", rep, new_text, count=1, flags=re.I)
            elif col == "olive" and re.search(r"\bolive\s+green\b", new_text, flags=re.I):
                new_text = re.sub(r"\bolive\s+green\b", rep, new_text, count=1, flags=re.I)
            else:
                new_text = re.sub(rf"\b{re.escape(col)}\b", rep, new_text, count=1, flags=re.I)
        elif cat and cat in new_text.lower() and cat in CAT_REWRITES:
            rep = rng.choice(CAT_REWRITES[cat])
            new_text = re.sub(rf"\b{re.escape(cat)}\b", rep, new_text, count=1, flags=re.I)
        else:
            words.insert(0, rng.choice(["hey", "hi"]))
            new_text = " ".join(words)
    elif mtype == "case_punct":
        # Flip casing and glue UK/size forms safely
        new_text = re.sub(r"\bsize\s+([A-Za-z0-9]+)\b", lambda m: f"size:{m.group(1).lower()}", text, flags=re.I)
        new_text = re.sub(r"\bUK\s+(\d+)\b", lambda m: f"UK{m.group(1)}", new_text, flags=re.I)
        new_text = re.sub(r"\b(\d+)\s+UK\b", lambda m: f"{m.group(1)}uk", new_text, flags=re.I)
        if new_text == text:
            new_text = text.lower()
    elif mtype == "slot_reorder":
        # Move greeting/closer or split comma clauses if no correction marker present
        if "correction" in req.get("tags", []):
            # Keep correction order; only move trailing polite closer to front
            if words[-1].lower().strip(",.") in ("please", "thanks"):
                w = words.pop()
                new_text = w.strip(",.") + ", " + " ".join(words)
            else:
                new_text = text + " please"
        else:
            parts = [p.strip() for p in text.split(",") if p.strip()]
            if len(parts) >= 3:
                mid = parts[1:-1]
                rng.shuffle(mid)
                new_text = ", ".join([parts[0]] + mid + [parts[-1]])
            else:
                new_text = text + " please"
    elif mtype == "single_typo":
        brand = gold.get("brand")
        cat = gold.get("category")
        mutated = False
        out_w = []
        for w in words:
            clean_w = re.sub(r"[^A-Za-z]", "", w)
            if not mutated and ((brand and clean_w.lower() == brand.lower()) or (cat and clean_w.lower() == cat.lower())) and len(clean_w) >= 5:
                out_w.append(inject_typo(w, rng))
                mutated = True
            else:
                out_w.append(w)
        if not mutated:
            for i, w in enumerate(out_w):
                if len(re.sub(r"[^A-Za-z]", "", w)) >= 6 and w.lower() not in ("please", "budget", "within", "thousand", "hundred"):
                    out_w[i] = inject_typo(w, rng)
                    break
        new_text = " ".join(out_w)
    elif mtype == "number_format":
        mp = gold.get("max_price")
        new_text = text
        if mp and mp % 500 == 0 and mp >= 1000:
            fmt = rng.choice([f"{mp // 1000 if mp % 1000 == 0 else mp / 1000}k", f"{mp:,}", f"{mp} rupees", f"Rs.{mp}"])
            def _rep_price(m):
                raw = m.group(0).lower().replace(",", "").replace("₹", "").replace("rs.", "").replace("rs", "").strip()
                val = float(raw[:-1]) * 1000 if raw.endswith("k") else float(raw)
                return fmt if val >= 100 else m.group(0)
            new_text = re.sub(r"\b(?:₹|rs\.?\s*)?[\d,]+\.?\d*k?\b", _rep_price, text, flags=re.I)
        if new_text == text:
            new_text = text.replace("please", "kindly") if "please" in text else text + " kindly"
    else:
        new_text = text

    new_words = new_text.split()
    return {
        "id": f"{req['id']}-{mtype}",
        "text": new_text,
        "words": new_words,
        "filters": req["filters"],
        "target": req["target"],
        "tags": sorted(set(req.get("tags", []) + [f"mut:{mtype}"])),
        "mutation_type": mtype,
    }


def main():
    rng = random.Random(2026)
    with open(FILES_DIR / "dev.jsonl", encoding="utf-8") as fh:
        dev = [json.loads(line) for line in fh if line.strip()]

    mtypes = ["filler_insert", "synonym_swap", "case_punct", "slot_reorder", "single_typo", "number_format"]
    out = []
    # Apply 2 distinct deterministic mutations per dev request = 600 mutated requests
    for idx, req in enumerate(dev):
        m1 = mtypes[idx % len(mtypes)]
        m2 = mtypes[(idx + 3) % len(mtypes)]
        out.append(mutate_request(req, m1, rng))
        out.append(mutate_request(req, m2, rng))

    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(out)} mutated requests to {OUT_PATH}")


if __name__ == "__main__":
    main()
