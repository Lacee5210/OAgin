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
- PR workflow [#50655382432](https://github.com/Lacee5210/OAgin/actions/runs/50655382432) passed 533 Python tests (2 skipped), the complete Android JVM unit-test suite and Java compilation (`BUILD SUCCESSFUL`).
- Main-branch package workflow [#50655975844](https://github.com/Lacee5210/OAgin/actions/runs/50655975844) completed successfully and published v0.5.85 as GitHub Latest. It passed the clean-source regression suite (533 tests, 2 skipped), Android JVM/Java build, Core Host SDK ABI v1, the complete thirteen-engine ARM64 provenance/SHA-256 inventory and APK/native 16 KB alignment checks. APK size: 211,968,840 bytes; SHA-256: `3da9d1471ff50a6dd7ededd45259d55dff746d2543b0f444fad144da7cd74284`. Previously verified engine artifacts were restored; no native engine was rebuilt.
- Physical-device appearance, density and contrast review remains pending.
