# OAgin 0.5.105 — Quake 4 native touchscreen pass-through

## Quake 4 / openQ4

- Removes the generic Java touch overlay that intercepted SDL3 finger events before they reached openQ4's native Android touch path.
- Restores direct Android finger delivery through `SDLSurface.onTouch()` → `SDLActivity.onNativeTouch()` → native SDL3 `SDL_EVENT_FINGER_*` routing.
- Maps centered 16:9 SurfaceView coordinates into the full Activity/SDL window using the measured screen-origin offset (HONOR CRT-NX1: x=234 in a 2388×1080 window).
- Adds down/up/cancel diagnostics with raw and normalized native-window coordinates.
- Adds six pure-Java coordinate-mapping regression tests and an idempotent SDL3 surface patcher.

## Build and verification

- App version: 0.5.105 / versionCode 113.
- Quake 4 Core #281 (`51810279726`) reused unchanged.
- All other verified Engine Core artifacts reused unchanged.
- Package-only ARM64 APK build; no native engine compilation selected.
- Device acceptance still requires menu tap, single-player map entry and native Android gameplay touch controls on the HONOR CRT-NX1.
