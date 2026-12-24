# OAgin 0.5.101 — Quake 4 SurfaceView bounds correction

## Quake 4 / openQ4

- The Quake 4 SDL3 Activity now gives its native SDLSurface explicit MATCH_PARENT width and height layout parameters inside the centered 16:9 OaginGameViewport. This removes reliance on Android RelativeLayout default child parameters.
- The independent Quake 4 source builder applies the same Quake 4-only patch to the pinned SDL 3.4.18 Android Activity before it is packaged.
- The isolated :quake4 process logs the exact installed OAgin version and the actual SurfaceHolder.surfaceChanged() buffer size, measured SurfaceView size, screen origin, parent viewport size/origin, display size and computed buffer aspect ratio.
- The next device log can distinguish the SDL orientation request from the actual GLES surface dimensions. A 16:9 buffer is required before visual acceptance can be claimed.

## Build and compatibility

- App version: 0.5.101 / versionCode 109.
- Reuses the existing independently verified Quake 4 Engine Core and all previously verified engine artifacts.
- No Quake 4 native engine, renderer library or unrelated engine was rebuilt.
- Physical-device rendering acceptance remains pending until gameplay and cinematics are retested and the new surface-geometry log confirms a 16:9 native buffer.
