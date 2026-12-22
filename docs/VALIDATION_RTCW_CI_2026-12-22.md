# RTCW package-only CI validation — 2026-12-22

## Observed failure

The package-only workflow [#1057](https://github.com/Lacee5210/OAgin/actions/runs/51068262686) completed the artifact-selection job successfully, then stopped at **Run clean-source regression suite before restoring native artifacts**. It ran 563 Python tests and reported 8 failures, 6 errors and 2 skipped tests. Android SDK setup, Gradle host compilation, combined APK assembly, APK verification and release publication did not run.

This is downstream of the already successful isolated RTCW Core build [#51065013897](https://github.com/Lacee5210/OAgin/actions/runs/51065013897). That immutable Core release remains pinned in `.oagin-engine-artifact-runs.json`; this repair does not rebuild or replace it.

## Root causes corrected in the regression suite

1. **APK verifier fixture omitted RTCW DEX classes.** The fixture previously contained GZDoom and Yamagi host classes only. The real APK verifier now checks the RTCW Activity/SDL class hierarchy as well, so the synthetic DEX fixture now models `RtcwLaunchActivity`, `RtcwSdlActivity` and `com.oagin.rtcw.sdl.SDLActivity` with their required direct superclasses. No production verifier check was weakened.
2. **Runtime matrix expectations were stale.** The normal source audit now has twelve runtime entries after RTCW integration; the complete package matrix has fourteen entries when Quake 4 and DOOM 3 BFG are included. Updated stale 11-runtime expectations in Chocolate Doom, ioquake3 and Yamagi tests.
3. **Package workflow step labels were stale.** The restore workflow now validates/restores thirteen independently published Core artifacts. Tests now reference the actual thirteen-artifact step labels and fourteen-runtime matrix step.
4. **Launch-route assertions were stale.** The new RTCW route adds one cached staging path and one launch-loading path. Updated the expected source counts without changing launch or cache implementation.
5. **RTCW workspace-preservation expectation was stale.** The isolated-engine checkout deliberately avoids cleaning the RTCW persistent source/cache workspace and uses the RTCW-specific shallow fetch rule. Updated the assertion to protect that behavior.
6. **Launch-progress callback count was stale by one.** The RTCW route added a progress-listener call site. The source has 17 call sites plus its method declaration, so the exact textual count is 18; the assertion now checks 18 without touching `MainActivity.java`.

## Preserved build boundaries

- `.oagin-build-engine-matrix` remains `engine=package`.
- The thirteen run IDs in `.oagin-engine-artifact-runs.json` remain unchanged.
- RTCW native libraries remain in the independent Core release. The APK-owned RTCW module keeps empty native-library and asset source sets.
- The combined APK verifier continues to reject all six RTCW-specific Core libraries and any `assets/rtcw/` content from the APK.
- No native engine source, binary, NDK configuration or build script is changed by this correction.


## #1059 result — exact Gradle bootstrap failure and correction

Package run #1059 passed the clean-source suite (563 tests, 2 skipped), selected and validated all thirteen immutable engine run IDs, restored the thirteen Core packages, passed the full 14/14 ARM64 runtime matrix, and completed native SHA-256 attestation. GZDoom support assets and the verifier-only RTCW Core mirror also passed their checks.

The only failure was Gradle task :rtcw-runtime:bootstrapRtcwAndroidSources. The packaging workspace had no existing RTCW source checkout, so bootstrap_rtcw_android_dependencies.sh took its first-setup fallback and called the pinned upstream setup.sh. That script applied the entire upstream 0002-android-main.patch, including the legacy Android SDL_AndroidGetExternalStoragePath() block that creates an external-storage main directory. The prior OAgin preparer inserted a private-path validation guard but did not replace that old block.

The correction now removes only the complete, structurally recognized upstream Android block after validating its expected comments and fs_basepath/fs_homepath anchors. It then checks OAgin's private fs_basepath and fs_homepath arguments after argv construction and before Com_Init. An unknown or malformed block is rejected without changing the source. Renderer and joystick defaults are already passed by RtcwLaunchPlan; the Core loader and separate native Core packaging remain unchanged.

## Acceptance gates

- **Passed in #1059:** clean-source Python regression suite (563 tests, 2 skipped).
- **Passed in #1059:** thirteen immutable Core restores, complete fourteen-runtime ARM64/16 KB matrix and native SHA-256 attestation.
- **Pending after the private-path bootstrap correction:** RTCW host JVM tests, app Java/Gradle compilation, combined APK assembly, DEX hierarchy and native-Core exclusion checks.
- **Pending:** release publication.
- **Pending:** installation from Core Store and physical Android-device first launch/gameplay, graphics, audio, input and pause/resume validation.

A passing CI package job is not evidence of physical-device gameplay. Do not mark RTCW as device-verified or playable until the device acceptance gates are recorded separately.
