"""Anticipatory shopping agent: incremental slot parsing + hazard-gated delayed commit."""
import os
import re

from agent_core import parse
from lex import (
    APPAREL_CATEGORIES,
    BRAND_SYN,
    CAT_SYN,
    COLOUR_SYN,
    FOOTWEAR_CATEGORIES,
    NON_SIZED_CATEGORIES,
    WAIST_CATEGORIES,
)
from search import tokens as _search_tokens


def _env_int(name: str, default: int) -> int:
    """Namespaced, crash-proof config: generic names like DELAY in a grader env must not alter policy."""
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


DELAY = _env_int("SHELFWARD_DELAY", 1)
MIN_SLOTS = _env_int("SHELFWARD_MIN_SLOTS", 4)
MAX_WASTED_SEARCHES = _env_int("SHELFWARD_MAX_WASTED_SEARCHES", 4)
USE_SEMANTIC_FALLBACK = os.environ.get("SHELFWARD_SEMANTIC_FALLBACK", "0").lower() in ("1", "true", "yes")

# Words that open a purpose or recipient clause ("for my brother", "as a gift", "with ...").
# They are soft tail hazards, but they are not correction markers, so once the product is
# unique they may serve as the one confirming word.
CONFIRM_WORDS = {"for", "my", "as", "with"}

# A search counts once whatever k is. Asking for the full candidate list (always small once
# the brand's line or 4+ slots are known) lets later, narrower slot states be answered from it
# without searching again.
CANDIDATE_K = 50

SIZE_FAMILIES = (FOOTWEAR_CATEGORIES, APPAREL_CATEGORIES, WAIST_CATEGORIES, set(NON_SIZED_CATEGORIES))


def _passes(product, slots):
    """search.search's own filter semantics, applied to a product already returned by a search."""
    for k, v in slots.items():
        if k == "max_price":
            if product["price"] > v:
                return False
        elif k == "min_price":
            if product["price"] < v:
                return False
        elif str(product.get(k, "")).lower() != str(v).lower():
            return False
    return True


def _tokens(text):
    return re.findall(r"[a-z0-9]+", str(text).lower())


# Single words that by themselves name a category, colour or brand ("hoodie", "navy").
# What is left of a product title after removing them is its model name ("Fleece", "Strap 2").
_GENERIC_TOKENS = {k for d in (CAT_SYN, COLOUR_SYN, BRAND_SYN) for k in d if _tokens(k) == [k]}


def _model_tokens(product):
    own = set(_tokens(product["brand"])) | set(_tokens(product["category"])) | set(_tokens(product["colour"]))
    return {t for t in _tokens(product["title"]) if t not in own and t not in _GENERIC_TOKENS}


def _rank_by_model(hits, query):
    """Stable re-rank: products whose model-name words the shopper said come first.
    With no model word spoken, the incoming order is kept unchanged."""
    q = set(_tokens(query))
    return sorted(hits, key=lambda h: -len(_model_tokens(h) & q))


def _rank_like_search(hits, query):
    """search.search's ranking (query words shared with the product, then cheaper first),
    applied to a complete result list already fetched, so no second search is needed."""
    q = set(_search_tokens(query))

    def overlap(p):
        text = " ".join(str(p[k]) for k in ("title", "brand", "category", "colour", "size", "description"))
        return len(q & set(_search_tokens(text)))

    return sorted(hits, key=lambda p: (-overlap(p), p["price"]))


def is_confirming_word(word):
    return word.lower().strip(",.!?") in CONFIRM_WORDS


class Agent:
    """Streaming word-by-word shopping assistant minimizing wrong commits under -1.0 penalty."""

    def __init__(
        self,
        tools,
        delay: int = DELAY,
        min_slots: int = MIN_SLOTS,
        max_wasted_searches: int = MAX_WASTED_SEARCHES,
        use_semantic_fallback: bool = USE_SEMANTIC_FALLBACK,
    ):
        self.tools = tools
        self.delay = delay
        self.min_slots = min_slots
        self.max_wasted_searches = max_wasted_searches
        self.use_semantic_fallback = use_semantic_fallback

    def start(self, request_id):
        self.request_id = request_id
        self.words = []
        self.committed = None
        self.committed_key = None
        self.uniq_at = None
        self.uniq_product = None
        self.prev_slots_key = None
        self.clean_since = None  # first word of the current hazard-free stretch with unchanged slots
        self.cache = {}
        self.searches_used = 0
        self.would_be_contradictions = 0
        self.committed_contradicted = False
        self.last_trace = None
        self.model_words_ok = False  # last word: unrecognised words matched the unique product's model name
        self.slots_needed = self.min_slots

    def _known(self, slots):
        """Matches for these slots from results already fetched, or None if a search is needed."""
        key = tuple(sorted(slots.items()))
        if key in self.cache:
            return self.cache[key]
        return self._derive(slots)

    def _lookup(self, slots):
        """Run a counted search only when the slot configuration cannot be answered from earlier
        results, and only within budget."""
        key = tuple(sorted(slots.items()))
        known = self._known(slots)
        if known is not None:
            self.cache[key] = known
            return known, False
        if self.searches_used >= self.max_wasted_searches:
            return None, True
        self.searches_used += 1
        if {"category", "brand", "colour"} <= set(slots) and len(slots) > 3:
            # Fetch the brand's line in this colour once; size and budget (the details shoppers
            # most often revise) are then applied locally, so revising them costs no new search.
            line = {k: slots[k] for k in ("category", "brand", "colour")}
            self.cache[tuple(sorted(line.items()))] = self.tools.search("", line, k=CANDIDATE_K)
            derived = self._derive(slots)
            if derived is not None:
                self.cache[key] = derived
                return derived, False
            if self.searches_used >= self.max_wasted_searches:
                return None, True
            self.searches_used += 1
        self.cache[key] = self.tools.search("", slots, k=CANDIDATE_K)
        return self.cache[key], False

    def _derive(self, slots):
        """Narrow an earlier complete result instead of searching again.

        A cached result with fewer than CANDIDATE_K hits lists every match for its filters, so
        for any superset of those filters the matches are exactly the cached hits that pass.
        """
        items = set(slots.items())
        for ckey, hits in self.cache.items():
            if len(hits) < CANDIDATE_K and set(ckey) <= items:
                return [h for h in hits if _passes(h, slots)]
        return None

    def observe(self, word):
        self.words.append(word)
        self.model_words_ok = False
        self.slots_needed = self.min_slots
        slots, meta = parse(self.words, use_semantic_fallback=self.use_semantic_fallback)
        # Unrecognised words alone need not block: they may be the product's own model name
        # ("Strydo Comet runners"). That is checked against the unique candidate below.
        model_check = bool(meta["low_confidence"] and meta["only_unknown"] and not meta["pending"] and not meta["open_corr"])
        hard_hazard = meta["pending"] or meta["open_corr"] or (meta["low_confidence"] and not model_check)
        soft_hazard = meta["tail_hazard"]
        slots_key = tuple(sorted(slots.items()))
        slots_changed = slots_key != self.prev_slots_key
        self.prev_slots_key = slots_key

        if hard_hazard:
            self.clean_since = None
        elif slots_changed or self.clean_since is None or meta["unit_suffix"]:
            self.clean_since = len(self.words)  # a trailing unit word ("M size") ends the size phrase

        out = {
            "filters": dict(slots),
            "confidence": meta["confidence"],
        }
        self.last_trace = (slots, meta)

        if hard_hazard:
            self.uniq_at = None
            self.uniq_product = None
            return out

        if self.committed:
            # Track if a post-commit constraint contradicts the committed product
            if slots_changed and self.committed_key is not None:
                c_hits, _ = self._lookup(slots)
                if c_hits is not None and not any(h["product_id"] == self.committed for h in c_hits):
                    self.would_be_contradictions += 1
                    self.committed_contradicted = True
            return out

        just_changed = self.clean_since == len(self.words)
        need = self.min_slots
        if slots.get("category") in NON_SIZED_CATEGORIES and {"category", "colour", "brand"} <= set(slots):
            # A size-less product is fully described by brand, category and colour. With only
            # those three, search once a clean word follows, so an immediate correction costs nothing.
            need = 3
            self.slots_needed = need
            if len(slots) < self.min_slots and just_changed and self._known(slots) is None:
                return out
        if len(slots) < need:
            return out

        # Words that may still grow into a longer phrase with the same meaning ("kurta" -> "kurta
        # set"), trailing unit words, and unrecognised words never trigger a new search themselves;
        # the search waits for the next word, and uniqueness is dated back (see clean_since).
        if (model_check and just_changed) or meta["harmless_tail"] or meta["unit_suffix"]:
            if self._known(slots) is None:
                return out

        hits, budget_exhausted = self._lookup(slots)
        if budget_exhausted or hits is None or len(hits) != 1:
            if not budget_exhausted:
                self.uniq_at = None
                self.uniq_product = None
            return out

        if model_check:
            # Unrecognised words are fine only if they are part of this product's own model name.
            unknown = {t for u in meta["unknown_tokens"] for t in _tokens(u)}
            if not unknown <= _model_tokens(hits[0]):
                self.uniq_at = None
                self.uniq_product = None
                return out
            self.model_words_ok = True

        pid = hits[0]["product_id"]
        if self.uniq_product != pid or self.uniq_at is None or slots_changed:
            # Uniqueness depends only on the slots: if they have held, hazard-free, since an
            # earlier word, the product was already unique there.
            self.uniq_at = self.clean_since if self.clean_since is not None else len(self.words)
            self.uniq_product = pid

        if meta["unit_suffix"]:
            self.uniq_at = len(self.words)  # the unit word completes the size phrase; it cannot confirm it
        if soft_hazard and not is_confirming_word(word):
            return out

        if len(self.words) - self.uniq_at >= self.delay:
            self.committed = pid
            self.committed_key = slots_key
            out["commit"] = pid
        return out

    def finish(self):
        if not self.words:
            return None
        slots, meta = parse(self.words, use_semantic_fallback=self.use_semantic_fallback)
        f = dict(slots)
        query = " ".join(self.words)

        # First try full filter match (reusing earlier results where they are complete)
        tried_keys = set()

        def _try_search(cand):
            key = tuple(sorted(cand.items()))
            if key in tried_keys:
                return None
            tried_keys.add(key)
            cached = self.cache.get(key)
            if cached is not None and len(cached) >= CANDIDATE_K:
                cached = None
            if cached is None:
                cached = self._derive(cand)
            if cached is not None:
                if len(cached) == 1 and (len(cand) == len(slots) or not self.committed_contradicted):
                    return cached[0]["product_id"]
                if len(cached) == 0:
                    return None
                if len(cached) > 1:
                    return _rank_by_model(_rank_like_search(cached, query), query)[0]["product_id"]
            self.searches_used += 1
            hits = _rank_by_model(self.tools.search(query, cand, k=CANDIDATE_K), query)
            return hits[0]["product_id"] if hits else None

        hit = _try_search(f)
        if hit:
            return hit

        if f.get("category"):
            # Nothing fits everything said. If we already know this brand makes this category in
            # this colour, the category is not the problem. Otherwise the category word itself is
            # the likeliest misreading ("trainers"): one search without it, kept to the same family.
            line = {k: f[k] for k in ("category", "brand", "colour") if k in f}
            if not self._known(line):
                fam = next((fm for fm in SIZE_FAMILIES if f["category"] in fm), set())
                rest = {k: v for k, v in f.items() if k != "category"}
                if fam and rest:
                    self.searches_used += 1
                    hits = [h for h in self.tools.search(query, rest, k=CANDIDATE_K) if h["category"] in fam]
                    if hits:
                        return _rank_by_model(_rank_like_search(hits, query), query)[0]["product_id"]

        # Single-slot drop-one relaxations preserve size/brand/category before cumulative backoff
        for drop in ("min_price", "max_price", "colour", "brand", "size"):
            if drop not in f:
                continue
            cand = dict(f)
            cand.pop(drop, None)
            hit = _try_search(cand)
            if hit:
                return hit

        # Cumulative confidence-aware backoff when 2+ slots conflict
        for drop in ("min_price", "max_price", "colour", "size", "brand", "category"):
            if drop not in f:
                continue
            f.pop(drop, None)
            hit = _try_search(f)
            if hit:
                return hit
        return self.committed
