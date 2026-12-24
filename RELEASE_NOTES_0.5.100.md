# OAgin 0.5.100

## Quake 4 gameplay FOV / ultrawide viewport correction

- Apply OAgin's existing centered 16:9 contain viewport to Quake 4's SDL3 Activity, rather than allowing the native SurfaceView to fill an approximately 2.21:1 phone display.
- Keep the SDL SurfaceView and its in-window touch layer in the same measured child layout, with symmetrical black side margins and no image cropping or non-uniform stretching.
- Apply the same SDL viewport patch during future pinned openQ4 source builds so regenerated SDL Java sources cannot lose the fix.
- Add the shared touch-controls dependency and regression checks for the viewport geometry and Q4 builder hook.

## Upgrade notes

Install OAgin 0.5.100 / versionCode 108. Keep the existing Quake 4 Core installed; its seven verified ARM64 libraries and runtime overlay are reused unchanged. No Quake 4 or other native engine rebuild is required.

On a 1536×695 render buffer the expected centered game Surface is 1236×695. Check gameplay, cinematics, camera turning and touch/HUD alignment on the Android device; CI success alone does not establish visual acceptance.
