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


## CI follow-up

- Fixed the SDL 3.4.18 Java patcher's upstream method anchor after the #1171 clean-source test exposed a whitespace mismatch.
- Strengthened the regression test for exact helper import/method/native JNI call counts.
- No native engine source or Engine Core artifacts changed; all thirteen verified ARM64 artifacts are reused.
- Final APK validity remains pending the fresh package workflow.
