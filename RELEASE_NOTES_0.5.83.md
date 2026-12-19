# OAgin 0.5.83

- Add transactional per-profile caching for Quake 4 and DOOM 3 BFG game data. Unchanged imported files are reused instead of copied from SAF every launch; incomplete cache refreshes preserve the last committed data directory.
- Cache the successful Quake 4 PK4 central-directory validation and DOOM 3 BFG resource-container validation against the cached private file inventory.
- Add preparation progress feedback during first-time staging, with the current file and copied data size.
- Add a DOOM 3 BFG startup overlay dismissed by the first native Q3E game-state callback and a Quake 4 SDL startup overlay dismissed by the first native SDL window-title callback.
- Keep Quake 4 and BFG Core artefacts independent. Package only the app-side Java/Activity/validation changes; do not rebuild either engine or any other engine.
- App version: 0.5.83, versionCode 91.
- Physical-device verification of repeat-launch timings, splash dismissal, rendering, audio, input and pause/resume remains pending.
- Cache the large Quake 4 Core overlay verification and the Q4/BFG native-library hash checks by immutable Core/build identity plus file metadata. First-run and changed-file paths still perform full SHA-256 verification; an evicted cache causes a safe full recheck.

## Validation status (2026-12-19)

The complete Python regression suite, all 173 Android app JVM unit tests, Java/Kotlin compilation and shell syntax checks passed on PR #29. Combined ARM64 APK packaging is still pending while the workflow restores the existing verified engine artefacts. This candidate has not yet been confirmed on a physical Android device.

## Package validation correction (2026-12-19)

The first package workflow restored the verified Core artefacts and native hash matrix, but Gradle compilation caught that the Quake 4 Core archive overwrote the current SDL Java bridge with an older source copy. The package workflow now restores the checked-out SDL Java host after extracting Core artefacts and verifies both loading-screen callbacks. A fresh package run is required; no APK from the failed attempt is distributed.
