# Shelfward — Editorial Retail Design System (`DESIGN.md`)

**Brand**: Shelfward · *"It's already walking to the shelf."*
**Direction**: Editorial retail (print catalogue & boutique garment tag). Light theme only, warm paper tones, hairline rules, zero blue-purple gradients, zero glassmorphism, zero dark mode.

## 1. Palette Tokens

| Token | Hex | Role & Contrast |
|---|---|---|
| `--paper` | `#F7F3EC` | Warm catalogue canvas with subtle `4%` inline SVG fractal noise grain |
| `--card` | `#FFFDF8` | Stage panels, composer, timeline, tuning drawer, Under the hood cards |
| `--ink` | `#1D1B18` | Primary typography, borders on focus |
| `--ink-2` | `#5E5A52` | Secondary copy, section metadata, empty-state helper (`>= 5.7:1` on paper/card) |
| `--line` | `#E4DDD0` | `1px` editorial hairlines |
| `--accent` | `#2B73D6` | Live caret, primary `Stream` CTA fill, `category` slot underline, timeline playhead, travelling rail tag (`4.64:1` with `--on-accent: #FFFFFF`) |
| `--accent-ink` | `#1E56A8` | High-contrast interactive blue copy & active nav links (`6.43:1` on paper) |
| `--accent-soft` | `#E3EEFB` | Active surface tint for selected stages, token cursor & slot highlights |
| `--pine` | `#14705B` | Committed product stamp, `size` slot, verification tick, opened turnstile (`5.90:1` on white) |
| `--saffron` | `#E9A21C` | Hazard hold dotted underline, hold turnstile & loop markers (paired with dark ink text) |
| `--plum` | `#7A3E65` | Corrections (`line-through` & arcs), `brand` slot, correction markers (`7.64:1`) |
| `--price` | `#9A6208` | `budget` (`max_price`) slot & rupee price readout (`5.01:1` on `--card`) |
| `--plank` | `#CFC5B4` | Shelf boards under the dot planograms (decorative neutral, never carries text) |

**Consistent Slot Coding** (tokens, garment tags, slot ledger, and descent-chart markers share the same colour):
`category` = `--ink` + `--accent` underline · `colour` = live hex swatch of the detected colour · `brand` = `--plum` · `size` = `--pine` · `max_price` = `--price`.

All status and slot states pair colour with non-colour indicators (labels, slot keys, check/circle glyphs, dashed vs solid underlines, strikethroughs) for colour-vision deficiency accessibility.

## 2. Typography

Loaded via Google Fonts (`font-display: swap`):
- **Display / Headings & Token Stream**: `Fraunces` (variable `opsz`, `SOFT`, `wght`; hero `clamp(2.5rem, 5.2vw, 4.35rem)`, line-height `1.0`, optical italic on *"walking"*; tokens `clamp(1.4rem, 2.45vw, 2rem)`).
  - Three section sizes: section titles (`Under the hood` `clamp(2rem, 3.6vw, 2.9rem)`, `Benchmark`, `Candidate descent`), aisle titles (`1.38rem`) and the large counters (shelf counter `clamp(2.6rem, 4.4vw, 3.6rem)`, receipt score).
  - Aisle numerals `01`–`06` are Fraunces in a quiet warm grey and turn `--accent` for the aisle in view.
- **UI & Body**: `Hanken Grotesk` (`16px` base, `1.5` line-height).
- **Numerics & Telemetry**: `JetBrains Mono` (`tabular-nums`; word counters, `µs` / `ms/word`, ₹ prices, chart ticks, receipt lines). Mono uppercase labels are kept for data readouts and panel labels only, never as a kicker above a heading.
- **Hindi / Hinglish Accent**: `Mukta` for Devanagari preset labels (`हिंदी`).

## 3. Motion Rules

One authored moment, everything else is state feedback.

- **Standard Entrance Easing**: `--ease-out` `cubic-bezier(0.16, 1, 0.3, 1)` (`160–400ms`, `transform` + `opacity` only).
- **Commit Spring**: `--ease-spring` `cubic-bezier(0.34, 1.56, 0.64, 1)` (`320–360ms`) for the pine commit word stamp and the pulled price tag.
- **Commit Flight (the authored moment)**: when the agent commits, the last surviving dot lifts off the mini planogram and arcs to the price tag's eyelet (`640ms`, Web Animations API, quadratic path); the tag then springs in. Plays once per request, only on a forward step and only while the stage is on screen.
- **Candidate Descent**: each new word draws only its own step of the line (`300ms` stroke-dash); words already drawn never re-animate. Markers glide between positions with a CSS transform.
- **Settled Tokens**: only the newest word animates in; earlier words are marked settled so the sentence never re-plays on each step.
- **Funnel Counter**: `requestAnimationFrame` count from the previous value to the new one.
- **Planogram Restock**: the first time the big shelf field scrolls into view, dots drop onto their boards one board at a time (`26ms` stagger per board, `300ms` drop, `≤ 700ms` total, once per page load), then settle to the live filter state. Canvas redraws happen only when the frame changes; no loop runs while off screen.
- **Scroll-linked Aisle Rail**: the rail line fills with scroll progress through the six aisles (`animation-timeline: view()` inside `@supports`, IntersectionObserver fallback setting `--aisle-progress`). The aisle in the middle band of the viewport is marked "you are here".
- **Receipt Print**: benchmark receipt lines reveal top to bottom with a `clip-path` stagger (`50ms` per line; the last line starts by `300ms`).
- **Turnstile Arm & Travelling Rail Tag**: CSS transforms (`240–260ms cubic-bezier(0.22, 1, 0.36, 1)`).
- **Reduced Motion**: `@media (prefers-reduced-motion: reduce)` removes the commit flight, the restock and the receipt stagger, draws the descent line and both planograms instantly, and holds the rail fill at the current aisle. Every state change (counter value, colours, stamp, product card) stays visible.

## 4. Component Inventory

1. **Slim Top Bar**: Shelfward mark, `searches used` and `ms/word` mono pills, `Under the hood` anchor, `Benchmark` toggle, `Tune` drawer trigger and `How it works` popover. Sticky from `761px` up. Once the stage scrolls away, a **live status pill** (`w12/18 · 3 left · HOLD`, dot coloured by state) keeps the current word in view.
2. **Asymmetric Hero & Composer**: Left-aligned `Fraunces` headline with a plain one-line description, single-row input with `Speak`, `Stream` and `Evaluate`, and the `Try an example` segmented preset control.
3. **The Stage — Left (`The sentence`)**: Animated word tokens with the blue caret, slot-coloured underlines, plum strikethrough and replacement, saffron hazard holds with parse tooltips (they open leftward near the right edge), pine commit stamp, `aria-live` status line. Below it, the **pull slot**: a dashed tag outline ("Nothing pulled from the shelf yet.") that the product card replaces at the same size, so the stage never jumps at commit.
4. **The Stage — Right (`The shelf`)**: 5 garment-label tags (two columns when the panel is wide, one when it is narrow) and the **shelf counter**: a large Fraunces count of matching products (pine at one, plum at zero) above a **mini planogram** of all 1,074 products on 16 category boards, dimming word by word. Falls back to the thin funnel bar with `?viz=0` or before the catalogue summary loads.
5. **Candidate Descent chart** (replaces the dot strip): log-scale step line of matching products per word (`1,074 → 1`), x-axis = the spoken words with slot underlines.
   - Accent line before the commit, pine after; a pine rule and shaded band mark the commit, labelled *"N words early"*; a grey rule marks a product shown only at the end.
   - Rows underneath for holds (saffron dotted) and open corrections (plum), counted searches, and a confidence bar per word.
   - Clickable word markers on the line keep hover/focus/click inspection; the summary line doubles as the chart's accessible name.
   - Scrolls sideways on narrow screens with a pinned y-axis.
6. **Under the hood → "Walk the aisle"** (`?viz=1` default, disable with `?viz=0`):
   - **Sticky playback dock**: `Play/Pause`, `Back`, `Next`, `0.5x/1x/2x`, word scrub; `Space` (when no button has focus), `←`, `→` shortcuts.
   - **Aisle rail** (sticky left column from `1100px`, inline below): the 6-stage shelf-rail pipeline with Runtime vs Built-offline toggle, µs readouts, travelling word tag, hold loops, stage popover, reasoning strip, scroll progress line and "you are here" marker. Clicking a stage scrolls to its aisle.
   - **Six aisles**, hairline-ruled areas on the paper, each with a Fraunces numeral, title and one-line description: `01 Clean & split` (token chips), `02 Lexicon & numbers` (number tree), `03 Correction check` (slot memory and edit arcs), `04 Filter slots` (full-width catalogue planogram with restock and hover tooltips), `05 Counted search` (perforated receipt ledger), `06 Commit gate` (turnstile with 7 safety checks, Shelfward vs Baseline race).
   - **Back office**: latency waterfall, dev-set replay with evaluation overlay, robustness lab (segmented controls).
   - Only physical objects keep an object treatment (receipt, garment tags, product card, turnstile); everything else is printed on the paper.
7. **Benchmark → Score Receipt**: the `evaluate.py` score itemised as a receipt (`+40 × accuracy`, `+60 × earliness`, `−100 × wrong ÷ n`, `−2 × wasted`, cap adjustment when it applies, `= score`) with Shelfward and Baseline columns; a **waterfall bar** per agent (earned in solid fill, give-backs outlined, final score as a black rule); and a per-tag table with score bars. The Live Evaluation Runner re-renders the same receipt, waterfall and table from `/api/eval_run`.
8. **Tuning Drawer & Developer View**: slide-over policy drawer (`DELAY`, `max_wasted_searches`, `stream_speed`) and collapsible raw JSON `Developer view`.
