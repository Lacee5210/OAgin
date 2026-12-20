# OAgin 0.5.85 — OASYS Terminal interface

## Added
- Reworked the shared launcher appearance to match the supplied OASYS Terminal reference: near-black background, amber-orange primary surfaces, copper outlines and cyan secondary actions.
- Added a reusable eight-point chamfered drawable with a matching clipped ripple for cards, navigation tabs, primary/secondary buttons and compact controls.
- Switched shared UI text and labels to a monospaced terminal typeface and normalized screen/section headings to uppercase underscore labels.
- Applied the same palette and angular panel to the universal game-launch preparation screen and Android system bars.

## Preserved behavior
- Library, Cores, Mods and Settings keep their existing navigation destinations.
- Game detection, Core downloads, game-data staging, launch cache, and all engine adapters are unchanged.
- No native engine source or runtime binary is modified or rebuilt.

## Version
- Application version: 0.5.85
- Version code: 93

## Validation
- Python source-contract checks: pending.
- Full Android JVM tests and Java compilation: pending.
- ARM64 package verification: pending.
- Physical-device appearance, density and contrast review: pending.
