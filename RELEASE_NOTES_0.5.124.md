# OAgin 0.5.124

## Quake II Enhanced / Q2REPRO Android GLES3 shader compatibility

- The Android Q2REPRO launch now sets `gl_per_pixel_lighting 0` before opening the built-in main menu.
- This disables the upstream work-in-progress per-pixel-lighting effect, which requires `gl_shaders`, while leaving the GLES 3.0 context and normal GLSL shader renderer enabled.
- Adds a startup diagnostic identifying the Android renderer compatibility setting.
- Adds a focused regression test for the CVar, its ordering before `+pushmenu main`, and preservation of the shader renderer.
- This is an APK-owned Java/launch-configuration change. The installed Q2REPRO ARM64 Core and all other verified Engine Cores are reused unchanged.
- App version: **0.5.124** / versionCode **132**.

## Verification boundary

The supplied screenshots show S0001 float/int fragment-shader errors and incomplete black world geometry. The uploaded `oagin.log` is from Quake 4, not Q2REPRO, so it cannot identify the exact failing Q2REPRO shader. Physical-device validation of the new APK remains required; see [the Quake II Enhanced rendering validation record](docs/VALIDATION_QUAKE2_ENHANCED_RENDERING_2026-12-30.md).
