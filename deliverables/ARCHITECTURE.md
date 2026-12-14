# Architecture — Shelfward Anticipatory Commerce Agent

## System Pipeline

```
  Streaming Word w_t
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 1. Normalization & Tokenizer (files/agent_core.py:_preprocess)          │
│    • Strip emojis, possessives ('s), outer punct, trailing '/-'         │
│    • Map Devanagari digits/terms; flag standalone punctuation pauses    │
│    • Expand glued/hyphenated sizes (UK10, 9uk, size:8uk, w-28, M-size)  │
└─────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 2. Incremental Parser (files/agent_core.py:parse + files/lex.py)        │
│    • Slot clearing ('any/no <slot>'), false-positive marker guards      │
│    • Budget 'cap' disambiguation vs headwear 'caps'                     │
│    • Longest-first phrases (L=4..1): category, colour, brand, size      │
│    • English + Hindi number grammar (ek teen ≠ 4; sawa/paune/saadhe)    │
│    • min_price & range ('2000-2500', 'between X and Y', 'above 3000')   │
│    • Conservative difflib fuzzy match + non-sized category size drop    │
│    • Hazard gates: pending, open_corr, tail_hazard, ambiguous, unknown  │
└─────────────────────────────────────────────────────────────────────────┘
         │  (slots_t, meta_t)
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 3. Budgeted, Cached Remote Search (files/my_agent.py)                   │
│    • Always emits {"filters": dict(slots_t), "confidence": conf_t}      │
│    • Hard reset (uniq_at = None) on pending / open_corr / low_conf      │
│    • Reset uniq_at if slots_t changed; skip search if len(slots) < 4    │
│    • Counted tools.search("", slots, k=50), capped by the search budget │
│      (max_wasted_searches); narrower filter sets answered locally       │
└─────────────────────────────────────────────────────────────────────────┘
         │  if len(hits) == 1 (pid)
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 4. Hazard-Gated Delayed Commit Policy                                   │
│    • Hold (soft) if tail_hazard (e.g. "I", "my", "for", "as", "or")     │
│    • Commit {"commit": pid} iff (t - uniq_at >= DELAY=1)                │
│    • Track post-commit contradictions via counted lookup                │
└─────────────────────────────────────────────────────────────────────────┘
         │  End of utterance
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 5. Confidence-Aware Final Verification — finish()                       │
│    • Empty words -> return None (no state leakage)                      │
│    • Reuse cached 1-hit lookup (0 extra searches); skip cached 0-hits   │
│    • Else keyword-ranked tools.search with min_price -> max_price ->    │
│      size -> brand -> colour -> category backoff                        │
└─────────────────────────────────────────────────────────────────────────┘
```

## Why Wrong Commits Are Avoided

Under `evaluate.py`, a single wrong commit incurs **-1.0** (`2.5x` the `+0.4` reward of a correct final answer). Across `240` `dev.jsonl` requests reaching uniqueness before the end at `DELAY=0`, `14` suffer a trailing correction (`P = 0.058`, 95% Wilson CI `0.035..0.096`), threatening negative expected value under unseen shifts.

1. **Pending & Boundary Protection (`pending`)**: Holds on incomplete numbers (`< 100`, `"four thousand"`), currency prefixes (`"Rs."`, `"₹"`), partial multi-word phrases, and standalone punctuation pauses (`"—"`, `","`).
2. **Correction-Aware Tracking (`open_corr`)**: Opens a correction window on markers (`oops`, `sorry`, `wait`, `actually`, `no`, `matlab`, `my bad`) while filtering false positives (`"can't wait"`, `"make sure"`, `"no brand preference"`).
3. **Ambiguity & Unknown-Token Abstention (`low_confidence`)**: Explicit alternatives (`"black or navy"`, `"7 or 8"`) and unknown attribute words block early commits rather than guessing.
4. **Soft Tail-Hazard Hold (`tail_hazard`) + `DELAY=1, MIN_SLOTS=4`**: Catches two-word trailing intros (`"I mean"`, `"my bad"`, `"or rather"`) and stabilizes uniqueness for 1 extra word, yielding **`0` wrong commits** across `dev.jsonl` (`300`), `heldout_synth` (`350`), `heldout_llm_tune` (`200`), and `mutation` (`600`), and **`0.945` accuracy (`36.18` score)** on the untouched `200`-request hidden proxy.
