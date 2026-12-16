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

## Device-test follow-up — 2026-12-16

The 0.5.62 device log shows that the duplicate-launch correction is effective. BFG stages and validates the expected game data, creates its Activity/Surface, loads the native library, returns `ready=true` and starts a native thread. Its stdout then stops after the `AudioTrack:` callback-listing header. No renderer/menu/audio/game-state event or BFG heartbeat follows. The log alone cannot prove whether the isolated process crashed or became unresponsive; see the 0.5.63 process-exit diagnostics.

## Package and validation boundary

- App version: versionCode 70 / versionName 0.5.62.
- Published stable Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.62.
- Package workflow 49771068919 completed all Gradle, DEX, native inventory, SHA-256 and 16 KB APK alignment checks. APK size: 1,004,618,227 bytes; SHA-256: `4edbb81af90f059d6a52dc1118a0e2e929e077b19f7fa354389a869c2fe9f83a`.
- The 0.5.62 device log confirms staging and native-thread startup but still no renderer/menu/gameplay. BFG remains device-unverified; the next 0.5.63 candidate adds Android process-exit diagnostics.
- GZDoom remains user-confirmed working on HONOR CRT-NX1 / Android 15 (API 35) with OAgin 0.5.60.
