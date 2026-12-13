# OAgin 0.5.41 — Jedi Outcast Multiplayer catalogue and launch diagnostics

## Fixed

- Added a dedicated **Jedi Knight II: Jedi Outcast Multiplayer** row to the Library. The exact Outcast product ID in `assets0.pk3` detects the same legitimate data for both Jedi Outcast SP and the new multiplayer catalogue row.
- The current OpenJK Android runtime provides Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP; it does not contain a Jedi Outcast MP client. The new JK2 MP entry is intentionally catalogue-only and cannot display a PLAY button.
- Library and game-detail launch gates now verify that the selected engine actually supports the selected game ID. A structurally verified engine package is no longer enough to expose PLAY for an unsupported mode.
- Direct launch from the Library now respects the selected compatible profile/engine from the Mods tab instead of silently reverting to the game's primary catalogue engine.
- Java-side staging and Activity hand-off failures are written to Android logcat under `OAgin.Launch` and shown with their returned error details.
- OpenJK and ioquake3 SDL Activities now log the native library set, main shared object, SDL broken-library state, process ID and Activity lifecycle under `OAgin.OpenJK` / `OAgin.ioquake3`.
- Launch success text now reports only that Android accepted the Activity request. It does not claim that native gameplay was confirmed.

## Runtime reuse

- The FTEQW, OpenJK and GZDoom ARM64 binaries are restored from their existing individually verified Release assets.
- No native engine source was rebuilt for these Java/catalogue fixes.

## Validation and release

- Published as [GitHub Release v0.5.41](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.41).
- APK: [OAgin-v0.5.41-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.41/OAgin-v0.5.41-Android-ARM64-debug.apk), 483,581,805 bytes.
- SHA-256: `676b2c13fe75d1b72f3ddeaf7b11e8d6b38677cdb9e665457b83b9c11ee03dca`.
- Python regression suite: 282 passed, 2 skipped. The package workflow and targeted JVM test classes, eleven-engine matrix, native hash attestation, APK content and 16 KB checks all passed.
- Validation detail: [docs/VALIDATION_0.5.41.md](docs/VALIDATION_0.5.41.md).

A native process can still crash after Android accepts an Activity request; that failure cannot be caught by the launcher process. Confirming real gameplay requires installation and testing on the target Android device with the new logcat markers. Physical-device launch testing remains pending.
