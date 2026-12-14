"""Catalogue-grounded vocabularies and generalisable English/Hindi synonym tables.

Note: catalogue.csv is read ONLY at import time to enumerate static attribute
vocabularies (categories, brands, colours, size tokens, non-sized categories).
No product rows, IDs, or prices are stored or consulted at run time.
"""
from search import load_catalogue

_CAT = load_catalogue()
CATEGORIES = sorted({p["category"] for p in _CAT})
BRANDS = sorted({p["brand"] for p in _CAT})
COLOURS = sorted({p["colour"] for p in _CAT})
SIZES = sorted({p["size"] for p in _CAT if p["size"]})
NUMERIC_SIZES = {s for s in SIZES if s.isdigit()}
ALPHA_SIZES = {s for s in SIZES if not s.isdigit()}
NON_SIZED_CATEGORIES = sorted({p["category"] for p in _CAT if not p["size"]})
CATEGORY_VALID_SIZES = {cat: {p["size"] for p in _CAT if p["category"] == cat and p["size"]} for cat in CATEGORIES}
APPAREL_CATEGORIES = {cat for cat, szs in CATEGORY_VALID_SIZES.items() if szs and all(not s.isdigit() for s in szs)}
FOOTWEAR_CATEGORIES = {cat for cat, szs in CATEGORY_VALID_SIZES.items() if szs and all(s.isdigit() and int(s) < 20 for s in szs)}
WAIST_CATEGORIES = {cat for cat, szs in CATEGORY_VALID_SIZES.items() if szs and all(s.isdigit() and int(s) >= 20 for s in szs)}
del _CAT

_COLOURS_SET = set(COLOURS)
_CATS_SET = set(CATEGORIES)

COLOUR_SYN = {_c: _c for _c in COLOURS}
# A catalogue colour wins in every spelling: "sky-blue" is the catalogue's "sky blue",
# never a synonym of plain "blue".
for _c in COLOURS:
    if " " in _c:
        COLOUR_SYN.setdefault(_c.replace(" ", "-"), _c)


def _add_col(target, *phrases):
    if target not in _COLOURS_SET:
        return
    for p in phrases:
        COLOUR_SYN.setdefault(p, target)

_add_col("grey", "gray", "charcoal", "charcoal grey", "charcoal gray", "charcoal-grey", "charcoal-gray", "ash", "ash grey", "ash gray", "ash-grey", "slate", "slate grey", "slate gray", "slate-grey", "dark grey", "dark gray", "dark-grey", "light grey", "light gray", "light-grey", "smoke")
_add_col("white", "off white", "off-white", "chalk white", "chalk-white", "snow white", "snow-white", "pure white", "pure-white", "crisp white", "crisp-white", "safed", "safaid")
_add_col("beige", "cream", "ivory", "sand", "sand beige", "ecru", "oatmeal", "champagne", "badami")
# NOTE: English homographs ("jute" material, "pile" fabric) are intentionally NOT mapped;
# they silently overwrote correct category/colour slots (see AUDIT/SECURITY_AND_STATE_AUDIT.md B2).
_add_col("gold", "golden", "sunehri", "sunehra", "sunehre")
_add_col("red", "crimson", "scarlet", "cherry", "ruby", "bright red", "bright-red", "blood red", "blood-red", "laal", "lal")
_add_col("maroon", "wine", "wine red", "wine-red", "burgundy", "oxblood", "dark red", "dark-red")
_add_col("green", "emerald", "forest green", "forest-green", "forest", "leaf green", "leaf-green", "mint", "mint green", "mint-green", "dark green", "dark-green", "lime", "hara", "hari", "hare")
_add_col("olive", "olive green", "olive-green", "moss green", "moss-green", "moss", "army green", "army-green", "sage")
_add_col("blue", "sky blue", "sky-blue", "cobalt", "cobalt blue", "cobalt-blue", "royal blue", "royal-blue", "light blue", "light-blue", "denim blue", "denim-blue", "neela", "neeli", "neele", "nila", "nili", "nile")
_add_col("navy", "navy blue", "navy-blue", "dark blue", "dark-blue", "midnight blue", "midnight-blue", "deep blue", "deep-blue", "midnight")
_add_col("black", "jet black", "jet-black", "pitch black", "pitch-black", "matte black", "matte-black", "blk", "kaala", "kala", "kaale", "kale", "kaali", "kali")
_add_col("brown", "chocolate", "coffee", "coffee brown", "coffee-brown", "dark brown", "dark-brown", "chestnut", "espresso", "bhura", "bhoora", "bhuri", "bhoori", "bhure", "bhoore")
_add_col("tan", "camel", "khaki", "khakhi", "fawn", "caramel")
_add_col("pink", "rose", "rose pink", "rose-pink", "blush", "blush pink", "blush-pink", "pastel pink", "pastel-pink", "magenta", "gulabi")
_add_col("silver", "metallic", "chrome", "chrome silver", "chrome-silver", "steel", "chandi", "chaandi")
_add_col("yellow", "mustard", "mustard yellow", "mustard-yellow", "lemon", "lemon yellow", "lemon-yellow", "amber", "peela", "pila", "peeli", "pili", "peele")

CAT_SYN = {}

def addc(cat, *ws):
    if cat not in _CATS_SET:
        return
    for w in ws:
        CAT_SYN.setdefault(w, cat)

addc("sneakers", "sneakers", "sneaker", "casual shoes", "casual shoe", "casual sneakers", "casual sneaker", "casual kicks", "street shoes", "street shoe", "street kicks", "everyday shoes", "everyday kicks", "low-tops", "low tops", "low-top", "low top", "trainers", "trainer", "kicks", "canvas shoes", "canvas kicks", "skate shoes", "tennis shoes", "court shoes", "plimsolls", "joote", "joota", "jootey", "juta")
addc("running shoes", "running shoes", "running shoe", "runners", "runner", "running sneakers", "running sneaker", "running kicks", "jogging shoes", "jogging shoe", "jogging kicks", "marathon shoes", "marathon shoe", "athletic shoes", "sports shoes", "sport shoes", "track shoes", "daudne wale joote", "sports joote", "running joote")
addc("sandals", "sandals", "sandal", "strap sandals", "slides", "slide", "sliders", "slider", "floaters", "floater", "chappals", "chappal", "chappalein", "chapal", "flip flops", "flip flop", "flip-flops", "flip-flop", "slippers", "slipper", "open-toe footwear")
addc("hoodies", "hoodies", "hoodie", "hooded sweatshirt", "hooded sweatshirts", "hooded pullover", "sweatshirt with hood", "pullover hoodie", "pullover", "pullovers", "sweatshirt", "sweatshirts", "fleece hoodie")
addc("track pants", "track pants", "track pant", "trackpants", "trackpant", "track bottoms", "track bottom", "sweatpants", "sweatpant", "sweat pants", "gym pants", "gym bottoms", "joggers", "jogger", "athleisure joggers", "lower", "lowers", "training pants")
addc("t-shirts", "t-shirts", "t-shirt", "tshirt", "tshirts", "t shirt", "t shirts", "tee", "tees", "tee shirt", "tee shirts", "tee-shirt", "tee-shirts", "polo tee", "round neck tee", "round-neck tee", "graphic tee")
addc("kurtas", "kurtas", "kurta", "kurti", "kurtis", "kurte", "kurta set", "ethnic kurta", "festive kurta")
addc("jackets", "jackets", "jacket", "outerwear", "windbreaker", "windbreakers", "bomber jacket", "bomber", "denim jacket", "puffer jacket", "coat")
addc("shirts", "shirts", "shirt", "casual shirt", "casual shirts", "button down shirt", "button-down shirt", "button down", "button-down", "button-downs", "formal shirt", "collar shirt", "kameez", "kameej", "qameez")
addc("dresses", "dresses", "dress", "frock", "frocks", "maxi dress", "midi dress", "sundress", "one piece", "one-piece", "party dress")
addc("jeans", "jeans", "jean", "denims", "denim", "denim pants", "denim jeans")
addc("backpacks", "backpacks", "backpack", "bag pack", "bagpack", "bag", "bags", "anti-theft bag", "rucksack", "rucksacks", "daypack", "daypacks", "college bag", "school bag", "laptop bag")
addc("caps", "caps", "cap", "baseball cap", "baseball caps", "hat", "hats", "snapback", "topi")
addc("headphones", "headphones", "headphone", "headset", "headsets", "wireless headset", "earphones", "earphone", "earbuds", "earbud", "buds", "tws")
addc("watches", "watches", "watch", "wristwatch", "wristwatches", "wrist watch", "wrist watches", "timepiece", "timepieces", "analog watch", "ghadi", "ghari")
addc("wallets", "wallets", "wallet", "billfold", "billfolds", "pocket wallet", "card wallet", "cardholder", "purse", "batua", "batuwa")

BRAND_SYN = {b.lower(): b for b in BRANDS}

SIZE_WORDS = {
    "2xl": "XXL", "xxxl": "XXXL", "3xl": "XXXL",
    "xs": "XS", "s": "S", "m": "M", "l": "L", "xl": "XL", "xxl": "XXL",
    "small": "S", "medium": "M", "med": "M", "large": "L",
}

SIZE_PHRASES = {
    "extra small": "XS",
    "extra-small": "XS",
    "x-small": "XS",
    "extra large": "XL",
    "extra-large": "XL",
    "x-large": "XL",
    "double xl": "XXL",
    "double extra large": "XXL",
    "xx-large": "XXL",
    "2x-large": "XXL",
    "triple xl": "XXXL",
    "2 xl": "XXL",
    "3 xl": "XXXL",
    "small size": "S",
    "medium size": "M",
    "large size": "L",
}

DEVANAGARI_MAP = {
    "काला": "kaala", "काले": "kaale", "काली": "kaali",
    "सफेद": "safed", "सफ़ेद": "safed",
    "लाल": "laal",
    "नीला": "neela", "नीले": "neele",
    "हरा": "hara", "हरे": "hare", "हरी": "hari",
    "पीला": "peela", "पीले": "peele",
    "गुलाबी": "gulabi",
    "भूरा": "bhura", "भूरे": "bhure", "भूरी": "bhuri",
    "रंग": "rang",
    "जूते": "joote", "जूता": "joota", "चप्पल": "chappal", "घड़ी": "ghadi", "टोपी": "topi", "बटुआ": "batua",
    "मेरा": "mera", "मेरी": "meri", "मेरे": "mere", "मुझे": "mujhe", "में": "mein", "साइज": "size", "साइज़": "size", "है": "hai",
    "एक": "ek", "दो": "do", "तीन": "teen", "चार": "char", "पांच": "paanch", "पाँच": "paanch", "छह": "chhe", "सात": "saat", "आठ": "aath", "नौ": "nau", "दस": "das",
    "हज़ार": "hazaar", "हजार": "hazaar", "सौ": "sau",
    "के": "ke", "अंदर": "andar", "से": "se", "कम": "kam", "तक": "tak",
    "चाहिए": "chahiye", "दिखाओ": "dikhao", "नहीं": "nahi",
}

NUMW = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    # Hindi / Hinglish numbers
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "cheh": 6, "chhah": 6, "saat": 7, "aath": 8, "ath": 8, "nau": 9,
    "das": 10, "gyarah": 11, "barah": 12, "baarah": 12, "terah": 13, "chaudah": 14,
    "pandrah": 15, "solah": 16, "satrah": 17, "sattrah": 17, "atharah": 18,
    "attharah": 18, "unnees": 19, "unnis": 19, "bees": 20, "ikkees": 21, "baees": 22,
    "pachees": 25, "pachchees": 25, "pachis": 25, "tees": 30, "paintees": 35,
    "paintis": 35, "chalees": 40, "chalis": 40, "paitalis": 45, "paintalis": 45,
    "pachaas": 50, "pachas": 50, "pachpan": 55, "saath": 60, "sath": 60,
    "sattar": 70, "pachhattar": 75, "assi": 80, "nabbe": 90,
    "dedh": 1.5, "derh": 1.5, "dhai": 2.5,
}

SCALE = {"hundred": 100, "thousand": 1000, "hazaar": 1000, "hazar": 1000, "sau": 100}
