# OAgin 0.5.93

## Android touch and menu input fixes

- Separate SDL relative-mouse mode from actual cursor visibility so the gameplay touch HUD is hidden while an SDL menu cursor is visible.
- Route menu taps through a final absolute cursor movement followed by the click, preventing stale-position activation.
- Prevent short gameplay look gestures from generating unintended menu clicks.
- Synchronize Outlast's Activity-owned touch overlay with SDL cursor state and release synthetic key/mouse inputs when the overlay is hidden.
- Keep SDL host patching idempotent and compatible with the supported SDL2/SDL3 import paths.

## ARM64 package

This is an APK-side Java/input integration update. It reuses the already verified per-engine ARM64 Core artifacts; it does not request native engine rebuilds. The APK release includes the versioned ARM64 debug APK and its SHA-256 sidecar.
