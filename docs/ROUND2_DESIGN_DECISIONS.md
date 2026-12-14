# Shelfward Round 2 — Engineering Design Decisions

## 1. Why Deterministic Standard-Library Core vs Default LLM / Embedding Calls
- **Decision**: Keep `use_semantic_fallback=False` by default and run core parsing in pure Python standard library (`lex.py`, `agent_core.py`, `my_agent.py`).
- **Evidence**: Enabling the embedding fallback during our audit dropped tuning accuracy from `0.985` to `0.970` (`40.51 -> 39.85`) and increased per-word latency `4.5x` (`0.29 -> 1.33 ms/word`) because descriptive adjectives (`casual`, `festive`, `anti-theft`) occasionally mapped to spurious catalogue labels, triggering false slot filters and extra searches. Pure stdlib runs in `< 0.25 ms/word` at `$0` inference cost with reproducible deterministic behavior.

## 2. Why `DELAY=1, MIN_SLOTS=4` Hazard Policy
- **Decision**: Require all hard hazard gates (`pending`, `open_corr`, `low_confidence`) to clear, `len(slots) >= 4`, unique search confirmation (`k=50` -> `len(hits) == 1`, with narrower filter sets answered locally from an earlier complete list), `not tail_hazard` (a purpose word such as `for` cannot change the product and still confirms it), AND stability for `DELAY = 1` additional clean word.
- **Why**: Across `240` early-unique prefixes on `dev.jsonl` at `DELAY=0`, `14` still had a trailing correction pending (`P(trailing_corr | unique) = 5.8%`, 95% Wilson CI `3.5%..9.6%`). Because a wrong commit loses `-1.0` against `+0.4` accuracy + `<= +0.15` earliness gain, any failure probability above ~13% loses expected score, and a 1-word lookahead stability window drops wrong commits from `14` -> `0` on `dev`, `heldout_synth`, `heldout_llm_tune`, `mutation`, `round2_dev`, and `round2_val`.

## 3. Why Epistemic Abstention on Unknown Tokens and `"or"` Alternatives
- **Decision**: Collect unknown >=3-char alphabetic tokens outside `KNOWN_FILLERS` into `unknown_tokens`, and mark `"X or Y"` same-slot alternatives as `ambiguous=True`; both raise `low_confidence=True`, resetting `uniq_at` and blocking early commits.
- **Why**: An unknown token may be an unseen brand, attribute, or synonym; guessing early risks `-1.0`, whereas waiting until `finish()` uses keyword overlap (`query`) across the full utterance safely.

## 4. Why Filler-Interrupted Compound Colours Without Blind Merging
- **Decision**: Track `(index, "navy"|"olive")` in `compound_col`; suppress trailing `"blue"`/`"green"` within `<= 4` tokens only when no correction marker, negation, or clause punctuation intervened.
- **Why**: Mutations inserting `"pls"`, `"maybe"`, or `"uh"` inside `"navy blue"` / `"olive green"` caused `3` misses on `mutation:filler_insert` and `11+` misses on Round 2 validation, whereas `"olive, actually green"` still respects punctuation/marker overrides cleanly.

## 5. Why Distinguish `"start over"` From `"scratch that"`
- **Decision**: Reset full slot memory only on whole-request abandon cues (`"start over"`, `"scratch everything"`), while treating `"scratch that"` as a single-slot correction marker.
- **Why**: Regression testing on `heldout_synth` proved `"need Pacevo joggers double XL scratch that, small slate grey"` expects prior unmentioned attributes (`Pacevo`, `track pants`) to persist; conflating `"scratch that"` with full session reset caused `8` filter regressions (`2` final SKU failures).

## 6. Why Length-Indexed Buckets + Multiset Pre-Filter in `_fuzzy_lookup`
- **Decision**: Pre-bucket `_FUZZY_KEYS` by length and reject candidates whose character-multiset Dice upper bound falls below `min_ratio` before calling `SequenceMatcher`.
- **Why**: Preserves exact mathematical equivalence with full `SequenceMatcher` scanning while cutting full `pytest` runtime roughly in half (`~14.8s -> ~7.5s`) and bounding `O(len)` work on noisy conversational tokens.

## 7. Why Strict Read-Only Separation in `demo/explain.py` & `demo/traced_agent.py`
- **Decision**: Keep all visualization trace structures, number trees, and catalogue dot layouts outside `files/`.
- **Why**: Guarantees `evaluate.py` executes the exact untouched submission code with zero serialization or instrumentation overhead during official scoring.
