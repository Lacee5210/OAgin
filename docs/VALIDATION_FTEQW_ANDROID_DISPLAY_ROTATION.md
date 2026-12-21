# FTEQW Android landscape rendering — native renderer correction

Date: 2026-12-21  
Installed app at time of evidence: OAgin 0.5.89-debug / versionCode 97 (the renderer correction is packaged in 0.5.90 / versionCode 98)  
Affected game profiles: classic Quake (`quake1`) and Quake I mission packs  
Engine: FTEQW ARM64 / `libftedroid.so`  
Native build toolchain: Android NDK 28.2.13676358

## Latest target-device evidence

The target-device screenshot uploaded on 2026-12-21 shows the Quake 1 menu drawn sideways and compressed against the left side of an otherwise landscape display.

The accompanying `oagin.log` records the affected launch:

- `GAME_LAUNCH_REQUEST gameId=quake1 engineId=fteqw`
- The selected profile is classic Quake (`autoEnhanced=false`) with `id1/pak0.pak`.
- Android reports `displayRotation=1`, `configOrientation=2` and `requestedOrientation=0`.
- The FTEQW Surface is consistently `2388x1080`, including after native startup.
- `System.loadLibrary("ftedroid")` succeeds and `OAGIN_FTEQW_NATIVE_START_RESULT started=true` is recorded.
- The Activity remains in landscape and the engine reaches native-ready.

These facts rule out a portrait-sized Android Surface, a failed Activity hand-off or a failed native-library load as the immediate cause. The image proves that the rendered content itself is rotated; the Android window is not.

The app log does not include FTE's internal CVar diagnostic, so it cannot prove the value of `gl_screenangle` at every renderer entry point. The source inspection below identifies why the earlier manifest-only correction was not sufficient.

## Root cause: the renderer trusted a user-editable CVar

The prior OAgin correction executed the launch manifest's `+set gl_screenangle 0` after the saved user configuration. That fixed the command ordering problem, but it still relied on the CVar remaining at zero for the entire renderer lifetime.

FTEQW uses `gl_screenangle` at multiple independent locations:

| Source file | Renderer responsibility |
| --- | --- |
| `engine/gl/gl_draw.c` | OpenGL 2D projection used by menus, HUD and console |
| `engine/gl/gl_rmain.c` | OpenGL 3D world camera/view matrix, plus HUD refresh after rotated rendering |
| `engine/sw/sw_backend.c` | Software-renderer 2D projection |
| `engine/sw/sw_rast.c` | Software-renderer 3D world camera/view matrix |
| `engine/client/r_2d.c` | Console/HUD virtual-resolution geometry and rotated framebuffer dimensions |

The 3D paths add `gl_screenangle.value` to the world view's roll angle. The 2D paths rotate the projection matrix and swap the calculated virtual display dimensions. Consequently, a saved or later-applied non-zero value can rotate both the game world and the interface even though Android continues to provide a correctly sized landscape Surface.

The previous patch corrected when the manifest command was executed, but did not make the native Android renderer independent of that user-editable value. This is why the sideways image persisted in 0.5.89.

## Native source correction

The Android FTEQW source patch now defines one shared helper in `engine/client/r_2d.c`:

```c
float Oagin_FTE_ScreenAngle(void)
{
#ifdef ANDROID
    return 0.0f;
#else
    return gl_screenangle.value;
#endif
}
```

All renderer paths use this helper instead of reading `gl_screenangle.value` directly:

1. OpenGL `GL_Set2D()` uses the effective angle for the HUD/menu/console projection.
2. OpenGL `R_SetupGL()` uses it for the 3D camera matrix.
3. Software `SWBE_Set2D()` uses it for the 2D projection.
4. Software `SW_R_RenderView()` uses it for the 3D camera matrix.
5. `R2D_Console_Resize()` uses it when computing virtual console/HUD dimensions.
6. The OpenGL HUD refresh decision uses the same effective angle.

On Android, the helper always returns zero because OAgin deliberately fixes the Activity and EGL Surface in landscape. A saved `gl_screenangle 90` value may remain in a user config, but the Android renderer can no longer apply it. Non-Android builds retain the upstream CVar behavior.

A one-time native `Sys_Printf` diagnostic reports that the Android landscape renderer is using an effective zero-degree screen angle. The existing `sys_orientation landscape` policy remains responsible for the Android Activity/Surface orientation; the new helper independently protects the engine's rendering coordinate system.

## Regression coverage

`tools/patch_fteqw_android_source.py` applies the correction only to the temporary extracted FTEQW source tree. It remains idempotent and fails closed if any expected upstream source anchor is missing.

`tests/test_fteqw_android_source_patch.py` now builds representative source fixtures and verifies that:

- The shared helper is inserted exactly once and has an Android-only zero-degree branch.
- The OpenGL 2D projection, OpenGL 3D camera, software 2D projection and software 3D camera all call the helper.
- The console/HUD virtual-resolution calculation also calls the helper.
- The renderer files no longer read `gl_screenangle.value` directly.
- A second patcher run is idempotent.
- An unknown or incomplete upstream source layout is rejected.

The full Python suite is run before native compilation by the isolated-engine workflow.

## Build isolation

Only the FTEQW ARM64 runtime is selected for recompilation, using Android NDK 28.2.13676358 on the repository's Linux self-hosted runner. The build must pass the pinned-source verifier, exact `libftedroid.so` inventory, ELF64/AArch64, Android dependency closure, 16 KB `PT_LOAD` alignment and native manifest provenance checks before publication.

Quake 4, DOOM 3 BFG, GZDoom and every other engine artifact remain unchanged. The APK packaging step after the isolated FTEQW build must restore the new FTEQW artifact and the already verified prior artifacts; it must not invoke any other native engine builder.

## Native build result

Isolated FTEQW-only workflow [#50886566739](https://github.com/Lacee5210/OAgin/actions/runs/50886566739) completed successfully on the self-hosted Linux runner. The clean-source suite passed **537 tests (2 skipped)**. The workflow selected only `Build fteqw (ARM64)`, using Android NDK 28.2.13676358.

The native build linked `libftedroid.so` successfully. The runtime verifier reported ELF64/AArch64, 16 KB `PT_LOAD` alignment and the Android dependency set `libEGL.so, libandroid.so, libc.so, libdl.so, liblog.so, libm.so, libz.so`. The updated FTEQW Core was published as [oagin-engine-fteqw-50886566739](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50886566739): archive size 8,738,985 bytes; SHA-256 `d412fd2ed6152996fb64308b16fb08726d655e51c4343bd0fdf3835114c38b26`.

The application version is bumped to OAgin 0.5.90 / versionCode 98. The package-only manifest points to FTEQW #50886566739; all other engine run IDs are unchanged. Package-only workflow [#50888374760](https://github.com/Lacee5210/OAgin/actions/runs/50888374760) passed the full 13-engine restore and ARM64 native matrix, native SHA-256 attestations, GZDoom asset recheck, Android Gradle/JVM build, Core Host SDK ABI v1 example, FTEQW exact-library/support-asset APK check and 16 KB APK ZIP alignment. OAgin 0.5.90 APK preparation succeeded. Stable GitHub Release `v0.5.90` was created as a draft and its APK/sidecar upload is still in progress at the time of this record; do not mark the Release published until GitHub confirms both uploaded assets.

## Device acceptance

CI and ELF verification do not prove that the rendered image is upright on the physical phone. After installing the APK containing the new FTEQW library, test:

- Classic Quake menu, HUD and 3D gameplay in landscape.
- A Quake I mission pack in landscape.
- A cold start after force-stopping OAgin, so no previous FTEQW process remains.
- The native diagnostic line confirming the effective Android renderer angle is zero.

Do not mark the device test as passed until a fresh screenshot and `oagin.log` confirm the corrected layout on the target device.
