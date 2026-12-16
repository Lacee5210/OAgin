# OAgin 0.5.61 — BFG startup diagnostics and GZDoom device validation

## GZDoom

- Mark the GZDoom runtime as user-confirmed working in the published 0.5.60 APK on HONOR CRT-NX1 / Android 15 (API 35).
- Record the immutable GZDoom ARM64 native Release from isolated run 49753493713 as the tested runtime.
- No native GZDoom rebuild is included in this update.

## DOOM 3 BFG Edition

- Add periodic native stdout/stderr file metadata snapshots (existence, byte size, last-modified time and monitor read offset).
- Add Activity/native-thread/surface/window-focus heartbeat records to distinguish a stalled renderer from Activity pause/focus changes.
- Record Q3E audio initialization outcomes and native game-state transitions.
- Forward Q3E native backtrace callback details into the isolated BFG diagnostics log.
- Preserve the existing VFS-key semantics, full base/ staging, path confinement and symlink protections.
- Reuse the immutable BFG ARM64 native bundle from run 49367346653; no BFG native engine rebuild.

## Validation boundary

- OAgin 0.5.61 was published as the stable GitHub Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.61.
- The 0.5.60 device log showed BFG data staging, Activity/JNI setup, valid Surface, init(ready=true) and native thread creation, but not GLES renderer initialization or menu/gameplay. The 0.5.61 device retest then exposed a duplicate-launch staging race before native initialization.
- BFG remains device-unverified. The next package candidate (0.5.62) adds a guard against duplicate BFG Play requests. The following device test must confirm the staged primary resource survives Activity startup, then remain active for at least 30 seconds and capture renderer/menu, audio, game-state and native-output evidence.


## Published package verification

- Package workflow [49765062449](https://github.com/Lacee5210/OAgin/actions/runs/49765062449) completed successfully, including all 13 engine runtime checks, Java/Gradle assembly, final DEX/native/APK verification and 16 KB alignment.
- APK: `OAgin-v0.5.61-Android-ARM64-debug.apk` (1,004,617,851 bytes).
- SHA-256: `3ba5d3c976a57db8fe1fcba562c8d010b733465f8ed830da8c1659889025a985`.
- Published Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.61.
- All native engine assets were restored and verified; no engine compilation was run in the package job.
