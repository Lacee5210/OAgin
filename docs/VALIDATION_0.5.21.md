# OAgin 0.5.21 validation report — ioquake3 integration

## Automated checks

- Python regression suite: **120/120 passed** (`python3 -m unittest discover -s tests -q`).
- ioquake3 integration tests: **11/11 passed**.
- Host JVM `Ioquake3LaunchPlanHarness`: **10/10 cases passed**.
- Combined APK verifier fixture: all nine engine manifests, declared native-library hashes and engine-asset hashes passed; tampered assets were rejected.
- Synthetic AArch64 ELF verifier fixture: accepted a valid two-library test pair with unique SONAMEs, dependency edge, exported `SDL_main` and 16 KB `PT_LOAD` alignment; missing payload was rejected. This fixture is not engine output.
- Source preparation: source archive SHA-256 pins, safe extraction, Android shared-library target, GLES2 renderer selection and SDL Java/JNI namespace relocation passed.
- `bash -n scripts/*.sh`: passed.
- `python3 -m compileall -q scripts tests tools`: passed.
- Runtime matrix: **1/9**, OpenJK alone has an imported and structurally verified Android ARM64 library set.
- Cross-engine SDL SONAME and Java/JNI package collision check: passed; no declared or present native basename collision.

## Actual build evidence

A clean host Linux Release CMake build of ioquake3 1.36 and the pinned SDL2 sources succeeded. The resulting `Release/ioquake3` is an x86-64 Linux PIE executable. This validates the source changes and host link step only; it is not an Android binary.

## Android build boundary

Android SDK Platform 36, NDK `28.2.13676358`, Android `android.jar` and `adb` are not installed/available in this workspace. The Android builder was tested with the SDK environment removed and exits with the documented missing-SDK error before CMake; it does not generate placeholder `.so` files or success flags. No Android ARM64 library pair, merged APK or device test was produced. The ioquake3 runtime manifest remains fail-closed.

## Data/security checks

The JVM launch-plan harness validates Quake III, Team Arena and OpenArena profiles; rejects external mods; checks required QVM content; and rejects malformed ZIP/PK3 archives, path traversal, case-colliding entries, missing Team Arena base dependencies and paths escaping the private session directory. No commercial game data is bundled.

## Remaining acceptance gates

1. Install Android SDK Platform 36 and NDK `28.2.13676358`.
2. Run `scripts/build_ioquake3_android_arm64.sh` and verify actual ARM64 ELF output.
3. Confirm `libQ3SL.so`, `libioquake3.so`, `DT_NEEDED`, JNI exports and 16 KB segment alignment.
4. Assemble the combined APK and run all native/APK provenance checks.
5. Test Quake III, Team Arena and OpenArena with user-provided game data on physical ARM64 Android hardware; verify renderer, audio, touch controls, pause/resume and process shutdown.

Until those gates pass, ioquake3 is source-integrated but not declared Android-playable.
