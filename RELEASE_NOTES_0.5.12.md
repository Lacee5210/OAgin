# OAgin 0.5.12 — OpenJK pre-build audit

## Fixed

- Fixed the OpenJK touch FIRE/menu-tap mouse release: SDL receives a zero primary-button state mask on `ACTION_UP`, preventing a held-fire/stuck-button state after touch release.
- Release all synthetic touch keys/buttons before SDL pauses, preventing stuck movement/fire after backgrounding the app.
- Track touch-key ownership per pointer and primary mouse presses with a count, so simultaneous fingers, menu taps and look drags cannot release another finger’s active input. A single pointer owns the movement stick to prevent conflicting WASD updates.
- Preserve the current primary mouse-button mask during look-pointer movement; SDL no longer receives a zero mask while FIRE is held.
- Guard the `singleTask` native host against a second title/profile launch while a different native engine session is already active; the current engine is not replaced in-place.
- Corrected the GL4ES Android CMake option: `-DGBM=OFF` now avoids the upstream GBM/KMSDRM `pkg-config` branch and its desktop Linux dependencies.
- Added a dedicated Android SONAME fallback to `Sys_LoadSPGameDll()` for the Jedi Outcast and Jedi Academy game modules when native libraries are loaded from an uncompressed APK rather than an extracted filesystem path.
- Keep OpenJK's `.pk3`-as-DLL rejection before the Android SONAME loader; this prevents the new Android module lookup from bypassing the existing archive-extension guard.
- Updated the clean-source OpenJK patcher so the game-module fallback is reproduced idempotently from the original uploaded source archive.
- Fixed source-version identification for ZIP-based builds: Gradle now reads the pinned OpenJK source revision from the runtime manifest and passes a short archive identity into CMake; when Git metadata is unavailable, the generated engine version header uses that pinned identity instead of `vUNKNOWN`. The Git probe is quiet in archive builds.
- Replaced a mutable GL4ES first-build resolution with an exact dependency lock for tag `v1.1.6` and commit `c9895df34cd466c23bc60c2bd3db3d87e98fcbe7`. SDL2 remains pinned to 2.32.10 and its verified archive SHA-256.
- Pinned Android NDK `28.2.13676358` consistently in the app/runtime Gradle modules and the native build script. The script rejects an external NDK path that differs from the SDK-selected pinned NDK.
- Tightened build preflight checks for Android SDK Platform 36, Build-Tools 36.0.0, SDK CMake 3.22.1 and Java 17+. The readiness checker no longer treats an unrelated host CMake as an Android SDK CMake installation.

## Validation boundary

- The complete Python project test suite and the OpenJK CMake configure/generate gate are run and recorded in `docs/VALIDATION_0.5.12.md`.
- The CMake gate uses stub SDL2/GL4ES targets: it validates source configuration and target/link metadata, not compilation of the real native dependencies.
- Android SDK/NDK and SDK CMake are not installed in the audit environment. No ARM64 native libraries, APK or device gameplay validation is claimed. Jedi Outcast and Jedi Academy remain unavailable until native build and device verification pass.
