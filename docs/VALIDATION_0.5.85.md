# OAgin 0.5.85 validation record

## Scope

Visual-only launcher refresh based on the supplied OASYS Terminal V9.0 reference. Version 0.5.85 / versionCode 93.

## Automated checks

- Terminal-theme source-contract tests passed as part of the complete Python suite.
- Complete Python regression suite: 533 tests, 2 skipped; all executed tests passed.
- Android `:app:testDebugUnitTest` and Java compilation passed (`BUILD SUCCESSFUL`).
- ARM64 APK packaging, thirteen-engine provenance/SHA-256 inventories, Core Host SDK ABI v1 and APK/native 16 KB alignment all passed.

## Physical-device review

- Verify amber/cyan readability at the device's default display size and font scale.
- Verify chamfered cards and buttons at narrow and wide display densities.
- Verify ripple clipping, disabled states, dialogs, system bars and launch-preparation view.

No native engine source or binary is part of this visual update.

## PR source and Android JVM validation — passed

- Pull request: https://github.com/Lacee5210/OAgin/pull/38
- Workflow: https://github.com/Lacee5210/OAgin/actions/runs/50655382432 — completed successfully.
- Python regressions: 533 tests, 2 skipped; all executed tests passed.
- Complete Android JVM suite: `:app:testDebugUnitTest` passed.
- Android Java compilation: `BUILD SUCCESSFUL in 23s`.
- Terminal-theme source contracts verified the black/amber/cyan palette, monospaced typography, chamfered cards/buttons/navigation, ripple mask, loading surface and app version 0.5.85 / versionCode 93.

## Published stable release

- Main-branch package workflow: https://github.com/Lacee5210/OAgin/actions/runs/50655975844 — completed successfully, both jobs successful.
- GitHub Latest release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.85 — published 2026-12-20, not draft, not prerelease.
- APK asset: `OAgin-v0.5.85-Android-ARM64-debug.apk`, 211,968,840 bytes.
- APK SHA-256: `3da9d1471ff50a6dd7ededd45259d55dff746d2543b0f444fad144da7cd74284`; the GitHub uploaded asset digest matches.
- SHA-256 sidecar: https://github.com/Lacee5210/OAgin/releases/download/v0.5.85/OAgin-v0.5.85-Android-ARM64-debug.apk.sha256
- The package workflow passed 533 Python tests (2 skipped), Gradle build, Core Host SDK ABI v1, all thirteen ARM64 native manifests and SHA-256 inventories, ELF64/AArch64 dependency checks, and APK/native 16 KB alignment.
- Previously verified ARM64 engine artifacts were restored unchanged. No native engine was rebuilt.

## Physical-device review still required

- Verify amber/cyan readability at the device's default display size and font scale.
- Verify chamfered cards and buttons at narrow and wide display densities.
- Verify ripple clipping, disabled states, dialogs, system bars and launch-preparation view.
- CI success does not prove pixel-perfect appearance or actual game startup/gameplay on a physical Android device.
