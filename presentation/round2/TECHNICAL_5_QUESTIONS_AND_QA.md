# Shelfward — 5-Minute Jury Q&A & Deep Technical Defense

## Five Difficult Technical Questions & Defensible Answers

### Q1: Why re-parse the prefix from token `0..t` on every `observe()` instead of maintaining a pure finite-state delta per single word?
- **Answer**: Requests average `13.3` words (`P95 < 25`). Re-parsing a short prefix enables cross-token disambiguation (multi-word brand/category lookup like `"Kesar Loom"` or `"sweatshirt with hood"`, interrupted `"navy ... blue"`, scale multipliers like `"forty five hundred"`, `"not <val>"`, `"start over"`, and cross-domain size pruning once the category finally arrives at the end) without fragile patch-up state rollback bugs. Measured cost is **`0.46 ms` mean (`0.94 ms` P95)** per non-search word (`36.6 ms` total even for a 101-token stress sentence).

### Q2: Why `DELAY = 1` and `MIN_SLOTS = 4`? Isn't waiting 1 word hurting earliness?
- **Answer**: By asymmetric expected-value math. Correct accuracy gives `+0.40`, remaining earliness gives at most `~0.16 * 0.60 = +0.10` marginal upside, while a wrong commit deducts `-1.00` (`> 2x` full request value). Thus the break-even tolerance for trailing hazard probability `p` when committing 1 word early is `< 4%`. On `dev.jsonl`, `DELAY = 0` causes `16` wrong commits and scores 42.8, whereas `DELAY = 1` + hazard words (`maybe`, `or`, `sorry`, `skip`, etc.) drives `dev` to **0 wrong commits** and **44.33** score. Purpose words that cannot change the product (`for`, `my`, `as`, `with`) count as the confirming word, so the wait costs as little earliness as possible.

### Q3: How do you guarantee `agent` doesn't leak `catalogue.csv` or `dev.jsonl` at runtime to "cheat" uniqueness?
- **Answer**: `catalogue.csv` is read once at module import (`files/lex.py`) strictly to populate vocabulary sets (`CATEGORIES`, `COLOURS`, `BRANDS`, `SIZES`, `CATEGORY_VALID_SIZES`) — never SKU tuples, prices, or row counts. At inference time (`my_agent.py`), every uniqueness/candidate check goes strictly through `self.tools.search(filters, k=50)` (results are cached and later narrowed locally) so every lookup is counted toward `wasted_searches`. Verified by `test_no_runtime_catalogue_or_dataset_reads` and `test_agent_isolation_files_never_imports_demo`.

### Q4: Doesn't fuzzy matching cause false positives on conversational words or close brand names?
- **Answer**: Three safeguards prevent false matches:
  1. Never fuzz tokens `< 4` chars, non-alpha tokens, fillers, numbers, scales, or correction markers.
  2. Strict length-adaptive ratio (`>= 0.88` for length 4–5, `>= 0.80` for 6+) accelerated via a character-multiset upper bound (`_FUZZY_BY_LEN`).
  3. **Disambiguation margin >= `0.06`** between top distinct target `(slot, val)` candidates — if two targets tie closely, fuzzy abstains rather than guessing (`test_fuzzy_safety_rejects_false_matches`).

### Q5: How does your system behave under distribution shift if completely unseen synonyms arrive in production?
- **Answer**: Verified cleanly across **3 untouched / unseen splits**: `heldout_synth` (**1.000** acc / **44.96**), `round2_hidden` (**1.000** acc / **40.96**, `N=240`), and `heldout_llm_untouched` (**0.980** acc / **39.74**, `N=200`). When an unknown attribute token (`zorbax`) arrives, Shelfward flags `low_confidence = True` to **block unsafe early commits** (unless the word is part of the single matching product's own model name) while falling back cleanly in `finish()` via progressive constraint relaxation + cached empty-result skipping. Optional `--semantic` embedding fallback (`files/semantic_fallback.py`) handles unseen synonyms offline-cached when enabled.

---

## Honest Known Failure Cases (Always Explain Openly)

1. **`r2-hidden-0133` (`round2_hidden` untouched split, 1 wrong commit out of 240)**:
   - Input: `"show me Kesar Loom maroon kurti extra small below 2599 rupees, sorry actually peela"`.
   - What happened: Once `"2599"` closed all 5 slots with 1 hit, token 11 (`"rupees,"`) acted as a completed price unit rather than a hazard word, so causal `DELAY=1` committed `P0595` (the maroon kurti) **one token before** `", sorry"` arrived. `finish()` subsequently updated `colour="yellow"` and returned the gold SKU `P0585` (`correct=True`, net score `-0.62`). Without future lookahead past `"rupees,"`, eliminating this edge requires `DELAY >= 2`, trading away ~3+ points of earliness across valid requests.
2. **Completely Unseen Fashion/Colour Slang (`heldout_llm_untouched`, `"cognac"` -> 2 misses)**:
   - Without `--semantic` embedding mapping enabled, out-of-vocab words whose edit distance exceeds `0.80` (`"cognac"` vs `"brown"`) trigger `unknown_token` abstention, protecting safety (`0` wrong commits on those cases) while losing exact filter precision on the missed slot.
3. **Literal Synonym Mismatch on `"trainers"` (`heldout_llm_untouched`, 3 misses)**:
   - `"trainers"` maps to `sneakers` in `CAT_SYN`, whereas some external authors expected `running shoes` depending on brand (`Tempo`, `Strydo`).
