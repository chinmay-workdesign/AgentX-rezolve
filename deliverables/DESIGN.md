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

**Consistent Slot Coding** (tokens, garment tags, slot ledger, and timeline dots share the same colour):
`category` = `--ink` + `--accent` underline · `colour` = live hex swatch of the detected colour · `brand` = `--plum` · `size` = `--pine` · `max_price` = `--price`.

All status and slot states pair colour with non-colour indicators (labels, slot keys, check/circle glyphs, dashed vs solid underlines, strikethroughs) for colour-vision deficiency accessibility.

## 2. Typography

Loaded via Google Fonts (`font-display: swap`):
- **Display / Headings & Token Stream**: `Fraunces` (variable `opsz`, `SOFT`, `wght`; hero `clamp(2.5rem, 5.2vw, 4.35rem)`, line-height `1.0`, optical italic on *"walking"*; tokens `clamp(1.35rem, 2.2vw, 1.75rem)`).
- **UI & Body**: `Hanken Grotesk` (`16px` base, `1.5` line-height).
- **Numerics, Telemetry & Section Labels**: `JetBrains Mono` (`tabular-nums`; `12px` uppercase letter-spaced labels, word counters, `µs` / `ms/word`, ₹ prices, receipt ledger).
- **Hindi / Hinglish Accent**: `Mukta` for Devanagari preset labels (`हिंदी`).

## 3. Motion Rules

- **Standard Entrance Easing**: `cubic-bezier(0.16, 1, 0.3, 1)` (`160–400ms`, GPU-only `transform` + `opacity`).
- **Commit Spring**: `cubic-bezier(0.34, 1.56, 0.64, 1)` (`320–360ms`) for the pine commit word stamp and pulled garment price tag.
- **Funnel Counter & Canvas Shelf Field**: `requestAnimationFrame` interpolation (`60 fps`) counting `1074 -> 1` alongside the 1,074-dot 16-category shelf canvas.
- **Turnstile Arm & Travelling Rail Tag**: CSS transforms (`240–260ms cubic-bezier(0.22, 1, 0.36, 1)`).
- **Reduced Motion**: `@media (prefers-reduced-motion: reduce)` collapses movement and draws the canvas shelf field instantaneously without RAF loops.

## 4. Component Inventory

1. **Slim Top Bar**: Custom Shelfward arrow/footstep + shelf SVG mark, `searches used` & `ms/word` mono pills, `Under the hood` anchor link, `Benchmark` tab toggle, `Tune` drawer trigger, and 3-step `How it works` popover.
2. **Asymmetric Hero & Composer**: Left-aligned `Fraunces` headline, single-row input with `Speak` mic button (4-bar CSS live waveform + Web Speech fallback note), `Stream` (`--accent` pill), `Evaluate` (outline pill), and `Try an example` segmented preset control.
3. **The Stage — Left (`The sentence`)**: Inline SVG empty shelf illustration, animated word tokens with moving blue caret, active scrub cursor highlight, slot-coloured underlines, plum strikethrough + replacement slide-in, saffron dotted hazard holds + token parse tooltips, pine commit stamp, and `aria-live="polite"` plain-language status line.
4. **The Stage — Right (`The shelf`)**: 5 rounded-shoulder garment-label tags with eyelet hole & colour swatch, candidate funnel meter (`1074 -> 1`), and pulled boutique price tag with pine commit stamp + animated verification check.
5. **Decision Timeline**: Full-width dot strip (horizontally scrollable at `390px`) with colour-coded event dots, blue playhead, and hover/focus/click delta inspection.
6. **Under the hood (`?viz=1` default, disable via `?viz=0`)**:
   - **Playback & Scrubbing Bar**: `Play/Pause`, `Back`, `Next`, `0.5x/1x/2x`, word slider, plus `Space`/`←`/`→` keyboard shortcuts and `Download trace (JSON)`.
   - **Reasoning Strip**: Live `aria-live="polite"` plain-English narrative of what changed and why.
   - **Shelf-Rail Pipeline**: 6-stage rail with Runtime vs Built-offline toggle, microsecond readouts, travelling tag, hold loops, and clickable stage inspection popover.
   - **Commit Gatekeeper**: Animated SVG turnstile + 7 real boolean safety checks.
   - **Counted Search Ledger**: Perforated paper receipt with streaming budget segments and wasted-search cost tally.
   - **Catalogue Shelf Field**: 1,074 product dots across 16 category boards with hover product tooltips matching `/api/funnel` exactly.
   - **Slot Memory, Token & Number X-ray, Agent Race, Latency Waterfall, Dev Replay Overlay & Robustness Lab**.
7. **Benchmark View, Tuning Drawer & Developer View**: Slide-over policy drawer (`DELAY`, `max_wasted_searches`, `stream_speed`), `evaluate.py` summary + background Live Evaluation Runner with inline SVG bar charts, and collapsible raw JSON `Developer view`.
