# OAgin 0.5.53 — DOOM 3 BFG launch and game-data import (development candidate)

> Development notes for versionCode 61 / versionName 0.5.53. This is not a published APK or a claim of device-playable BFG support. The combined package-only workflow and a physical-device launch test are still required.

## DOOM 3 BFG Edition

- Replace the metadata-only BFG registry entry with a dedicated, fail-closed Doom3BfgRuntimeAdapter.
- Add a Game Library profile launch route to the OAgin-owned BFG Activity in the isolated :doom3bfg process.
- Import the complete user-owned base/ directory into an app-private profile directory. Do not unpack .resources archives or bundle any commercial game data.
- Validate all staged .resources containers against the pinned RBDoom3BFG 1.4.0 resource format before replacing the previous successful import.
- Use a separate game-incoming-next/ staging directory and game-incoming-previous/ rollback directory. If staging, validation or promotion fails, preserve/restore the last successful import. The next import also recovers a process stop between the directory renames before cleaning stale staging state.
- Keep savegames, configuration, screenshots and logs in separate app-private user-data directories.
- Keep external mods and multiplayer disabled.

## Validation added

- JVM launch-plan tests use synthetic metadata-only .resources files; no retail game content is committed.
- Package-stage host verification checks the isolated Activity, JNI declarations, callback surface, touch-control bridge, app registry/launch path, resource importer and exact ARM64 native-library hashes.
- The final APK verifier checks the source-host SHA-256 manifest, the packaged BFG provenance manifest, the native library inventory and extracted native library checksums.
- The BFG native bundle remains pinned to isolated run #130 / 49367346653. Quake 4 remains pinned to isolated run #120 / 49219816681. The package-only workflow restores both existing Releases and must not run either native compiler.

## Still pending

- The current branch's 0.5.53 Python regression and package-only Android/Gradle/APK workflows must complete successfully.
- Install the exact resulting APK on a physical ARM64 Android device. Validate import from a complete, user-owned BFG installation, Activity startup, GLES3 renderer, sound, touch input, keyboard, pause/resume, title/menu, campaign load and save/load.
- Until device validation is recorded, describe the state as runtime package verified / device smoke pending, not playable on device. Keep androidDeviceSmokeTested=false.
