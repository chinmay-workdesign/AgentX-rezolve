# Architecture Map (`AUDIT/ARCHITECTURE_MAP.md`)

## 1. End-to-End Evaluation Data Flow (`evaluate.py` -> `files/my_agent.py`)

```
dev.jsonl / hidden.jsonl
  └─ evaluate.run(): per request req
       ├─ tools.searches = 0
       ├─ agent.start(req["id"])
       └─ for t, word in enumerate(req["words"], 1):
            └─ agent.observe(word)  ──────────────────────────────────────────┐
                 │                                                            │
                 ▼                                                            │
      [1] Tokenization (agent_core._preprocess)                               │
          • Strip outer PUNCT (',.;:!?()"\'') + trailing '/-'                 │
          • Track sentence-ending ('.','!','?') and comma boundaries          │
          • Expand inline slot syntax: ^(size|uk|waist)[:=-]([a-z0-9]+)$      │
                 │                                                            │
                 ▼                                                            │
      [2] Incremental Prefix Parser (agent_core.parse)                        │
          • Markers (MARKERS - {'make sure'}) -> marker_idx                   │
          • Slot clearing ('any/no <slot>')                                   │
          • Longest-first multi-word phrases (L=4..2): CAT_SYN, COLOUR_SYN,   │
            BRAND_SYN, SIZE_PHRASES                                           │
          • Single-word category, brand (+2-word fuzzy 'Kesar Loom'), colour  │
          • Size: W28-36, 'size/uk/waist/numero' prefixes, modifiers, S/M/L   │
          • Price/Size numbers: PRICE_RANGE_RE, NUMRE, English+Hindi grammar  │
          • Conservative difflib fuzzy match (len>=4, margin>=0.06)           │
          • Unknown-token gate (+ optional OFF-by-default SemanticMapper)     │
          • Flags: pending, open_corr, tail_hazard, low_confidence, confidence│
                 │                                                            │
                 ▼                                                            │
      [3] Slot State & Search Budget Gate (my_agent.Agent.observe)            │
          • Always returns {"filters": dict(slots), "confidence": float}      │
          • Hard reset (uniq_at=None, uniq_product=None) if hard_hazard:      │
            pending or open_corr or low_confidence                            │
          • Skip search if committed or len(slots) < MIN_SLOTS (4)            │
          • _lookup(slots): check self.cache[key] or narrow an earlier        │
            complete result locally; else if searches_used <                  │
            max_wasted_searches (4), call tools.search("", slots, k=50)       │
            -> increments tools.searches and caches result                    │
                 │                                                            │
                 ▼                                                            │
      [4] Commit Policy (my_agent.Agent.observe)                              │
          • Require len(hits) == 1 (pid)                                      │
          • Reset uniq_at = t if pid changed or slots_key changed             │
          • Hold (do not commit) if soft_hazard (tail_hazard)                 │
          • Commit {"commit": pid} iff (t - uniq_at >= DELAY (1))             │
                 │                                                            │
                 ▼                                                            │
      [5] Final Verification (my_agent.Agent.finish)                          │
          • Re-parse full self.words                                          │
          • Relax drop in (None, 'max_price', 'size', 'brand', 'colour',      │
            'category'): reuse cache if len==1 (0 search), skip if len==0,    │
            else call tools.search(query, f, k=1)                             │
          • Evaluate uses: final = agent.finish() or last_commit              │
```

## 2. Module Responsibilities & Runtime Isolation Boundaries

| Module | Reads `catalogue.csv`? | Role |
|---|---|---|
| `files/evaluate.py` | Via `search.py` inside `Tools.search()` | Official harness, `Tools` counter, scoring formula |
| `files/search.py` | Yes (builds `_index()`) | Exact filter matching + keyword overlap tie-break (`price` asc) |
| `files/lex.py` | **Import time only** (`del _CAT` after extracting `CATEGORIES`, `BRANDS`, `COLOURS`, `SIZES`) | Static vocabulary sets + curated English/Hindi synonym & number tables |
| `files/agent_core.py` | **No** | Pure stateless prefix parser `parse(words)` returning `(slots, meta)` |
| `files/semantic_fallback.py` | **No** (uses `CATEGORIES`/`COLOURS` strings only) | Optional cached fallback (`SHELFWARD_SEMANTIC_FALLBACK=1`, OFF by default) |
| `files/my_agent.py` | **No** (`tools.search` only) | Stateful streaming agent (`Agent`), caching, budget cap, commit policy |
| `demo/app.py` | Visualization endpoints only (`POST /api/funnel`, display lookup after `finish()`) | FastAPI backend invoking the exact same `files/my_agent.Agent` in `POST /api/simulate` |

## 3. UI Backend Parity (`demo/app.py` vs `evaluate.py`)
- `POST /api/simulate` instantiates `evaluate.Tools()` and `my_agent.Agent(tools, delay=..., min_slots=..., max_wasted_searches=..., use_semantic_fallback=...)`, calls `agent.start("demo-live")`, loops `agent.observe(word)` word-by-word, and ends with `agent.finish()`.
- `POST /api/funnel` and `GET /api/benchmark` are read-only UI visualization endpoints that never run inside `Agent`.
