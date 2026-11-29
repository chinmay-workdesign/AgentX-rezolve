# Shelfward — Editorial Retail Design System (`DESIGN.md`)

**Brand**: Shelfward · *"It's already walking to the shelf."*
**Direction**: Editorial retail (print catalogue & boutique garment tag). Light theme only, warm paper tones, hairline rules, zero blue-purple gradients, zero glassmorphism, zero dark mode.

## 1. Palette Tokens

| Token | Hex | Role & Contrast |
|---|---|---|
| `--paper` | `#F7F3EC` | Warm catalogue canvas with subtle `4%` inline SVG fractal noise grain |
| `--card` | `#FFFDF8` | Stage panels, composer, timeline, tuning drawer, benchmark table |
| `--ink` | `#1D1B18` | Primary typography, borders on focus, primary button text (`>= 5.9:1` on vermilion) |
| `--ink-2` | `#5E5A52` | Secondary copy, section metadata, empty-state helper (`>= 5.7:1` on paper/card) |
| `--line` | `#E4DDD0` | `1px` editorial hairlines |
| `--vermilion` | `#E4472B` | Live caret, primary `Stream` CTA fill, `category` slot underline, timeline playhead |
| `--pine` | `#14705B` | Committed product stamp, `size` slot, verification tick (`#FFFDF8` text `>= 5.8:1`) |
| `--saffron` | `#E9A21C` | Hazard hold dotted underline & timeline markers (paired with `#6D4700` text) |
| `--plum` | `#7A3E65` | Corrections (`line-through`), `brand` slot, correction timeline markers |
| `--sky` | `#2F6FA3` | `budget` (`max_price`) slot & rupee price readout |

**Consistent Slot Coding** (tokens, garment tags, and timeline dots share the same colour):
`category` = `--ink` + `--vermilion` underline · `colour` = live hex swatch of the detected colour · `brand` = `--plum` · `size` = `--pine` · `max_price` = `--sky`.

## 2. Typography

Loaded via Google Fonts (`font-display: swap`):
- **Display / Headings & Token Stream**: `Fraunces` (variable `opsz`, `SOFT`, `wght`; hero `clamp(2.5rem, 5.2vw, 4.35rem)`, line-height `1.0`, optical italic on *"walking"*; tokens `clamp(1.35rem, 2.2vw, 1.75rem)`).
- **UI & Body**: `Hanken Grotesk` (`16px` base, `1.5` line-height).
- **Numerics, Telemetry & Section Labels**: `JetBrains Mono` (`tabular-nums`; `12px` uppercase letter-spaced labels, word counters, `ms/word`, ₹ prices).
- **Hindi / Hinglish Accent**: `Mukta` for Devanagari preset labels (`हिंदी`).

## 3. Motion Rules

- **Standard Entrance Easing**: `cubic-bezier(0.16, 1, 0.3, 1)` (`160–400ms`, GPU-only `transform` + `opacity`).
- **Commit Spring**: `cubic-bezier(0.34, 1.56, 0.64, 1)` (`320–360ms`) for the pine commit word stamp and pulled garment price tag.
- **Funnel Counter**: `requestAnimationFrame` cubic ease-out (`440ms`) counting `1074 → 1` alongside a `scaleX` bar.
- **Verification Tick**: SVG `stroke-dashoffset` (`340ms`) drawing the check when the final request matches.
- **Reduced Motion**: `@media (prefers-reduced-motion: reduce)` collapses movement while preserving opacity transitions.

## 4. Component Inventory

1. **Slim Top Bar**: Custom Shelfward arrow/footstep + shelf SVG mark, `searches used` & `ms/word` mono pills, `Benchmark` tab toggle, `Tune` drawer trigger, and 3-step `How it works` popover.
2. **Asymmetric Hero & Composer**: Left-aligned `Fraunces` headline, single-row input with `Speak` mic button (4-bar CSS live waveform + Web Speech fallback note), `Stream` (vermilion pill), `Evaluate` (outline pill), and `Try an example` segmented preset control.
3. **The Stage — Left (`The sentence`)**: Inline SVG empty shelf illustration, animated word tokens with moving vermilion caret, slot-coloured underlines, plum strikethrough + replacement slide-in, saffron dotted hazard holds with plain-English tooltips, pine commit stamp, and `aria-live="polite"` plain-language status line.
4. **The Stage — Right (`The shelf`)**: 5 notched garment-label tags (`clip-path` + eyelet hole) with colour swatch, candidate funnel meter (`1074 → 1`), and pulled boutique price tag with pine commit stamp + animated verification check.
5. **Decision Timeline**: Full-width dot strip (horizontally scrollable at `390px`) with colour-coded event dots, vermilion playhead, and hover/focus/click delta inspection.
6. **Tuning Drawer, Benchmark View & Developer View**: Slide-over policy drawer (`DELAY`, `max_wasted_searches`, `stream_speed`), live `evaluate.py` benchmark table (`GET /api/benchmark`), and bottom collapsible monospace debug state (`Developer view`).
