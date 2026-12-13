# Shelfward Round 2 — Incremental Belief & Commit State Machine

## 1. Per-Request State Transition Diagram

```
  start(request_id)
        │  [reset words, cache, committed=None, uniq_at=None, committed_contradicted=False]
        ▼
  ┌───────────┐   word arrives -> parse(words)
  │ LISTENING │◄──────────────────────────────────────────────┐
  └─────┬─────┘                                               │
        │                                                     │
        ├──► hard_hazard == True                              │
        │    (pending | open_corr | low_confidence)           │
        │    └─► Reset uniq_at=None, uniq_product=None ───────┤
        │                                                     │
        ├──► len(slots) < MIN_SLOTS (4)                       │
        │    └─► Hold search (save budget) ───────────────────┤
        │                                                     │
        └──► _lookup(slots) via cache or tools.search(k=2)    │
               ├──► budget_exhausted or len(hits) != 1        │
               │      └─► Reset uniq_at=None if len != 1 ─────┤
               │                                              │
               └──► len(hits) == 1 (pid)                      │
                      │                                       │
                      ▼                                       │
              ┌───────────────┐  t - uniq_at < DELAY (1)      │
              │ UNIQUE_HOLD   │  OR tail_hazard == True ──────┘
              └───────┬───────┘
                      │ all 7 safety gates pass
                      ▼
              ┌───────────────┐  later slots_changed?
              │   COMMITTED   │──► check _lookup(slots):
              └───────┬───────┘    if committed not in hits:
                      │            committed_contradicted = True
                      ▼
                 finish()
                      │  re-parse full words; relax if 0 hits:
                      │  (None -> min_price -> max_price -> size
                      │   -> brand -> colour -> category)
                      ▼
              ┌───────────────┐
              │ FINAL_ANSWER  │
              └───────────────┘
```

## 2. Token-Step Decision Flow (`parse()` -> `observe()`)
1. **Normalize (`_preprocess`)**: Strip emojis/outer punctuation, transliterate Devanagari tokens (`DEVANAGARI_MAP`), split glued/parenthesized size & waist specs (`9uk`, `UK10`, `W32`, `28-inch`, `size:M`, `(m)`).
2. **Belief Update**: Apply restart cues (`start over`), slot clearing (`skip/drop/any/no <slot>`), negation retraction (`not <value>` when already in `slots`), correction markers (`MARKERS` minus idioms), interrupted compound colour guard (`navy ... blue` / `olive ... green`), multi/single phrases, number-expression grammar, fuzzy lookup, and unknown/contradiction checks.
3. **Commit Gatekeeper (All 7 Must Pass)**:
   1. `not meta["pending"]` (no dangling phrase prefix, unit keyword, or `<100` number)
   2. `not meta["open_corr"]` (correction marker has already received its replacement)
   3. `not meta["low_confidence"]` (no `unknown_tokens`, `"or"` ambiguity, or `min_price > max_price`)
   4. `len(slots) >= min_slots`
   5. `_lookup(slots)` returns `len(hits) == 1`
   6. `not meta["tail_hazard"]` (current token is not a likely clause continuation/correction lead-in)
   7. `len(self.words) - self.uniq_at >= delay` (candidate remained unique across `DELAY` clean steps)
4. **Post-Commit & End Verification**: If already committed and later slots arrive (`slots_changed`), `_lookup(slots)` revalidates against the catalogue and records contradictions (`would_be_contradictions`, `committed_contradicted`), while `finish()` re-parses the full sequence from scratch with hierarchical constraint backoff.
