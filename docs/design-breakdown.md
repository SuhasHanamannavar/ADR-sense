# Phase 1 — Reference design breakdown: AZURA Yacht → GNSS GUARD Defender

Reference: https://threeui.com/landing-pages/azura-yacht-landing-page
Status note: the live Pro-gated source could not be screenshotted from this environment (browser backend unavailable); this breakdown is derived from the rendered public page content, its section structure, copy hierarchy and embedded imagery, and is translated into our own implementation. No code, images or proprietary assets from the reference are copied.

## 1. What the reference actually is

A cinematic one-chapter-per-screen yacht charter journey. Thirteen numbered sections (`01 The Vessel` … `13 Charter`), a sticky minimal nav, large editorial headlines with italic accent words, interleaved data strips, one hand-drawn nautical chart, a deck elevation, a six-image portfolio wall, a postcard-style week timeline, and a quiet closing booking section. The feeling is **calm luxury, horizontal space, ocean light**, not a dense operations console.

## 2. Structural pattern we adapt

| Azura pattern | GNSS GUARD adaptation |
|---|---|
| Sticky top nav with brand + section anchors | Top status bar: GNSS GUARD identity, connection dot, GPS / ESP32 / relay health, current mode, clock |
| Numbered chapters `01…13` | Six detector cards numbered `01 NIS … 06 REPLAY`, each with live value, threshold, state |
| Hero statement + two primary actions | Verdict panel: huge TRUSTED / SUSPECT / REJECTED word, attack classification, reasons |
| Data strip (Length / Beam / Guests) | Sensor strip: lat, lon, alt, speed, sats, HDOP, pressure, IMU norm |
| Nautical chart with coastlines, N arrow, nautical-mile scale | Offline local ENU canvas map: original track, attacked track, deviation cone, event markers, scale bar, north arrow |
| Deck elevation with +height labels | Dead-reckoning confidence / altitude comparison readout |
| Photo portfolio cards with captions | Event timeline cards with timestamps and detector explanations |
| Day/Sunset/Night segmented toggle | Connection / mode indicators (not a theme toggle) |
| Restrained serif italics inside sans data | Serif display for verdict word and section titles; system sans for all numbers and labels |

## 3. Color system (deep-ocean direction, adapted)

| Token | Hex | Use |
|---|---|---|
| `--sea-0` | `#050E18` | app background, deepest navy |
| `--sea-1` | `#0A1B2C` | main panel background |
| `--sea-2` | `#10293D` | raised panel / card background |
| `--sea-3` | `#183A55` | panel hover / inset track |
| `--line` | `rgba(148,196,224,0.16)` | 1px hairline rules |
| `--foam` | `#E9F1F5` | primary text |
| `--mist` | `#9DB8C6` | secondary text, labels |
| `--teal` | `#63B8C9` | primary accent, map waterline |
| `--ivory` | `#E7DCC3` | warm accent for headings' italic words |
| `--ok` | `#1F9D55` | TRUSTED / green LED match |
| `--warn` | `#D99A2B` | SUSPECT (yellow LED match) |
| `--bad` | `#DC3B3B` | REJECTED (red LED match) |

Rules: dark background, light text; never color-only — every state prints the word TRUSTED / SUSPECT / REJECTED; no purple-blue gradients, no glow borders, no particles, no oversized rounded cards.

## 4. Typography

- Display: serif stack `Georgia, 'Times New Roman', serif` (premium editorial feel; offline-safe), italic for accent words in the verdict heading.
- Data/UI: system sans stack `-apple-system, 'SF Pro Text', 'Segoe UI', Roboto, Inter, sans-serif`.
- Sizes: verdict word 44–56 px; section titles 15–17 px uppercase letter-spaced; body/values 13–14 px; minimum readable number 16 px per demo-distance requirement; detector state word ≥ 18 px bold.
- Numerals use tabular figures (`font-variant-numeric: tabular-nums`) so 50 Hz updates do not jitter width.

## 5. Layout — one screen, no scroll (defender)

Grid: 12 columns, 100 vh, `12px` gap, hairline dividers.

- **Row 0 — top bar** (56 px): brand left; center: connection dot + mode; right: uptime, clock, relay status.
- **Left span 7 — navigation visual**: full-height canvas ENU map with original (foam/blue) and attacked (warn/red) tracks, uncertainty cone, last-fix marker, event markers, scale bar, north arrow, live coordinates overlay.
- **Right span 5 — stacked column**:
  - Verdict panel (state word + attack type + reasons + detection time)
  - Six detector cards in 2×3 mini-grid: name, value, threshold bar, state chip
  - Sensor strip (two rows of key/value readouts)
  - Event timeline (last 6 events)

## 6. Motion and micro-interactions

- Frames render at the data rate (target 20+ fps); transitions limited to 180–240 ms opacity/transform.
- NIS / CUSUM threshold bars animate fill; crossing threshold flashes the chip once (`pulse`, not blinking).
- New event slides in from the top of the timeline; older entries dim after 3 events.
- Map trails fade oldest points; no continuous particle effects.
- Hover on a detector card highlights its threshold bar and shows a one-line explanation tooltip.

## 7. Attacker console — macOS language (separate identity)

- Light desktop appearance `#F5F5F7` surfaces, `#FFFFFF` cards, 10–12 px radii, `0 1px 2px rgba(0,0,0,.06)` shadows; system sans; traffic-light window chrome decoration; narrow sidebar (Overview / Attack Simulator / History / Connection / Settings).
- Native-looking controls: segmented switches, sliders with tick marks, rounded push buttons, monospace sequence badges.
- Command lifecycle chips: `SENT` (publishing) → `RECEIVED` (hub ack) → `ARMED` (mode accepted) → `APPLIED` (transform confirmed on a frame) / `FAILED`. APPLIED never appears before the hub ack.
- RESET uses **hold-to-confirm** (press and hold ~700 ms with progress ring), never a modal.
- Status colors reused for product consistency; density and chrome follow macOS, not the ocean theme.

## 8. Adaptation guardrails

- Keep operational readability first; cinematic atmosphere second (panel contrast ≥ 4.5:1).
- All map data comes from real incoming coordinates; no fake map movement.
- Every number shown corresponds to a detector output or sensor field defined in `docs/serial-protocol.md`.
