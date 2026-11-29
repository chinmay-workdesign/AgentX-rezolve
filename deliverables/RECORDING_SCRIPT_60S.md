# Shelfward — 60-Second Demo Recording Script

**Launch command**:
```bash
python -m uvicorn demo.app:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` at `1440×900`.

---

## 0:00 – 0:10 | Setup & Preset `"Correction"`
- **Action**: Start on the page with **Try an example → Correction** selected (`"hi, I want Kudova slides in black, budget eight hundred, size 8, I mean size 7 for my brother"`), or click **Correction** to begin live streaming at `260 ms/word`.
- **Voiceover**: *"Shoppers change their mind mid-sentence. Watch Shelfward track every filter word by word without showing the wrong product."*

## 0:10 – 0:28 | Hazard Hold & Replaced Word
- **Action**: Let the stream reach `"size 8, I mean"` (pause or point at `"8,"`, `"I"`, `"mean"`).
- **Visual cue**: `"8,"` gets the saffron dotted underline, `"I"` holds one word (`"Holding one more word to be safe"`), and `"mean"` switches the status pill to **`Waiting: possible correction`** while the funnel is at `1 of 1074` — **still refusing to commit**.
- **Action**: Let `"size 7"` arrive.
- **Visual cue**: `"8,"` animates into a **plum strikethrough**, `"7"` slides in beside it, and the `SIZE` garment tag updates cleanly from `8` → `7`.

## 0:28 – 0:42 | Commit Stamp & Verification Tick
- **Action**: Let `"for my"` arrive.
- **Visual cue**: `"my"` receives the **pine highlight stamp**, the pulled boutique price tag (`Kudova Flip 2 Sandals, Black · ₹799`) slides up with **`COMMITTED · 1 WORD EARLY`**, and at `"brother"` the verification SVG check animates to **`Matches the full request`**.

## 0:42 – 0:60 | Timeline Hover & Wrap
- **Action**: Hover over the plum correction dot (`#14 "mean"`) and then the green commit dot (`#18 "my"`) on the **Decision timeline** at the bottom.
- **Voiceover**: *"Zero wrong commits, 1.000 accuracy on dev and our 350-request heldout set, at 0.06 milliseconds per word with no LLM cost."*
