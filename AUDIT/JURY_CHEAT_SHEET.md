# Jury Live-Test Cheat Sheet (15 Tricky Requests)

All 15 requests were verified directly through the Shelfward UI backend (`POST /api/simulate` + `POST /api/funnel` with `DELAY=1, MIN_SLOTS=4, max_wasted_searches=4`).

| # | Category | Input Prompt | Expected UI / Agent Behaviour | Verified Output |
|---|---|---|---|---|
| 1 | Early commit | `hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it` | Commits early before `"you have it"` with pine stamp | `P0086` @ word `15/18` (`3` words early), `1` search |
| 2 | Trailing correction (`I mean`) | `hi, I want Kudova slides in black, budget eight hundred, size 8, I mean size 7 for my brother` | Holds on `"8,"` and `"I"`, catches `"mean"`, flips `size` `8 → 7` | `P0207` @ `19/19`, `0` wrong commits, `2` searches |
| 3 | Mid-request correction | `show me maroon size M, oops, XS Tanaro kurta max 1500 for a wedding` | `M` struck through at `oops,`, replaced by `XS`, commits early | `P0553` @ `13/14` (`1` word early), `1` search |
| 4 | Keyword-less size edit | `olive size eight actually six slides from Urbanyx budget 800 for a wedding` | `eight` replaced by `six` (`size=6`) without repeating `"size"` | `P0171` @ `12/13` (`1` word early), `2` searches |
| 5 | Hinglish brand edit (`matlab`) | `ek Tanaro casual shirt 2XL below 2000 in navy sorry, matlab only Loomsy chahiye please` | `Tanaro` struck through, `Loomsy` replaces at `matlab` | `P0366` @ `14/15` (`1` word early), `1` search |
| 6 | Late constraint | `I need floaters in olive, budget one thousand, size 9 UK. and from Strydo please` | Waits safely until `Strydo` resolves uniqueness, `0` wrong commits | `P0203` @ `15/15`, `2` searches |
| 7 | Ambiguous `"or"` colour | `Loomsy black or navy sneakers size 7 under 4500 for travel` | Sets `"Not sure about a word, so not guessing"` (`low_confidence`), blocks commit | `commit=None`, `finish=P0086`, `1` search |
| 8 | Ambiguous `"or"` size | `Loomsy navy sneakers size 7 or 8 under 4500 please` | Ambiguity gate blocks early commit (`low_confidence=True`) | `commit=None`, `finish=P0087`, `2` searches |
| 9 | Unknown colour abstention | `show me Pacevo purple sneakers size 9 under 4000 please` | `"purple"` flagged unknown, blocks early commit, safe fallback at end | `commit=None`, `finish=P0138`, `1` search |
| 10 | Hinglish budget (`satrah sau`) | `mujhe grey Zentrail joggers satrah sau ke andar size M chahiye please` | `satrah sau` → `under ₹1700`, `joggers` → `track pants` | `P0847` @ `11/12` (`1` word early), `2` searches |
| 11 | Hinglish fraction (`sawa hazaar`) | `ek Audora black cap sawa hazaar ke andar chahiye please` | `sawa hazaar` → `under ₹1250` (not `250`), safe fallback when 0 exact hits | `commit=None`, `finish=P0962`, `3` searches |
| 12 | Sentence-boundary number trap | `black running sneakers up to four thousand five hundred. one more thing, size 8 UK need it this week` | Stops at `"hundred."` (`4500`, NOT `4501`), picks up late `size 8` | `P0062` @ `18/19` (`1` word early), `1` search |
| 13 | Typo + glued size | `show me black Strydoo runners UK10 under 6000 please` | Fuzzy `Strydoo` → `Strydo`, `UK10` → `size=10` | `commit=None`, `finish=P0061`, `5` searches |
| 14 | Budget `"cap"` trap | `pitch black lower size: extra large Rs. 750 cap for morning workouts` | `"Rs. 750 cap"` treated as budget ceiling, keeps `category=track pants` | `P0838` @ `11/12` (`1` word early), `1` search |
| 15 | Non-sized adjective | `small black Carrafel backpack under 2000 for college` | Drops `"small"` (`size`) for non-sized `backpacks` so search stays non-empty | `commit=None`, `finish=P0892`, `2` searches |
