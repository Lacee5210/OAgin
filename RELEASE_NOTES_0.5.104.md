# OAgin 0.5.104 — Quake 4 touchscreen menu and gameplay input

## Quake 4 / openQ4

- Attaches OAgin's shared transparent touch-control overlay above the SDL3 SurfaceView.
- Menu taps now route absolute mapped cursor position and primary mouse down/up through SDL3's existing native input bridge.
- Gameplay virtual movement/action keys and relative look/FIRE/AIM are routed through native SDL key/mouse input.
- SDL3 relative-mouse and visible/hidden cursor changes synchronize the overlay's menu/gameplay state.
- Releases held virtual keys and buttons when the Quake 4 Activity pauses.
- Adds an idempotent source patcher so future pinned SDL3 imports retain the input integration.

## Build and verification

- App version: 0.5.104 / versionCode 112.
- Quake 4 Core #281 (`51810279726`) reused unchanged.
- All other verified Engine Core artifacts reused unchanged.
- Package-only ARM64 APK build; no native engine compilation selected.
- CI runs Quake 4 runtime and shared touch-controls JVM tests before packaging.
- Device acceptance still requires menu tap, single-player map entry and gameplay control tests on the HONOR CRT-NX1.
