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

## Validation boundary

- Static package/provenance verification and Java/Python regression tests are required before the new APK is published.
- A native process can crash after Android accepts an Activity request; that failure cannot be caught by the launcher process. Confirming real gameplay still requires installation and testing on the target Android device with the new logcat markers.
