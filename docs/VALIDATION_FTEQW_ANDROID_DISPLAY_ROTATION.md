## 2026-12-29 — 0.5.122 gameplay-state succeeds, but HUD is not composited

The target-device 0.5.122 screenshot still shows no virtual controls. The accompanying `oagin.log` narrows the failure: FTEQW starts on a stable 2388x1080 landscape Surface, `FTEQW_TOUCH_HUD_SYNC_STARTED` is recorded, and the native state poll transitions through `gameplay=true`. The control view is attached in Java source, yet the screenshot contains no HUD.

The remaining defect was the type and Z-order of the renderer surface. `FTENativeActivity.onCreate()` used `getWindow().takeSurface(this)`, then placed the native game renderer on the Activity window Surface. Android's `Window.takeSurface()` contract says that the View hierarchy no longer draws into that Activity Surface. The shared OAgin HUD is a normal View in a FrameLayout, not a child of the native renderer; it could receive input/state changes without being composited above the game image.

The fix replaces the window-owned Surface with `NativeContentView extends SurfaceView`. The FTEQW Activity now registers itself as the SurfaceView holder's `Callback2`, sets the same RGB_565 format on the holder, and keeps the existing deferred landscape-start, native startup, surface attach/detach and orientation enforcement. The normal Activity window remains available for drawing. The OAgin HUD is added above the SurfaceView, explicitly marked visible, and brought to the front.

New diagnostics distinguish each part of the visibility path: `FTEQW_RENDER_SURFACE_HOST`, `FTEQW_TOUCH_HUD_LAYOUT` and `FTEQW_TOUCH_HUD_DRAWN`. The last marker is emitted only after the actual gameplay `onDraw()` callback runs with a non-zero view size. The source regression tests verify the holder callback and overlay ordering, and reject `Window.takeSurface()`. The upstream hardener was also updated to preserve the SurfaceView architecture.

OAgin 0.5.123 / versionCode 131 is the package-only candidate. It reuses FTEQW Core #52620509461 and all other verified Engine Cores unchanged. Device acceptance remains pending until the movement stick, look surface and action controls are visibly drawn and usable in the 3D game, while menu cursor taps continue working.

## 2026-12-29 — OAgin 0.5.122 published; gameplay HUD device retest pending

The APK-owned FTEQW lifecycle correction was packaged in stable [OAgin 0.5.122](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.122), versionCode **130**. Package-only workflow [#52628063287](https://github.com/Lacee5210/OAgin/actions/runs/52628063287) succeeded. Its clean-source gate passed **660 tests (2 skipped)** and Quake 4 host unit tests passed.

The package restored all thirteen independently built Core artifacts and reused every verified Core unchanged. The fourteen-runtime ARM64 matrix and complete native-library SHA-256 inventories passed. The APK contains **52 declared ARM64 native libraries**; ELF dependency/SONAME checks and Android 16 KB ELF plus APK ZIP alignment passed. No native engine was rebuilt in this package workflow.

APK: `OAgin-v0.5.122-Android-ARM64-debug.apk` (211,860,617 bytes). SHA-256: `4feb7d32d4929288bdd899e6a47b8a981044ebe45d3c4c5996f2959f7f2c9f93`. The [checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.122/OAgin-v0.5.122-Android-ARM64-debug.apk.sha256) is included in the Release.

The fix starts FTEQW's 150 ms `wantrelative()` polling after deferred landscape native startup and Surface attachment, so the shared HUD can switch from menu mode to gameplay mode. **Physical-device acceptance remains pending.** Install 0.5.122, force-stop OAgin, cold-launch classic Quake, then verify the left movement stick, right look region and FIRE/AIM/JUMP/CROUCH/RELOAD/USE controls appear in the 3D game. Confirm that menu cursor taps still work and the HUD hides in menus. Capture a fresh screenshot and `oagin.log`.

## 2026-12-29 — 0.5.121 orientation passed; gameplay HUD failure identified

The target-device screenshot confirms the previous orientation fix: the Quake 1 3D world is upright in landscape and menu cursor taps are working. However, the shared OAgin movement and action controls are absent after entering gameplay.

Source inspection found that the FTEQW Activity starts its 150 ms `wantrelative()` gameplay-state poll from `onResume()`. In the corrected deferred-start flow, `onResume()` can run before the landscape Surface is created; the poll then exits because `nativeStarted` is still false. The later `surfaceChanged()` path starts the engine but did not restart the poll, leaving `OaginTouchControlsView` in menu mode and invisible for the game session.

OAgin 0.5.122 fixes this by starting the poll after successful native startup and Surface attachment, and on later Activity resumes. It adds diagnostics for poll startup and gameplay-state transitions. The native `wantrelative()` signal remains authoritative to preserve menu cursor behaviour. This is Java/package-only: FTEQW Core #52620509461 and all other verified Engine Cores are reused unchanged.

Physical-device acceptance for 0.5.122 requires the movement stick, look surface and action buttons to appear in gameplay, allow movement/look/fire/jump/use, disappear in menus, and preserve working menu cursor clicks. Capture a new screenshot and `oagin.log`.

## 2026-12-29 — OAgin 0.5.121 published; physical-device Quake 1 retest pending

The GLES-only FTEQW Core build [#52620509461](https://github.com/Lacee5210/OAgin/actions/runs/52620509461) and package-only workflow [#52621366605](https://github.com/Lacee5210/OAgin/actions/runs/52621366605) both completed successfully. The package workflow passed **659 source regression tests (2 skipped)** and the Quake 4 Android host unit tests. It restored all thirteen independently built ARM64 engine artifacts, reused every verified Core except the newly published FTEQW version, and did not rebuild any native engine.

The full fourteen-runtime matrix, native-library SHA-256 inventories, ELF dependency/SONAME checks and Android 16 KB ELF plus APK ZIP-alignment verification passed. The APK contains **52 declared ARM64 native libraries**. The Core Host SDK ABI v1 example also passed its export and 16 KB alignment checks.

Stable [OAgin 0.5.121](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.121) / versionCode **129** is published.

APK: `OAgin-v0.5.121-Android-ARM64-debug.apk` (211,859,713 bytes). SHA-256: `043ae50f4d4b9e5f78ab2b3e58ab397039a0f50ac0782014fc9e77298ce2d919`. The [APK checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.121/OAgin-v0.5.121-Android-ARM64-debug.apk.sha256) is included in the Release.

The packaged FTEQW Core is [oagin-engine-fteqw-52620509461](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52620509461). Its Android compile-command verifier passed with `ANDROID` and `GLQUAKE`, and without `VKQUAKE`; the native Core is ELF64/AArch64 and passes 16 KB `PT_LOAD` alignment and dependency checks.

**Physical-device acceptance remains pending.** Install OAgin 0.5.121, force-stop OAgin, cold-launch classic Quake, and verify that the menu, HUD and 3D world are all upright in landscape. The successful CI and package checks prove the selected GLES backend is built and packaged; they do not prove the final rendered output on the target phone. Record a fresh screenshot and `oagin.log` before closing the issue.


## 2026-12-29 — FTEQW GLES-only ARM64 Core built and published

The isolated-engine workflow [#52620509461](https://github.com/Lacee5210/OAgin/actions/runs/52620509461) completed successfully from source commit `f546b69de56a7dadf761b6b6f4cddd8eacf2af64`. The source and regression gate passed **659 tests (2 skipped)**. Only the FTEQW ARM64 engine was rebuilt.

The build-time `compile_commands.json` verifier passed: `engine/gl/gl_viddroid.c` compiled with `ANDROID` and `GLQUAKE`, and no FTEQW compile command contained `VKQUAKE`. The patcher also reported that the Android GLES-only backend and Vulkan removal persisted. The native output linked as `libftedroid.so` and passed ELF64/AArch64 verification, 16 KB `PT_LOAD` alignment and dependency-closure checks.

The immutable Core was published as [oagin-engine-fteqw-52620509461](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52620509461). Archive: `OAgin-ARM64-fteqw-52620509461.tar.gz`, 8,345,058 bytes; SHA-256: `770c7a5238d7f899d0e2043dba480418171f61db926a6c8ad3261b6eb81f17a0`.

The artifact manifest now points to this new FTEQW Core, and the engine matrix is switched to `engine=package` for OAgin 0.5.121 / versionCode 129. The next APK workflow must restore this Core and reuse every other verified ARM64 Core unchanged. Physical-device Quake 1 orientation acceptance remains pending until the 0.5.121 APK is installed and cold-launched.


## 2026-12-29 — 0.5.120 device retest: Android Vulkan priority bypasses the GLES landscape fix

The user-installed OAgin 0.5.120 still shows Quake 1 rotated by 90 degrees. The uploaded `oagin.log` confirms that Core #52574593677 was installed, the classic Quake profile launched, `libftedroid.so` loaded successfully, and FTEQW attached to a stable 2388x1080 landscape Surface. This is a confirmed device failure of 0.5.120; the previous `__ANDROID__` CVar fix did not correct the active rendering path.

The pinned upstream FTEQW CMake logic adds `VKQUAKE` when Vulkan headers are found and explicitly adds it again in the Android platform branch. The Android Vulkan renderer advertises priority 3 in `engine/gl/gl_viddroid.c`, while GLES2 advertises priority 2. Thus, on a device with Vulkan support, FTEQW prefers a renderer that the prior landscape patch did not modify. OAgin's FTEQW Android integration requires OpenGL ES 2.0, so the Android target must not compile the Vulkan renderer.

The new FTEQW-only source fix removes `VKQUAKE` from the final Android `FTE_DEFINES` list after upstream feature detection, retaining `ANDROID` and `GLQUAKE`. CMake exports `compile_commands.json`; `tools/verify_fteqw_android_backend.py` rejects any FTEQW compile command containing `VKQUAKE` and requires both `ANDROID` and `GLQUAKE` on `engine/gl/gl_viddroid.c`. The source regression fixture starts with an upstream-like CMake configuration where Vulkan is enabled globally, then verifies that the Android branch removes it before the native target.

Only FTEQW ARM64 is selected for recompilation. The target application version is OAgin 0.5.121 / versionCode 129; the existing 0.5.120 release remains the current stable APK until the new isolated Core build and package-only APK verification complete. Physical-device acceptance remains pending until 0.5.121 is installed and Quake 1 is cold-launched successfully.



## 2026-12-29 — OAgin 0.5.120 package published; physical-device acceptance pending

The corrected FTEQW ARM64 Core was restored into the combined package from the independently published immutable Release asset; the package workflow did not rebuild any engine. Package-only workflow [#52575304329](https://github.com/Lacee5210/OAgin/actions/runs/52575304329) completed successfully and published stable [OAgin 0.5.120](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.120), versionCode **128**.

APK: `OAgin-v0.5.120-Android-ARM64-debug.apk` (212,283,913 bytes). SHA-256: `f34540a8591cf7a5e3d47982676645c8255058f2287af7d17c05ce9ef1125fe1`. The [APK checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.120/OAgin-v0.5.120-Android-ARM64-debug.apk.sha256) is included in the Release.

The package workflow passed **658 source regression tests (2 skipped)** and the Quake 4 Android host unit tests. It restored the new FTEQW Core #52574593677 and all other independently verified engine artifacts, then passed the full fourteen-engine ARM64 inventory, per-library SHA-256 provenance, dependency/SONAME checks and Android 16 KB ELF load-segment plus APK ZIP-alignment verification. The Core Host SDK ABI v1 example also compiled and passed its export/alignment checks. In package workflow #52575304329, the per-engine workflow selected package-only handoff; every native engine build and Core publication job was skipped. Exactly one engine, FTEQW, was rebuilt in its separate workflow [#52574593677](https://github.com/Lacee5210/OAgin/actions/runs/52574593677). Quake 4 and all other previously verified cores were reused unchanged.

**Physical-device acceptance is not yet established.** The successful CI, native ELF and APK checks prove the corrected Android branch was compiled and packaged, but they do not prove the actual image is upright on the target phone. Install OAgin 0.5.120, force-stop OAgin, cold-launch classic Quake, and check the menu, HUD and 3D world in landscape. Record a fresh device screenshot and `oagin.log`; only then mark the orientation issue physically verified.

## 2026-12-29 — correct the Android compiler macro in the landscape renderer

The 2026-12-29 OAgin 0.5.119 device log and screenshot reproduce the sideways Quake 1 presentation even though FTEQW starts normally on the final 2388x1080 landscape Surface. The log records a successful `System.loadLibrary("ftedroid")`, `started=true`, and `OAGIN_FTEQW_NATIVE_READY`; Activity orientation and Surface startup are therefore not the failing stage. The Core Store screenshot confirms that Core #50886566739 was installed, but successful native compilation alone did not prove that the Android-specific renderer branch was selected.

The remaining defect was in the renderer helper introduced by Core #50886566739. It used `#ifdef ANDROID` to select the fixed-zero landscape angle. The Android NDK defines `__ANDROID__`, not the bare `ANDROID` macro for ordinary NDK application builds. Therefore the helper compiled its non-Android fallback on the device and returned the saved `gl_screenangle.value`, allowing a persisted 90-degree setting to rotate the Quake 1 menu and world despite the landscape Activity/Surface. This is a compile-time platform guard error, not a Core installation failure.

The source patcher now emits `#if defined(__ANDROID__)`. The FTEQW source regression test checks the exact preprocessor guard and compiles/runs the generated helper twice: with `-D__ANDROID__` a stored 90-degree CVar must yield 0 degrees; without the Android macro, the desktop fallback must preserve 90 degrees. This protects both Android orientation and non-Android upstream behavior. The native diagnostic in the Android branch reports that the effective screen angle is zero.

Only the FTEQW ARM64 Core is rebuilt with the pinned Android NDK 28.2.13676358. The package-only APK stage will then restore the new FTEQW artifact and all other previously verified immutable Engine Cores; it does not compile Quake 4, GZDoom, DOOM 3 BFG, or any unrelated engine. Physical-device acceptance remains a separate gate: after installing the APK containing the new Core, force-stop OAgin, cold-launch classic Quake, and verify that the menu, HUD and 3D world are upright in landscape. A successful CI build is not recorded as device acceptance.


## 2026-12-29 — corrected FTEQW ARM64 Core built and published

The isolated-engine workflow [#52574593677](https://github.com/Lacee5210/OAgin/actions/runs/52574593677) completed successfully from source commit `3ecefe8c9aefd6af8b00ff25de71d6aa84c81cce`. Its complete Python regression gate passed **658 tests (2 skipped)**, including an actual host C compile/run of the renderer helper under both `-D__ANDROID__` and desktop conditions. The Android branch returns 0 degrees when the saved `gl_screenangle` CVar is 90 degrees; the desktop fallback still returns 90 degrees.

Only `Build fteqw (ARM64)` was selected. The native build step and the subsequent archive-verification/publication job both succeeded. The independently verifiable FTEQW Core is published as [oagin-engine-fteqw-52574593677](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52574593677). Archive: `OAgin-ARM64-fteqw-52574593677.tar.gz`, 8,739,338 bytes; GitHub SHA-256: `1e36f508f99babd703a8d696ebdce07214ceb75036bab2d528656f342ee79722`.

The artifact manifest is updated to FTEQW run **52574593677** (revision 66). The next stage is an APK **package-only** workflow for OAgin 0.5.120 / versionCode 128. It must restore this new FTEQW Core and reuse all remaining previously verified Engine Cores unchanged; it must not compile any native engine. The device acceptance gate is still open until the user installs the resulting APK and confirms the Quake 1 menu, HUD and 3D world are upright after a cold launch.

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
#if defined(__ANDROID__)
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
