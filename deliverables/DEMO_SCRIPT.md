# 3-Minute Demo Video Script — Shelfward (AgentX Challenge 1)

**Pre-recording setup**:
1. Terminal 1: `python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000`
2. Browser at `http://127.0.0.1:8000` (`1440×900`) showing the Shelfward editorial UI.
3. Terminal 2 ready in `files/` to run `evaluate.py` and `pytest`.

---

## 0:00 – 0:25 | The Problem & Asymmetric Risk (25 s)
- **Visual**: Show Shelfward empty shelf state (`"It's already walking to the shelf."`) or `evaluate.py` scoring weights.
- **Voiceover**:
  *"In voice and live-typing shopping, requests arrive one word at a time. Waiting until the end wastes latency, yet committing too early is dangerous: under Challenge 1's scoring metric, a single wrong commit incurs a `-1.0` penalty—2.5 times the `+0.4` reward for a correct answer. Shelfward streams requests incrementally, tracks filters and hazards in real time, and commits early only when the prediction is safe."*

## 0:25 – 1:55 | Live Streaming Demo: Early Commit, Correction, Late Constraint & Hinglish (90 s)
- **0:25 – 0:50 — Early Commit (`Early commit` preset)**:
  - Click **Early commit** (`"hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it"`).
  - Point out the coloured slot underlines (`Loomsy`, `navy`, `sneakers`, `hundred,`, `7`), the candidate funnel narrowing from `1074 → 1`, and the green stamp on **`if`**: **`COMMITTED · 3 words early`** (`P0086`, `1` search) before `"you have it"` finishes.
- **0:50 – 1:25 — Trailing Correction Safety (`Correction` preset)**:
  - Click **Correction** (`"hi, I want Kudova slides in black, budget eight hundred, size 8, I mean size 7 for my brother"`).
  - Highlight the saffron dotted holds on `"8,"` and `"I"`, the status pill switching to **`Waiting: possible correction`** at `"mean"`, `"8,"` getting struck through in plum when `"7"` arrives, and safe commitment at `P0207` (`19/19`, **0 wrong commits**).
  - Hover over dots `#14 ("mean")` and `#16 ("7")` on the **Decision timeline** to show word-level delta inspection.
- **1:25 – 1:55 — Hindi–English, Ambiguity & Tuning Drawer (`Hindi-English हिंदी` preset + `Tune`)**:
  - Click **Hindi-English हिंदी** (`"mujhe grey Zentrail joggers satrah sau ke andar size M chahiye please"`): `satrah sau` parses to `under ₹1700` and commits **`1 word early`** (`P0847`).
  - Optionally type `"Loomsy black or navy sneakers size 7 under 4500"` to show the UI holding (`"Not sure about a word, so not guessing"`) rather than committing prematurely, and open **Tune** to show the `max_wasted_searches` and `Commit delay` sliders.

## 1:55 – 2:35 | Benchmark Results & Unbiased Held-Out Verification (40 s)
- **Visual**: Click **Benchmark** tab in the UI, or switch to Terminal 2 and run `bash scripts/check_all.sh` / `python evaluate.py --agent my_agent.py --log results/dev_log.jsonl`.
- **Voiceover**:
  *"On the 300-request development set, Shelfward achieves `1.000` accuracy with `0` wrong commits and a score of `41.33` versus the baseline's `20.0` (`0.527` accuracy). Across `600` label-preserving mutations it holds `0.993` accuracy with `0` wrong commits. Most importantly, on a strictly untouched `200`-request independent held-out set authored without access to our parser, accuracy reaches `0.945` (`36.18` score, 95% CI `33.10–38.80`)—up `+18.0` accuracy points over our pre-audit baseline."*

## 2:35 – 3:00 | Architecture & Cost Summary (25 s)
- **Visual**: Show `deliverables/ARCHITECTURE.md` pipeline (`tokenizer -> incremental parser -> budgeted search -> hazard-gated delay -> finish()`).
- **Voiceover**:
  *"The core agent runs using Python's standard library alone—requiring zero LLM API calls by default—at `0.099` to `0.305` milliseconds per word and `1.25` to `1.49` searches per request. Thanks to hazard-gated delayed commitment and unknown-token abstention, Shelfward is fast, auditable, and safe for real-time commerce."*
