# 3-Minute Demo Video Script — Shelfward (AgentX Challenge 1)

**Pre-recording setup**:
1. Terminal 1: `python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000`
2. Browser at `http://127.0.0.1:8000` (`1440×960`) showing Shelfward with `?viz=1` (default) open.
3. Terminal 2 ready in `files/` to run `evaluate.py` and `pytest`.

---

## 0:00 – 0:25 | The Problem & Asymmetric Risk (25 s)
- **Visual**: Start on Shelfward's editorial home state (*"It's already walking to the shelf."*), showing `1074 / 1074` catalogue shelf dots at rest and the top-bar telemetry pills.
- **Voiceover**:
  *"In voice and live-typing shopping, requests arrive one word at a time. Waiting until the end wastes latency, yet guessing early is dangerous: Challenge 1 penalizes a wrong commit `-1.0`, which is 2.5 times the `+0.4` accuracy weight. Shelfward processes each word in sub-millisecond time and commits early only when seven real safety checks pass."*

## 0:25 – 1:15 | Live Early Commit & Under the Hood Walkthrough (50 s)
- **Visual**: Click **Early commit** (`"hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it"`), let it stream, then scroll smoothly to **Under the hood** and scrub with `←` / `→` keys.
- **Voiceover**:
  *"As each word arrives, Shelfward extracts filters across category, colour, brand, size, and budget—notice `forty five hundred` resolves cleanly in the Number X-ray (`(40 + 5) × 100 = ₹4500`). Down in the Shelf Field, 1,074 products across 16 category shelves collapse down to 1 sneaker (`P0086`). Once our turnstile gatekeeper sees all seven checks clear after a 1-word hazard delay, it stamps **Committed · 3 words early** using just **1** counted search (`0` waste penalty), beating `BaselineAgent` in the Race lane."*

## 1:15 – 2:00 | Mid-Sentence & Trailing Corrections + Robustness Lab (45 s)
- **Visual**: Under **Dev Set Replay**, filter to **Correction**, tick **Evaluation overlay (off-agent)**, and stream `dev-0003` (`"show me maroon size M, oops, XS Tanaro kurta max 1500 for a wedding"`). Pause at word 6 (`"oops,"`), then step to word 14; then click **Inject typo** or **Add trailing edit** in **Robustness lab**.
- **Voiceover**:
  *"When `"oops,"` arrives, Shelfward flags an open correction, parks the travelling rail tag on **Correction check**, keeps the turnstile **PAUSED**, and prevents a premature commit on size `M`. As `XS` arrives, Slot Memory links `M -> XS` with a plum correction arc and safely commits `P0553` 1 word early—zero wrong commits, `44.3 pts` in the Evaluation Overlay (which the agent never sees at runtime). Even under typos or adversarial perturbations in the Robustness Lab, fuzzy matching and hazard delays keep the final answer accurate."*

## 2:00 – 2:35 | Hinglish, Ambiguity & Live Benchmark Charts (35 s)
- **Visual**: Click **Hindi-English हिंदी** preset (`satrah sau` -> `₹1700`), then click **Benchmark** -> choose **Untouched held-out split** -> **Run live evaluation** to render the live SVG comparison bar charts.
- **Voiceover**:
  *"Shelfward handles code-mixed Hinglish and Devanagari natively without external LLM APIs. On the 300-request development set it scores `41.3` with `1.000` accuracy and `0` wrong commits versus `BaselineAgent`'s `20.0` (`0.527` accuracy). Running a live background evaluation directly on our strictly untouched `200`-request held-out split confirms strong generalisation (`0.945` accuracy, `36.18` score) rendered live in the SVG charts."*

## 2:35 – 3:00 | Architecture & Closing (25 s)
- **Visual**: Click **Built offline (once)** vs **Runtime (per word)** in the Shelf-Rail Pipeline, then show Terminal 2 running `python -m pytest -v` (`73 passed`).
- **Voiceover**:
  *"Every rule and telemetry overlay is strictly separated from `files/`—and appending `?viz=0` restores the minimal shopper view identically. Built with pure Python stdlib and verified across 73 tests, Shelfward is fast, transparent, and safe for anticipatory retail."*
