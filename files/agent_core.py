"""Incremental anticipatory commerce parser with generalisable matching and hazard flags.

Parses streaming word prefixes into structured product filters:
  category, colour, size, brand, max_price, min_price
while emitting safety flags (`pending`, `open_corr`, `tail_hazard`, `low_confidence`,
`ambiguous`) so the commit policy never guesses prematurely under the -1.0 penalty.
"""
from difflib import SequenceMatcher
import re

from lex import (
    BRAND_SYN,
    CAT_SYN,
    COLOUR_SYN,
    DEVANAGARI_MAP,
    NON_SIZED_CATEGORIES,
    NUMERIC_SIZES,
    NUMW,
    SCALE,
    SIZE_PHRASES,
    SIZE_WORDS,
)

PUNCT = ',.;:!?()"\''
MARKERS = {
    "oops", "sorry", "wait", "actually", "rather", "meant", "mean",
    "nahi", "nahin", "instead", "no", "change", "make", "nope",
    "hmm", "umm", "matlab", "scratch", "forget", "switch", "correction", "bad",
}

NUMRE = re.compile(r"^(?:<=|<|≤)?(?:₹|rs\.?|inr)?(\d[\d,]*\.?\d*|\.\d+)(k)?(?:/-)?$")
PRICE_RANGE_RE = re.compile(r"^(?:₹|rs\.?)?(\d[\d,]*\.?\d*)(k)?-(?:₹|rs\.?)?(\d[\d,]*\.?\d*)(k)?$")
INLINE_SLOT_RE = re.compile(r"^(size|uk|waist)[:=-]([a-z0-9-]+)$")
GLUED_UK_PREFIX_RE = re.compile(r"^(?:uk|size)[-:]?(\d{1,2}|xs|s|m|l|xl|xxl)$")
GLUED_UK_SUFFIX_RE = re.compile(r"^(\d{1,2})[-:]?uk$")
SIZE_UK_COMBO_RE = re.compile(r"^size[:=-]?(\d{1,2})uk$")
WAIST_SHORT_RE = re.compile(r"^w[-:]?(28|30|32|34|36)$")
WAIST_SUFFIX_RE = re.compile(r"^(28|30|32|34|36)w$")
SIZE_SUFFIX_HYPHEN_RE = re.compile(r"^(xs|s|m|l|xl|xxl)-size$")
NON_SIZE_NEXT_WORDS = {
    "pair", "pairs", "piece", "pieces", "item", "items", "day", "days",
    "week", "weeks", "month", "months", "year", "years", "percent", "off", "stars", "star",
}
MIN_PRICE_PREFIXES = {"above", "over", "min", "minimum", "least", "starting"}
MIN_PRICE_CONTEXT_SKIP = {"at"}  # e.g. 'at least'

# Words that commonly precede a trailing correction, continuation, or unfinished clause
TAIL_HAZARD_WORDS = {
    "i", "my", "or", "but", "um", "uh", "er", "well", "arre", "yaar", "oh",
    "also", "and", "for", "as", "with", "to", "by", "from", "in", "only",
    "than", "at", "not", "within", "under", "below", "max", "budget",
    "upto", "up", "size", "uk", "waist", "numero", "that", "it",
    "one", "aur", "ek", "more", "exceeding", "most", "capped",
    "rs", "rupees", "rupee", "inr", "₹", "between", "above", "over", "least",
}

# Conversational English & Hindi/Hinglish fillers that are NOT unknown product attributes
KNOWN_FILLERS = {
    "a", "an", "the", "i", "i'm", "i'd", "i'll", "i've", "me", "my", "myself",
    "we", "you", "your", "he", "she", "it", "it's", "its", "they", "them",
    "this", "that", "that's", "these", "those", "am", "is", "are", "was", "were",
    "be", "been", "being", "have", "has", "had", "do", "does", "did", "don't",
    "doesn't", "can't", "cannot", "can", "could", "would", "should", "will", "shall", "may", "might",
    "in", "on", "at", "by", "for", "from", "with", "about", "of", "to", "as",
    "if", "or", "and", "but", "not", "only", "just", "any", "some", "all",
    "than", "more", "less", "under", "below", "within", "up", "upto", "max",
    "maximum", "min", "minimum", "least", "most", "exceeding", "capped", "cap", "around",
    "roughly", "approx", "approximately", "between", "above", "over", "starting",
    "hi", "hey", "hello", "please", "pls", "plz", "kindly", "thanks", "thank", "ty",
    "ok", "okay", "sure", "yes", "yeah", "yep", "oh", "um", "uh", "er", "well",
    "looking", "look", "need", "want", "wanted", "find", "get", "give", "show",
    "search", "pull", "stock", "carry", "got", "hunting", "seeking", "locate",
    "prefer", "preference", "like", "love", "buy", "order", "pick", "choose", "grab",
    "check", "recommend", "suggest", "trying", "chance", "available", "btw",
    "budget", "price", "cost", "rs", "rupee", "rupees", "inr", "brand", "made",
    "colour", "color", "shade", "size", "sizes", "waist", "uk", "numero",
    "number", "pair", "pairs", "piece", "item", "product", "stuff", "thing", "one",
    "else", "way", "forgot", "add", "mention", "half", "plus", "added",
    # Occasion / recipient / benign modifiers
    "wedding", "office", "work", "gym", "college", "school", "party", "travel",
    "trip", "weekend", "daily", "wear", "casual", "formal", "gift", "gifting", "present",
    "brother", "sister", "dad", "father", "mom", "mother", "friend", "husband",
    "wife", "son", "daughter", "cousin", "myself", "week", "today", "soon",
    "nothing", "too", "very", "really", "super", "nice", "good", "best",
    "flashy", "simple", "plain", "light", "heavy", "cheap", "affordable",
    "comfortable", "comfy", "stylish", "new", "latest", "also", "maybe",
    "basically", "honestly", "morning", "workouts", "monsoon", "weather",
    "festive", "everyday", "shoe", "anti-theft", "group", "deal", "friday",
    # Hindi / Hinglish conversational words & postpositions
    "mujhe", "mere", "meri", "mera", "liye", "hamare", "aapke", "apne",
    "paas", "hai", "hain", "ho", "hoga", "milega", "milegi", "mil", "jayega", "sakta",
    "chahiye", "chahie", "dikhao", "dikha", "batao", "bata", "dena", "dijiye",
    "de", "karo", "kar", "lena", "bhaiya", "bhai", "dost", "yaar",
    "ji", "sir", "madam", "haan", "han", "kya", "kaun", "koi", "ek", "aur",
    "baat", "wala", "wali", "wale", "mein", "me", "mai", "ka", "ki", "ke",
    "ko", "se", "pe", "par", "tak", "andar", "neeche", "niche", "kam",
    "jyada", "zyada", "rupaye", "rupaiye", "rupya", "arre", "are", "acha",
    "accha", "theek", "thik", "bas", "toh", "to", "bhi", "jaldi", "bhejo",
    "dekhna", "tha",
}

_MULTI_PHRASES = {}
for _k, _v in CAT_SYN.items():
    if " " in _k:
        _MULTI_PHRASES[_k] = ("category", _v)
for _k, _v in COLOUR_SYN.items():
    if " " in _k:
        _MULTI_PHRASES.setdefault(_k, ("colour", _v))
for _k, _v in BRAND_SYN.items():
    if " " in _k:
        _MULTI_PHRASES.setdefault(_k, ("brand", _v))
for _k, _v in SIZE_PHRASES.items():
    if " " in _k:
        _MULTI_PHRASES.setdefault(_k, ("size", _v))

_MAX_PHRASE_LEN = max((len(k.split()) for k in _MULTI_PHRASES), default=1)

PHRASE_STARTS = set()
for _dict in (CAT_SYN, COLOUR_SYN, BRAND_SYN, SIZE_PHRASES):
    for _k in _dict:
        _parts = _k.split()
        for _idx in range(1, len(_parts)):
            PHRASE_STARTS.add(" ".join(_parts[:_idx]))
PHRASE_STARTS |= {
    "kesar", "extra", "double", "triple", "xx", "2", "3", "casual", "pair", "navy", "olive",
    "off", "dark", "midnight", "sky", "moss", "ash", "slate", "blush", "forest",
    "button", "bag", "flip", "tee", "track", "running", "jogging", "hooded",
    "wrist", "saadhe", "sawa", "paune", "one", "deep", "wine", "street", "everyday",
}

_FUZZY_VOCAB = {}
for _k, _v in BRAND_SYN.items():
    if " " not in _k and len(_k) >= 4:
        _FUZZY_VOCAB.setdefault(_k, ("brand", _v))
for _k, _v in COLOUR_SYN.items():
    if " " not in _k and len(_k) >= 4:
        _FUZZY_VOCAB.setdefault(_k, ("colour", _v))
for _k, _v in CAT_SYN.items():
    if " " not in _k and len(_k) >= 4:
        _FUZZY_VOCAB.setdefault(_k, ("category", _v))
_FUZZY_KEYS = sorted(_FUZZY_VOCAB)


def _strip_emojis(text: str) -> str:
    """Strip emoji/pictograph characters glued to tokens without touching ASCII/INR/Devanagari."""
    out = []
    for ch in text:
        cp = ord(ch)
        if cp < 0x2000 or ch in ("₹", "≤", "—", "–", "’") or (0x0900 <= cp <= 0x097F):
            out.append(ch)
    return "".join(out)


def clean(w: str) -> str:
    s = _strip_emojis(w).replace("’", "'").strip(PUNCT + "—–")
    if s.endswith("/-"):
        s = s[:-2].strip(PUNCT)
    if s.lower().endswith("'s") and len(s) > 2:
        low_s = s.lower()
        if low_s not in ("it's", "that's", "what's", "he's", "she's"):
            s = s[:-2]
    return s


def _preprocess(words):
    """Normalize and expand glued size/waist/Devanagari tokens while tracking boundaries."""
    out = []
    for raw in words:
        if not raw or not raw.strip():
            continue
        stripped_trail = _strip_emojis(raw).rstrip('"\')')
        ended_sent = stripped_trail.endswith((".", "!", "?"))
        ended_comma = stripped_trail.endswith(",")
        c = clean(raw)
        if not c:
            continue
        cl = DEVANAGARI_MAP.get(c, c).lower()

        m_combo = SIZE_UK_COMBO_RE.match(cl)
        if m_combo:
            out.append(("size", "size", False, False))
            out.append((m_combo.group(1), m_combo.group(1), False, False))
            out.append(("uk", "uk", ended_sent, ended_comma))
            continue

        m_uk_suf = GLUED_UK_SUFFIX_RE.match(cl)
        if m_uk_suf:
            out.append((m_uk_suf.group(1), m_uk_suf.group(1), False, False))
            out.append(("uk", "uk", ended_sent, ended_comma))
            continue

        m_uk_pre = GLUED_UK_PREFIX_RE.match(cl)
        if m_uk_pre:
            val = m_uk_pre.group(1)
            out.append(("uk", "uk", False, False))
            out.append((val.upper() if val in ("xs", "s", "m", "l", "xl", "xxl") else val, val, ended_sent, ended_comma))
            continue

        m_wsuf = WAIST_SUFFIX_RE.match(cl)
        if m_wsuf:
            out.append(("waist", "waist", False, False))
            out.append((m_wsuf.group(1), m_wsuf.group(1), ended_sent, ended_comma))
            continue

        m_wshort = WAIST_SHORT_RE.match(cl)
        if m_wshort:
            out.append(("waist", "waist", False, False))
            out.append((m_wshort.group(1), m_wshort.group(1), ended_sent, ended_comma))
            continue

        m_ssuf = SIZE_SUFFIX_HYPHEN_RE.match(cl)
        if m_ssuf:
            sv = m_ssuf.group(1)
            out.append((sv.upper(), sv, False, False))
            out.append(("size", "size", ended_sent, ended_comma))
            continue

        m_inline = INLINE_SLOT_RE.match(cl)
        if m_inline:
            left_orig = c[: m_inline.end(1)]
            right_raw = c[m_inline.start(2) :]
            right_cl = right_raw.lower()
            out.append((left_orig, left_orig.lower(), False, False))
            if right_cl in SIZE_PHRASES:
                parts = SIZE_PHRASES[right_cl].split() if " " in SIZE_PHRASES[right_cl] else [right_raw]
                out.append((right_raw, right_cl, ended_sent, ended_comma))
            else:
                out.append((right_raw, right_cl, ended_sent, ended_comma))
            continue

        out.append((c, cl, ended_sent, ended_comma))
    return out


def _fuzzy_lookup(token_low: str):
    """Conservative difflib fuzzy match against brands, colours, categories."""
    if len(token_low) < 4 or not token_low.isalpha():
        return None
    if token_low in KNOWN_FILLERS or token_low in MARKERS or token_low in NUMW or token_low in SCALE:
        return None
    best_by_target = {}
    for cand in _FUZZY_KEYS:
        min_len = min(len(cand), len(token_low))
        max_diff = 1 if min_len <= 5 else 2
        if abs(len(cand) - len(token_low)) > max_diff:
            continue
        min_ratio = 0.88 if min_len <= 4 else 0.80
        r = SequenceMatcher(None, token_low, cand).ratio()
        if r >= min_ratio:
            slot_val = _FUZZY_VOCAB[cand]
            prev = best_by_target.get(slot_val, 0.0)
            if r > prev:
                best_by_target[slot_val] = r
    if not best_by_target:
        return None
    ranked = sorted(best_by_target.items(), key=lambda kv: kv[1], reverse=True)
    (best_slot, best_val), best_r = ranked[0]
    if len(ranked) > 1 and (best_r - ranked[1][1]) < 0.06:
        return None
    return best_slot, best_val, best_r


def _can_continue_number(cur: float, next_w: str, half: bool) -> bool:
    if next_w in SCALE or next_w == "half":
        return True
    if next_w in ("and", "a"):
        return True
    if next_w not in NUMW:
        return False
    nv = NUMW[next_w]
    if half:
        return nv < 10 and nv == int(nv)
    if cur == 0:
        return True
    if cur in (20, 30, 40, 50, 60, 70, 80, 90) and 1 <= nv <= 9:
        return True
    return False


def parse(words, use_semantic_fallback: bool = False):
    """Parse a prefix of words into slots and safety/confidence metadata."""
    items = _preprocess(words)
    toks = [x[0] for x in items]
    low = [x[1] for x in items]
    ended_sent = [x[2] for x in items]
    ended_comma = [x[3] for x in items]
    n = len(toks)

    slots = {}
    events = []  # (index, slot, val)
    marker_idx = None
    pending = False
    ambiguous = False
    fuzzy_hits = 0
    semantic_hits = 0
    unknown_tokens = []
    i = 0

    semantic_mapper = None
    if use_semantic_fallback:
        from semantic_fallback import get_semantic_mapper
        semantic_mapper = get_semantic_mapper()

    def _record(idx, slot, val):
        nonlocal ambiguous
        if idx > 0 and low[idx - 1] == "not":
            return
        # Detect explicit 'X or Y' alternative ambiguity for the same slot when no correction marker intervened
        if (
            idx >= 2
            and low[idx - 1] == "or"
            and events
            and events[-1][1] == slot
            and events[-1][2] != val
            and (marker_idx is None or marker_idx < events[-1][0])
        ):
            ambiguous = True
        slots[slot] = val
        events.append((idx, slot, val))

    while i < n:
        t, l = toks[i], low[i]

        # Explicit slot clearing: 'any brand' / 'no brand' / 'no budget'
        if l in ("any", "no") and i + 1 < n and low[i + 1] in ("brand", "colour", "color", "size", "budget", "price"):
            target_slot = {"color": "colour", "budget": "max_price", "price": "max_price"}.get(low[i + 1], low[i + 1])
            slots.pop(target_slot, None)
            events.append((i, target_slot, None))
            i += 2
            continue

        if l in MARKERS:
            if l == "make" and i + 1 < n and low[i + 1] == "sure":
                i += 1
                continue
            if l == "wait" and i > 0 and low[i - 1] in ("can't", "cannot"):
                i += 1
                continue
            if l == "bad" and not (i > 0 and low[i - 1] == "my"):
                i += 1
                continue
            marker_idx = i
            i += 1
            continue

        # Disambiguate 'cap' as budget ceiling ('Rs. 750 cap', 'budget cap 2,400') vs headwear 'caps'
        if l in ("cap", "caps"):
            recent_price = bool(events and events[-1][1] == "max_price" and events[-1][0] >= i - 2)
            prev_budget_word = i > 0 and low[i - 1] in ("budget", "price", "max", "maximum", "cost")
            prev_num_or_scale = i > 0 and (bool(NUMRE.match(low[i - 1])) or low[i - 1] in SCALE)
            if prev_budget_word or (l == "cap" and (recent_price or prev_num_or_scale)):
                if prev_budget_word and i + 1 >= n:
                    pending = True
                i += 1
                continue

        # 1. Multi-word phrase match (longest first, L >= 2)
        matched = False
        for L in range(min(_MAX_PHRASE_LEN, n - i), 1, -1):
            ph = " ".join(low[i : i + L])
            if ph in _MULTI_PHRASES:
                slot_k, slot_v = _MULTI_PHRASES[ph]
                _record(i, slot_k, slot_v)
                i += L
                matched = True
                break
        if matched:
            continue

        # 2. Single-word category, brand, colour, size phrase
        if l in SIZE_PHRASES:
            _record(i, "size", SIZE_PHRASES[l])
            i += 1
            continue
        if l in CAT_SYN:
            _record(i, "category", CAT_SYN[l])
            i += 1
            continue
        if l == "kesar" or (
            i + 1 < n
            and SequenceMatcher(None, l, "kesar").ratio() >= 0.80
            and SequenceMatcher(None, low[i + 1], "loom").ratio() >= 0.75
        ):
            if i + 1 < n and SequenceMatcher(None, low[i + 1], "loom").ratio() >= 0.75:
                _record(i, "brand", "Kesar Loom")
                i += 2
                continue
            if i + 1 >= n:
                pending = True
            i += 1
            continue
        if l in BRAND_SYN:
            _record(i, "brand", BRAND_SYN[l])
            i += 1
            continue
        if l in COLOUR_SYN:
            _record(i, "colour", COLOUR_SYN[l])
            i += 1
            if l in ("navy", "olive") and i < n and low[i] in ("blue", "green"):
                i += 1
            elif l in ("navy", "olive") and i >= n:
                pending = True
            continue

        # 3. Explicit size keyword ('size', 'uk', 'waist', 'numero')
        if l in ("size", "uk", "waist", "numero"):
            if i + 1 < n:
                nx, nxl = toks[i + 1], low[i + 1]
                if nxl in ("size", "uk", "waist", "number"):
                    i += 1
                    continue
                if nxl in SIZE_PHRASES:
                    _record(i, "size", SIZE_PHRASES[nxl])
                    i += 2
                    continue
                if i + 2 < n and f"{nxl} {low[i + 2]}" in SIZE_PHRASES:
                    _record(i, "size", SIZE_PHRASES[f"{nxl} {low[i + 2]}"])
                    i += 3
                    continue
                if nxl in SIZE_WORDS and (l in ("size", "uk") or nxl not in ("s", "m", "l") or nx in ("S", "M", "L")):
                    _record(i, "size", SIZE_WORDS[nxl])
                    i += 2
                    continue
                if nxl in ("extra", "double", "triple", "xx"):
                    i += 1
                    continue
                m = NUMRE.match(nxl)
                if m and not m.group(2):
                    num_v = float(m.group(1).replace(",", ""))
                    if num_v < 100 and num_v == int(num_v):
                        _record(i, "size", str(int(num_v)))
                        i += 2
                        if i < n and low[i] in ("uk", "waist", "number"):
                            i += 1
                        continue
                if nxl in NUMW:
                    j = i + 1
                    cur_s = 0.0
                    while j < n and low[j] in NUMW and _can_continue_number(cur_s, low[j], False):
                        cur_s += NUMW[low[j]]
                        j += 1
                    if 0 < cur_s < 100 and cur_s == int(cur_s):
                        _record(i, "size", str(int(cur_s)))
                        i = j
                        if i < n and low[i] in ("uk", "waist", "number"):
                            i += 1
                        if j >= n:
                            pending = True
                        continue
            else:
                prev_was_size = events and events[-1][1] == "size" and events[-1][0] >= i - 2
                if not prev_was_size or l == "size":
                    pending = True
            i += 1
            continue

        # 4. Size modifier prefixes ('extra', 'double', 'triple', 'xx')
        if l in ("extra", "double", "triple", "xx"):
            if i + 1 < n:
                nx = low[i + 1]
                val = None
                if l == "extra" and nx == "large":
                    val = "XL"
                elif l == "extra" and nx == "small":
                    val = "XS"
                elif l == "double" and nx in ("xl", "extra", "large"):
                    val = "XXL"
                elif l == "triple" and nx in ("xl", "extra", "large"):
                    val = "XXXL"
                if val:
                    _record(i, "size", val)
                    i += 2
                    if l in ("double", "triple") and nx == "extra" and i < n and low[i] == "large":
                        i += 1
                    continue
            else:
                pending = True
            i += 1
            continue

        # 5. Standalone alpha size tokens
        if t in ("XS", "S", "M", "L", "XL", "XXL") or l in ("xs", "xl", "xxl", "2xl", "3xl", "xxxl", "small", "medium", "med", "large"):
            _record(i, "size", SIZE_WORDS[l])
            i += 1
            if i < n and low[i] == "size":
                i += 1
            continue

        # 6. Price ranges ('2000-2500', '1.5k-2k') and numeric / number-word prices
        mr = PRICE_RANGE_RE.match(l)
        if mr:
            lo = float(mr.group(1).replace(",", "")) * (1000 if mr.group(2) else 1)
            hi = float(mr.group(3).replace(",", "")) * (1000 if mr.group(4) else 1)
            if lo >= 100 and hi >= lo:
                _record(i, "min_price", int(lo))
                _record(i, "max_price", int(hi))
            i += 1
            continue

        m = NUMRE.match(l)
        if m or l in NUMW or l in SCALE or l in ("saadhe", "dhai", "derh", "sawa", "paune"):
            j = i
            total = 0.0
            cur = 0.0
            if m:
                v = float(m.group(1).replace(",", ""))
                if m.group(2):
                    v *= 1000
                j = i + 1
                if j < n and not ended_sent[j - 1]:
                    if low[j] in ("thousand", "hazaar", "hazar", "k"):
                        v *= 1000
                        j += 1
                    elif low[j] in ("hundred", "sau"):
                        v *= 100
                        j += 1
                val = v
            else:
                half = False
                quarter = False
                minus_quarter = False
                while j < n:
                    if j > i and (ended_sent[j - 1] or ended_comma[j - 1]):
                        break
                    w = low[j]
                    if w not in NUMW and w not in SCALE and w not in ("saadhe", "dhai", "derh", "sawa", "paune", "and", "a", "half"):
                        break
                    if j > i and w == "one" and j + 1 < n and low[j + 1] in ("more", "aur", "piece", "thing"):
                        break
                    if w == "and":
                        if j + 1 < n and (low[j + 1] in NUMW or low[j + 1] in SCALE or low[j + 1] in ("a", "half")):
                            j += 1
                            continue
                        break
                    if w == "a":
                        if j > i and low[j - 1] == "and" and j + 1 < n and low[j + 1] == "half":
                            j += 1
                            continue
                        break
                    if w == "saadhe":
                        if j > i:
                            break
                        half = True
                    elif w == "sawa":
                        if j > i:
                            break
                        quarter = True
                    elif w == "paune":
                        if j > i:
                            break
                        minus_quarter = True
                    elif w == "half":
                        cur += 0.5
                    elif w == "dhai":
                        if cur > 0:
                            break
                        cur += 2.5
                    elif w in ("derh", "dedh"):
                        if cur > 0:
                            break
                        cur += 1.5
                    elif w in NUMW:
                        if j > i and not _can_continue_number(cur, w, half):
                            break
                        cur += NUMW[w]
                    else:
                        if half:
                            cur = (cur or 1) + 0.5
                            half = False
                        if quarter:
                            cur = (cur or 1) + 0.25
                            quarter = False
                        if minus_quarter:
                            cur = max(0.25, (cur or 1) - 0.25)
                            minus_quarter = False
                        if w in ("hundred", "sau"):
                            cur = (cur or 1) * 100
                        else:
                            total += (cur or 1) * 1000
                            cur = 0.0
                    j += 1
                if half:
                    cur = (cur or 1) + 0.5
                if quarter:
                    cur = (cur or 1) + 0.25
                if minus_quarter:
                    cur = max(0.25, (cur or 1) - 0.25)
                val = total + cur

            if j >= n:
                pending = True

            if val >= 100:
                # Check whether this number is a min_price ('above 3000', 'at least 1500', 'between 1000 and 2000')
                is_between_lo = i > 0 and low[i - 1] == "between" and j < n and low[j] == "and"
                is_min_kw = (
                    i > 0
                    and low[i - 1] in MIN_PRICE_PREFIXES
                    and not (i >= 2 and low[i - 2] in ("nothing", "no", "not"))
                )
                is_from_price = i > 0 and low[i - 1] == "from" and j < n and low[j] == "to"
                if is_between_lo or is_min_kw or is_from_price:
                    _record(i, "min_price", int(val))
                else:
                    _record(i, "max_price", int(val))
            elif val > 0 and val == int(val):
                sval = str(int(val))
                followed_by_unit = j < n and low[j] in ("uk", "number", "waist")
                followed_by_non_size = j < n and low[j] in NON_SIZE_NEXT_WORDS
                preceded_by_unit = i > 0 and low[i - 1] in ("size", "uk", "waist", "numero")
                open_corr_now = marker_idx is not None and not any(ix > marker_idx for ix, _, _ in events)
                contextual_size = (
                    not followed_by_non_size
                    and sval in NUMERIC_SIZES
                    and (open_corr_now or "size" in slots)
                    and not (j < n and low[j] in SCALE)
                )
                if followed_by_unit:
                    _record(i, "size", sval)
                    j += 1
                elif preceded_by_unit or contextual_size:
                    _record(i, "size", sval)
            i = max(j, i + 1)
            continue

        # 7. Safe fuzzy matching
        fz = _fuzzy_lookup(l)
        if fz is not None:
            fslot, fval, _ = fz
            _record(i, fslot, fval)
            fuzzy_hits += 1
            i += 1
            continue

        # 8. Unknown-token handler (and optional cached semantic fallback)
        if l not in KNOWN_FILLERS and l not in ("<", "<=", "≤") and len(l) >= 3 and any(ch.isalpha() for ch in l):
            if i == n - 1 and l in PHRASE_STARTS:
                pending = True
            else:
                mapped = semantic_mapper.map_token(l) if semantic_mapper is not None else None
                if mapped is not None:
                    mslot, mval, _ = mapped
                    _record(i, mslot, mval)
                    semantic_hits += 1
                else:
                    unknown_tokens.append(l)

        i += 1

    # Drop size for explicitly non-sized categories ('small backpack' / 'large watch')
    if slots.get("category") in NON_SIZED_CATEGORIES:
        slots.pop("size", None)

    if n:
        tail1 = low[-1]
        if tail1 in PHRASE_STARTS or (n >= 2 and " ".join(low[-2:]) in PHRASE_STARTS):
            if not (n >= 2 and low[-2] in ("for", "at", "in") and tail1 in ("college", "school", "casual")):
                pending = True
        if tail1 in ("under", "below", "within", "max", "budget", "than", "upto", "up", "to", "size", "uk", "waist", "by", "from", "only", "in", "rs", "₹", "inr", "between", "above", "over", "least", "<", "<=", "≤"):
            pending = True

    open_corr = marker_idx is not None and not any(ix > marker_idx for ix, _, _ in events)
    raw_tail_empty = bool(words and not clean(words[-1]))
    tail_hazard = bool((n and low[-1] in TAIL_HAZARD_WORDS) or raw_tail_empty)
    if raw_tail_empty:
        pending = True
    low_confidence = bool(unknown_tokens) or ambiguous

    conf = min(1.0, len(slots) / 4.0) * 0.70 + (0.15 if "category" in slots else 0.0) + (0.15 if len(slots) >= 4 else 0.0)
    if pending or tail_hazard:
        conf *= 0.65
    if open_corr:
        conf *= 0.30
    if low_confidence:
        conf *= 0.50
    if fuzzy_hits:
        conf *= 0.92 ** fuzzy_hits
    conf = round(max(0.0, min(1.0, conf)), 3)

    meta = {
        "pending": pending,
        "open_corr": open_corr,
        "tail_hazard": tail_hazard,
        "low_confidence": low_confidence,
        "ambiguous": ambiguous,
        "marker_idx": marker_idx,
        "fuzzy_hits": fuzzy_hits,
        "semantic_hits": semantic_hits,
        "unknown_tokens": unknown_tokens,
        "confidence": conf,
    }
    return slots, meta
