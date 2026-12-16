# OAgin 0.5.62 — DOOM 3 BFG duplicate-launch staging guard

## DOOM 3 BFG Edition

- Fix the duplicate-launch race exposed by the 0.5.61-debug device log.
- Reject repeated BFG Play requests while the current profile is being staged and handed to the isolated Activity.
- Emit `BFG_DUPLICATE_LAUNCH_IGNORED` when a repeated request is suppressed.
- Prevent a queued request from clearing the shared profile `game-incoming/` tree while the first Activity is opening it.
- Add a regression test that requires the guard to execute before the single-thread staging executor.
- Keep BFG device readiness false until the next test confirms the primary resource file, Activity data validation, native initialization, renderer/menu, audio and gameplay.

## GZDoom and native engine artifacts

- Preserve the user-confirmed working GZDoom runtime from OAgin 0.5.60 / native build 49753493713.
- Reuse the immutable BFG ARM64 Release #130 and Quake 4 #120 artifacts.
- No native engine source, native library, NDK configuration or per-engine build ID is changed in this update.
- The APK packaging workflow restores and verifies the existing engine releases; it must not invoke a native engine builder.

## Package and validation boundary

- App version: versionCode 70 / versionName 0.5.62.
- Latest stable before this candidate: OAgin 0.5.61 at https://github.com/Lacee5210/OAgin/releases/tag/v0.5.61. Do not report 0.5.62 as released until CI completes Gradle, DEX, native inventory, SHA-256 and 16 KB APK alignment checks and publishes the versioned asset.
- BFG remains device-unverified after the 0.5.61 log showed a pre-native missing-file failure.
- GZDoom remains user-confirmed working on HONOR CRT-NX1 / Android 15 (API 35) with OAgin 0.5.60.
