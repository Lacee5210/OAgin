# OAgin 0.5.85 validation record

## Scope

Visual-only launcher refresh based on the supplied OASYS Terminal V9.0 reference. Version 0.5.85 / versionCode 93.

## Automated checks

- Python terminal-theme source-contract tests: pending.
- Complete Python regression suite: pending.
- Android `:app:testDebugUnitTest` and Java compilation: pending.
- ARM64 APK packaging and thirteen-engine provenance/16 KB checks: pending.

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

## Remaining release checks

- Main-branch package-only workflow must restore the existing verified thirteen-engine ARM64 artifact set, build the APK, verify Core Host SDK ABI v1, native SHA-256 inventories and 16 KB alignment, then publish v0.5.85.
- No native engine source or runtime binary is part of this visual update; engine builds must not be rerun.
- Physical-device review is still required for actual screen-density layout, small text readability, ripple behavior, dialogs and launch-progress display.
