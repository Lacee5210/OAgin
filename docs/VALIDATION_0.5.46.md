# OAgin 0.5.46 — OpenJK SDL launch failure handling

Date: 2026-12-13  
Android package target: `versionName=0.5.46`, `versionCode=54`

## Evidence in the uploaded log

The uploaded 0.5.44-debug `oagin(1).log` records successful game discovery, private profile staging and hand-off for all three OpenJK launch variants:

- Jedi Outcast single-player (`jko`): 7 files, 626,320,454 bytes staged.
- Jedi Academy single-player (`jka`): 53 files, 1,239,949,312 bytes staged.
- Jedi Academy multiplayer (`jka-mp`): 53 files, 1,239,949,312 bytes staged.

Every variant reaches `ENGINE_ACTIVITY_HANDOFF`. The main-process log ends without any `:openjk` SDL lifecycle events, so the original log cannot identify which SDL library or native entry point fails on the device.

## Confirmed source-level defect

`OpenJkSdlActivity.onCreate()` previously logged `mBrokenLibraries` after `super.onCreate()` but continued into `SDLActivity.nativeSetenv()` even when SDL had already failed to load one or more shared libraries. In that case the JNI function may be unavailable because the SDL/OJK2 library itself is the failed library. Calling it after the SDL error dialog can trigger a secondary `UnsatisfiedLinkError` and mask the first load failure.

## Implemented corrections

- Stop the OpenJK SDL host immediately when `mBrokenLibraries` is true. No environment JNI calls, touch overlay setup or native main startup are attempted after the base SDL host reports a load failure.
- Preserve SDL's original library-load or SDL C/Java version mismatch in `mBrokenLibrariesError` and record it in `OAgin/Logs/oagin.log`.
- Catch and record `RuntimeException` or `LinkageError` from the base SDL `onCreate()` before returning a clear diagnostic view.
- Add `OpenJkDiagnostics` for the separate `:openjk` process. It appends to shared `/storage/emulated/0/OAgin/Logs/oagin.log` when Android all-files access is granted, and to the app-private `files/oagin/Logs/oagin.log` fallback otherwise.
- Record the launch gate, selected library arrays, SDL loader errors, surface readiness, resolved main shared object, argument count, JNI environment setup, native `SDL_main` entry/return, and pause/resume/destroy lifecycle markers.
- Add regression tests ensuring failed SDL library loading returns before the first `nativeSetenv()` call and that diagnostics write the OpenJK lifecycle to `oagin.log`.

## Native build isolation

This is a Java/Android Activity lifecycle and diagnostics hotfix. No OpenJK C/C++ source, native `.so`, runtime manifest or independently built per-engine artifact is rebuilt. The APK package workflow must restore the previously verified ARM64 motor artifacts and assemble only the application package.

## Validation status

- Repository source tests: added in the 0.5.46 hotfix; CI result pending.
- Android Gradle package build, 11-engine inventory and APK 16 KB alignment: pending for this commit.
- Physical-device gameplay: pending. The uploaded log proves successful app-side staging and hand-off, not successful SDL/native startup. The exact native failure remains unknown until the new isolated-process events are collected.
- If the next log ends at `OPENJK_NATIVE_MAIN_ENTER` without `OPENJK_NATIVE_MAIN_RETURN`, collect Android logcat as well: a native signal/abort cannot be caught by the Java logger.

## Device validation checklist

1. Install OAgin 0.5.46 over 0.5.44.
2. Launch Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP separately.
3. Inspect `OAgin/Logs/oagin.log` for each `OPENJK_*` sequence and its first `ERROR` event.
4. Confirm each title reaches its own menu/gameplay before marking that variant playable.


## Clean-source package regression and correction

The first 0.5.46 package attempt passed the 310-test Python suite, restored all ten isolated engine artefacts plus Xash3D, verified the eleven-engine ARM64 matrix and SHA-256 inventories, then failed at `:openjk-runtime:compileDebugJavaWithJavac`: `OpenJkSdlActivity` referenced `SDLActivity.mBrokenLibrariesError`, but the field was absent in the freshly imported SDL Java source.

Root cause: `scripts/bootstrap_openjk_android_dependencies.sh` invokes `tools/import_openjk_sdl_java.py` during every clean package build. That importer replaces the checked-in SDLActivity source with pristine SDL 2.32.10 files and only reapplies the existing fullscreen/touch patch. The earlier hand-edited diagnostics in the checked-in copy were therefore not part of a reproducible clean build.

Correction: a dedicated, version-anchored and idempotent `tools/patch_openjk_sdl_diagnostics.py` is now invoked immediately after SDL Java import. It re-adds the original-error field, logs failed library loads and SDL version mismatches, and marks native `SDL_main` entry/return. Its regression fixture runs the patch twice against a clean upstream-shaped SDLActivity and verifies that the changes are applied once.

The first patcher regression-fixture run exposed a test-harness issue: the synthetic Java fixture contained literal backslash-n sequences rather than actual source newlines. The fixture now writes genuine newline-separated Java source and exercises the patcher's first and second (idempotent) passes. This was a Python test-fixture correction, not an SDL source or native-engine change.

The 0.5.46 package run must be repeated. The previous failure happened before APK assembly and release upload; no 0.5.46 APK was published by that run. Native engine artefacts were all restored and verified successfully and remain reusable without native recompilation.

## Release-upload failure and retry correction

The 0.5.46 APK build, DEX/native payload checks, 11/11 motor matrix and 16 KB alignment all passed in workflow [49134098515](https://github.com/Lacee5210/OAgin/actions/runs/49134098515). The publish script created the draft release but received `HTTP 408 Request Timeout` while uploading the approximately 484 MB APK. No 0.5.46 APK asset was published by that attempt.

The publisher is being updated to stream the APK from disk with an explicit content length, reuse the existing draft release on retry, retry transient HTTP 408/425/429/5xx errors and check release metadata before retransmitting a file that GitHub may already have accepted. The package workflow is configured to trigger when this publisher script changes. This is a release-upload-only correction: the APK and independently built native engine artifacts do not need source or native recompilation.
