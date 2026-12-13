# Shelfward — Live Jury Demonstration Script

**Start Command**: `uvicorn demo.app:app --host 127.0.0.1 --port 8000` -> Open `http://127.0.0.1:8000` (with **Under the hood** expanded).

---

## Demo Sequence (~3–4 Minutes Interactive)

1. **Baseline Contrast & Clean Early Commit (~45 s)**
   - **Action**: Click preset **Early commit** (or type `Loomsy navy casual sneakers size 7 under forty five hundred for college`).
   - **Point out**:
     - `"The sentence"` illuminates colour-coded slots word by word; **4500** parses from `"forty five hundred"` in Number X-Ray.
     - **Catalogue Shelf Field** collapses live from **1,074 -> 1**, **Commit Gatekeeper** passes all 7 checks after 1-word hazard delay (`for college`), turnstile opens, and **Shelfward** commits *before* the end while `BaselineAgent` in the **Race lane** is still waiting.
     - Check **Counted Search Ledger** showing exact deduplicated query count and cache reuse.

2. **Adversarial Tail Correction & Belief Revision (~60 s)**
   - **Action**: Click **Correction** or type: `Pacevo grey runners size 9 under 2000 oops size 8 no actually Loomsy wait black sneakers`
   - **Point out**:
     - Each `oops / no actually / wait` opens the correction tracker (`open_corr`, saffron hazard banner) **keeping the turnstile locked** so zero wrong commits occur across multiple belief revisions.
     - **Slot Memory Ledger** draws purple revision arcs showing brand, colour, and category cleanly updated to `Loomsy Black Sneakers` (`P0112` on `finish()`).

3. **Hinglish, Devanagari & Typo Recovery (~45 s)**
   - **Action**: Paste `mujhe grey Zentrail joggers satrah sau ke andar size M chahiye please` OR `blak Pacevoo runing shoos size 9 under 4000`
   - **Point out**:
     - `"satrah sau"` -> `1700` max budget, `"runing shoos"` -> 2-word fuzzy match to `running shoes`, `"Pacevoo"` -> fuzzy `Pacevo` (`ratio >= 0.80`), all in **< 1 ms/word** without an LLM.

4. **Ambiguity & Unknown-Token Safety Lock (~30 s)**
   - **Action**: Type `Loomsy black or navy sneakers size 7 under 4500` or `Loomsy navy zorbax sneakers size 7 under 4500`
   - **Point out**:
     - `"or"` sets ambiguity (`conf = 0.50`) and `"zorbax"` triggers unknown-token abstention (`"Not sure about a word, so not guessing"`), visibly blocking early commit while `finish()` safely falls back to the best-supported matching SKU.

5. **Dev Replay + Oracle Overlay (~30 s)**
   - **Action**: Open **Replay a dev request**, toggle **Evaluation overlay**, stream a `correction`-tagged sample.
   - **Point out**: Compare real commit against oracle `"earliest"` marker and full scoring receipt (`+0.40 + 0.6*earliness - 1.0*wrong - 0.02*wasted`).
