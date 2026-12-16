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

- 0.5.60 is the latest stable APK until the 0.5.61 package-only workflow passes and publishes.
- The 0.5.60 device log proves BFG data staging, Activity/JNI setup, valid Surface, init(ready=true) and native thread creation, but not GLES renderer initialization or menu/gameplay.
- BFG remains device-unverified. The next 0.5.61 device test should leave BFG active for at least 30 seconds and capture the new heartbeat/native output records.
