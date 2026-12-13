# OAgin 0.5.41 — Validation record

Date: 2026-12-13  
Repository: `Lacee5210/OAgin`  
Android package: `versionName=0.5.41`, `versionCode=49`

## CI results

- Full Python regression run: [49094621030](https://github.com/Lacee5210/OAgin/actions/runs/49094621030) — **282 tests passed, 2 skipped**.
- Android ARM64 packaging run: [49094621044](https://github.com/Lacee5210/OAgin/actions/runs/49094621044) — **success**.
- The package workflow restored the ten separately versioned engine artefacts, restored Xash3D from the retained diagnostic artefact, and did not invoke any native engine build script.
- The combined runtime matrix passed with all 11 declared Android ARM64 engine modules present.
- The shared C++ runtime was unified and verified; the complete native-library SHA-256 inventories were attested.
- Gradle `:app:testDebugUnitTest` passed for the targeted ZIP-entry, Jedi data inspector and game-catalogue JVM test classes before `:app:assembleDebug`.
- APK content/manifest verification, the 16 KB page-alignment check, OpenJK/FTEQW/Xash3D checks, and the Chocolate Doom, uHexen2, Serious Sam, QuakeSpasm, ioquake3 and dhewm3 APK checks all completed successfully.

## Published APK

- Release: [OAgin 0.5.41](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.41)
- APK: [OAgin-v0.5.41-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.41/OAgin-v0.5.41-Android-ARM64-debug.apk)
- Size: 483,581,805 bytes
- SHA-256: `676b2c13fe75d1b72f3ddeaf7b11e8d6b38677cdb9e665457b83b9c11ee03dca`
- Checksum sidecar: [OAgin-v0.5.41-Android-ARM64-debug.apk.sha256](https://github.com/Lacee5210/OAgin/releases/download/v0.5.41/OAgin-v0.5.41-Android-ARM64-debug.apk.sha256)

## Jedi and launch behaviour

- Jedi Outcast Multiplayer is now a distinct Library row and is recognised from the original Outcast product-id in `assets0.pk3`.
- The current Android OpenJK payload still contains no Jedi Outcast Multiplayer client. The row is intentionally catalogue-only and must not offer PLAY. Supported OpenJK launch targets remain Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP.
- PLAY availability is gated by the selected adapter's `supportsGame(game.id)`, runtime packaging state and game-data detection. Direct launch honours a selected compatible engine profile.
- Java-side launch-stage/Activity errors are shown in a diagnostic dialog and logged under `OAgin.Launch`. OpenJK and ioquake3 SDL startup/lifecycle logs use `OAgin.OpenJK` and `OAgin.ioquake3`.

## Device validation still required

The CI checks prove static package completeness, native ABI/inventory/hash consistency and APK construction. They do **not** prove that every native engine successfully reaches gameplay on the user's physical Android device.

The new APK must still be installed and exercised on-device for Jedi Outcast SP, Jedi Academy SP/MP, OpenArena and the other enabled titles. When a game screen closes after the Activity hand-off, capture logcat around the failed launch and include `OAgin.Launch`, `OAgin.OpenJK`, `OAgin.ioquake3`, `SDL`, `AndroidRuntime` and native crash messages. This is the remaining evidence needed to determine any device-specific engine startup failure.
