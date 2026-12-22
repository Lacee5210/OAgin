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

## Acceptance gates

- **Pending:** clean-source Python regression suite on the corrected commit.
- **Pending:** thirteen immutable Core restores and complete fourteen-runtime ARM64/16 KB/hash verification.
- **Pending:** RTCW host JVM tests, app Java/Gradle compilation, combined APK assembly, DEX hierarchy and native-Core exclusion checks.
- **Pending:** release publication.
- **Pending:** installation from Core Store and physical Android-device first launch/gameplay, graphics, audio, input and pause/resume validation.

A passing CI package job is not evidence of physical-device gameplay. Do not mark RTCW as device-verified or playable until the device acceptance gates are recorded separately.
