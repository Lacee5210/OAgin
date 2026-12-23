# OAgin OASYS Terminal visual theme

## Intent

The OAgin launcher uses the uploaded OASYS V9.0 screen as the visual reference. The application keeps its OAgin identity and existing navigation/engine behavior while adopting the reference's near-black, amber and cyan visual language. The application header is intentionally minimal: it displays only the OAgin wordmark and current version.

## Palette

| Role | Value | Use |
|---|---|---|
| Background | `#030303` | Main window, system bars and launch backdrop |
| Panel | `#0A0908` | Cards and secondary surfaces |
| Panel alternate | `#12100D` | Secondary controls |
| Amber action | `#FF9100` | Primary buttons, rules and highlights |
| Amber text | `#FF9A22` | Headings and primary content |
| Muted bronze | `#8A642F` | Supporting labels and details |
| Copper border | `#604016` | Panel/button outlines |
| Cyan uplink | `#00EAF5` | Secondary actions and activity feedback |

## Shape and typography rules

- Cards, navigation buttons, regular buttons and compact buttons share the same eight-point chamfered geometry. The corner cut scales down for short controls.
- A matching polygon mask keeps Android's pressed-state ripple inside the chamfered outline.
- Primary actions use a solid amber fill and black text. Secondary actions use a dark fill, copper outline and cyan text. The selected navigation tab uses the primary treatment.
- Shared application text and button labels use a monospace typeface. Section headings are uppercased and use underscore separators.
- The system status bar, navigation bar and launch-preparation screen use the same near-black background.
- The launch-preparation screen reuses the same panel outline, amber header and cyan activity indicator.

## Behavior boundary

This is a presentation-only change. It does not modify game detection, Core installation, engine selection, file staging, launch-cache identity, native loading or engine binaries. Existing button actions and tab routes remain attached to the same controls.

## Validation

The `tests/test_oagin_terminal_theme.py` regression suite checks the palette, typography, chamfered drawable, navigation/button usage, launch-progress surface and app version. The Android JVM suite must compile the new drawable and launcher. Visual spacing and readability must still be checked on a physical Android device; automated compilation does not establish a pixel-perfect match on every screen density.


## Minimal application header

The main application header contains only **OAgin** and the current version label. Architecture labels, terminal/protocol identifiers and the secondary game-library tagline are not displayed above the main content. The launch-preparation overlay uses the same simple OAgin wordmark.

## Dialogs and selectors

All app-owned Android alert dialogs use the shared `OaginAlertDialogTheme`
rather than the platform's bright default Material button row. Dialog surfaces
use the same near-black panel and copper outline as the main UI. Positive
actions use amber fill with dark text; negative and neutral actions use a dark
surface with cyan text. Dialog titles, messages and button labels retain the
monospaced OASYS type system. The application theme applies this to details,
runtime information, confirmation, profile and error dialogs without changing
their existing actions.
