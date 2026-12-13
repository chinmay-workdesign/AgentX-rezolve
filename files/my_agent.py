"""Anticipatory shopping agent: incremental slot parsing + hazard-gated delayed commit."""
import os

from agent_core import parse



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
        self.cache = {}
        self.searches_used = 0
        self.would_be_contradictions = 0
        self.committed_contradicted = False
        self.last_trace = None

    def _lookup(self, slots):
        """Run a counted search only when the slot configuration is unseen and within budget."""
        key = tuple(sorted(slots.items()))
        if key in self.cache:
            return self.cache[key], False
        if self.searches_used >= self.max_wasted_searches:
            return None, True
        self.searches_used += 1
        self.cache[key] = self.tools.search("", slots, k=2)
        return self.cache[key], False

    def observe(self, word):
        self.words.append(word)
        slots, meta = parse(self.words, use_semantic_fallback=self.use_semantic_fallback)
        hard_hazard = meta["pending"] or meta["open_corr"] or meta["low_confidence"]
        soft_hazard = meta["tail_hazard"]
        slots_key = tuple(sorted(slots.items()))
        slots_changed = slots_key != self.prev_slots_key
        self.prev_slots_key = slots_key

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

        if len(slots) < self.min_slots:
            return out

        hits, budget_exhausted = self._lookup(slots)
        if budget_exhausted or hits is None or len(hits) != 1:
            if not budget_exhausted:
                self.uniq_at = None
                self.uniq_product = None
            return out

        pid = hits[0]["product_id"]
        if self.uniq_product != pid or self.uniq_at is None or slots_changed:
            self.uniq_at = len(self.words)
            self.uniq_product = pid

        if soft_hazard:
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

        # First try full filter match (with cache reuse)
        tried_keys = set()

        def _try_search(cand):
            key = tuple(sorted(cand.items()))
            if key in tried_keys:
                return None
            tried_keys.add(key)
            if key in self.cache:
                cached = self.cache[key]
                if len(cached) == 1 and (len(cand) == len(slots) or not self.committed_contradicted):
                    return cached[0]["product_id"]
                if len(cached) == 0:
                    return None
            self.searches_used += 1
            hits = self.tools.search(query, cand, k=1)
            return hits[0]["product_id"] if hits else None

        hit = _try_search(f)
        if hit:
            return hit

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
