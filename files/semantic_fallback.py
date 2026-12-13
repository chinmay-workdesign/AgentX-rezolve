"""Optional cached semantic/embedding fallback for out-of-lexicon tokens (OFF by default).

Enabled only when SHELFWARD_SEMANTIC_FALLBACK=1 or Agent(..., use_semantic_fallback=True).
Priority chain:
  1. Cached result in memory / semantic_cache.json (O(1) lookup).
  2. Local fastembed ONNX embedding (BAAI/bge-small-en-v1.5, local_files_only=True) if the
     model is already cached on disk (never downloads at runtime).
  3. Optional remote Gemini mapping, ONLY when SHELFWARD_ALLOW_REMOTE_LLM=1 is set explicitly
     in addition to GEMINI_API_KEY / GOOGLE_API_KEY (a key alone never triggers network calls).
  4. Zero-dependency character n-gram + catalogue-prototype TF-IDF cosine matcher built
     from catalogue.csv category/colour vocabularies and synonym clusters (always available offline).

The on-disk cache is written atomically under a lock and capped at MAX_CACHE_ENTRIES.
"""
from collections import Counter
import json
import math
import os
from pathlib import Path
import tempfile
import threading
from typing import Dict, Optional, Tuple
import warnings

from lex import CATEGORIES, CAT_SYN, COLOURS, COLOUR_SYN

DEFAULT_CACHE_PATH = Path(__file__).with_name("semantic_cache.json")
MAX_CACHE_ENTRIES = 5000


def _char_ngrams(text: str) -> Counter:
    s = f"^{text.lower().strip()}$"
    counts = Counter()
    for n in (3, 4):
        for i in range(max(0, len(s) - n + 1)):
            counts[s[i : i + n]] += 1.0
    return counts


def _cosine_sparse(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values())) or 1.0
    nb = math.sqrt(sum(v * v for v in b.values())) or 1.0
    dot = sum(v * b[k] for k, v in a.items() if k in b)
    return dot / (na * nb)


class SemanticMapper:
    """Cached fallback mapping unknown attribute tokens to catalogue categories or colours."""

    def __init__(
        self,
        cache_path: Optional[Path] = DEFAULT_CACHE_PATH,
        min_ngram_score: float = 0.35,
        min_embed_score: float = 0.70,
        min_margin: float = 0.04,
    ):
        self.cache_path = cache_path
        self.min_ngram_score = min_ngram_score
        self.min_embed_score = min_embed_score
        self.min_margin = min_margin
        self._cache: Dict[str, Optional[Tuple[str, str, float]]] = {}
        self._embedder = None
        self._embed_checked = False
        self._targets_dense = None
        self._prototypes_sparse = self._build_sparse_prototypes()
        self._lock = threading.Lock()

        if cache_path and cache_path.exists():
            try:
                raw = json.loads(cache_path.read_text(encoding="utf-8"))
                for k, v in raw.items():
                    self._cache[k] = tuple(v) if v is not None else None
            except Exception as exc:
                warnings.warn(f"Failed to load semantic cache {cache_path}: {exc}", RuntimeWarning)
                self._cache = {}

    @staticmethod
    def _build_sparse_prototypes():
        """Build character n-gram prototypes from canonical labels + known synonyms."""
        grouped = {}
        for syn, cat in CAT_SYN.items():
            grouped.setdefault(("category", cat), []).append(syn)
        for syn, col in COLOUR_SYN.items():
            grouped.setdefault(("colour", col), []).append(syn)
        protos = []
        for (slot, val), words in grouped.items():
            vec = Counter()
            for w in words:
                for tok in w.split():
                    for g, cnt in _char_ngrams(tok).items():
                        vec[g] += cnt
            protos.append((slot, val, vec))
        return protos

    def _ensure_dense(self) -> bool:
        if self._embed_checked:
            return bool(self._targets_dense)
        self._embed_checked = True
        try:
            from fastembed import TextEmbedding

            self._embedder = TextEmbedding("BAAI/bge-small-en-v1.5", local_files_only=True)
            labels = list(CATEGORIES) + list(COLOURS)
            meta = [("category", c) for c in CATEGORIES] + [("colour", col) for col in COLOURS]
            vecs = list(self._embedder.embed(labels))
            self._targets_dense = [(s, v, self._norm_dense(vec)) for (s, v), vec in zip(meta, vecs)]
            return True
        except Exception:
            self._targets_dense = []
            return False

    @staticmethod
    def _norm_dense(vec):
        norm = math.sqrt(sum(float(x) * float(x) for x in vec)) or 1.0
        return [float(x) / norm for x in vec]

    def _map_via_gemini(self, token: str) -> Optional[Tuple[str, str, float]]:
        if os.environ.get("SHELFWARD_ALLOW_REMOTE_LLM", "0").lower() not in ("1", "true", "yes"):
            return None
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            return None
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            prompt = (
                f"Map the shopping word '{token}' to ONE category in {CATEGORIES} "
                f"or ONE colour in {COLOURS}, or reply NONE. Output JSON: {{\"slot\":..., \"value\":...}}"
            )
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            data = json.loads(resp.text.strip().strip("`").lstrip("json"))
            slot, val = data.get("slot"), data.get("value")
            if (slot == "category" and val in CATEGORIES) or (slot == "colour" and val in COLOURS):
                return (slot, val, 0.90)
        except Exception:
            pass
        return None

    def map_token(self, token: str) -> Optional[Tuple[str, str, float]]:
        """Return (slot, canonical_value, score) or None if below threshold/ambiguous."""
        key = token.strip().lower()
        if not key or len(key) < 4 or not key.isalpha():
            return None
        with self._lock:
            if key in self._cache:
                return self._cache[key]

        result = None
        if self._ensure_dense():
            qvec = self._norm_dense(next(self._embedder.embed([key])))
            scored = []
            for slot, val, tvec in self._targets_dense:
                sim = sum(a * b for a, b in zip(qvec, tvec))
                scored.append((sim, slot, val))
            scored.sort(reverse=True)
            best_sim, best_slot, best_val = scored[0]
            second_sim = scored[1][0] if len(scored) > 1 else 0.0
            if best_sim >= self.min_embed_score and (best_sim - second_sim) >= self.min_margin:
                result = (best_slot, best_val, round(best_sim, 4))

        if result is None:
            result = self._map_via_gemini(key)

        if result is None:
            q_ng = _char_ngrams(key)
            scored = []
            for slot, val, pvec in self._prototypes_sparse:
                sim = _cosine_sparse(q_ng, pvec)
                scored.append((sim, slot, val))
            scored.sort(reverse=True)
            best_sim, best_slot, best_val = scored[0]
            second_sim = scored[1][0] if len(scored) > 1 else 0.0
            if best_sim >= self.min_ngram_score and (best_sim - second_sim) >= self.min_margin:
                result = (best_slot, best_val, round(best_sim, 4))

        with self._lock:
            if len(self._cache) >= MAX_CACHE_ENTRIES:
                return result  # bounded: never grow memory/disk without limit from untrusted tokens
            self._cache[key] = result
            if self.cache_path is not None:
                self._persist_locked()
        return result

    def _persist_locked(self) -> None:
        """Atomic write (temp file + os.replace) so concurrent callers never leave a torn JSON file."""
        try:
            serial = {k: list(v) if v is not None else None for k, v in self._cache.items()}
            fd, tmp = tempfile.mkstemp(prefix=".semantic_cache.", suffix=".tmp", dir=str(self.cache_path.parent))
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(serial, fh, ensure_ascii=False, indent=2)
                os.replace(tmp, self.cache_path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        except Exception as exc:
            warnings.warn(f"Failed to persist semantic cache {self.cache_path}: {exc}", RuntimeWarning)


_SHARED_MAPPER: Optional[SemanticMapper] = None
_SHARED_LOCK = threading.Lock()


def get_semantic_mapper() -> SemanticMapper:
    global _SHARED_MAPPER
    with _SHARED_LOCK:
        if _SHARED_MAPPER is None:
            _SHARED_MAPPER = SemanticMapper()
    return _SHARED_MAPPER
