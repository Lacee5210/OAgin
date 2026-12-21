# FTEQW Android orientation correction — validation record

Date: 2026-12-21  
Affected runtime: FTEQW ARM64 / `libftedroid.so`  
Current app baseline: OAgin 0.5.88 / versionCode 96  
Native build toolchain: Android NDK 28.2.13676358

## Latest device evidence

The supplied `oagin.log` from 2026-12-21 shows two affected FTEQW launches:

- Classic Quake: `gameId=quake1`, 11 staged files.
- Scourge of Armagon: `gameId=quake1-hipnotic`, 20 staged files.

Both launches report successful native startup and a final 2388 × 1080 Surface. Android reports `configOrientation=2` (landscape) and `requestedOrientation=0` (Android's `SCREEN_ORIENTATION_LANDSCAPE`). This rules out a failed Activity hand-off or a portrait-sized EGL Surface in these launches. The Java log does not include the effective native renderer CVar values, so it cannot prove that the FTE post-config commands were applied.

The classic Quake launch is not a Quake Enhanced/KEX launch: it selects `quake1`, sets `autoEnhanced=false`, and does not stage `QuakeEX.kpf`. That profile distinction is separate from the orientation defect because the mission-pack launch also reaches the same landscape Surface and FTEQW native-ready state.

## Root cause in the FTEQW source patch

FTE stores manifest directives prefixed with `+` in `ftemanifest_t::defaultoverrides`. The Android patch strips the leading marker so the queued command is executable. The OAgin launch manifest requests:

```text
+set gl_screenangle 0
+set sys_orientation landscape
```

The previous 0.5.87 implementation executed `defaultoverrides` immediately after `CL_ExecInitialConfigs()`, but placed that code *inside* FTE's `if (reloadconfigs)` branch. FTE sets `reloadconfigs` when initial configuration must be loaded or when the configuration search paths change. A later profile/game-manifest change can be allowed while those paths remain unchanged; in that case the user config is not reloaded and the OAgin post-config overrides were skipped. A previously saved renderer value could therefore remain active despite the launch manifest containing the landscape directives.

## Source correction

The Android source patch now executes `defaultoverrides` inside the broader `allowreloadconfigs` block, but outside the nested `reloadconfigs` block:

1. FTE loads user configuration through `CL_ExecInitialConfigs()` when a reload is required.
2. FTE appends any pending `fs_loadedcommand` to its command buffer.
3. OAgin appends the manifest's `defaultoverrides` after that queued command and calls `Cbuf_Execute()`.
4. The native diagnostic prints the effective `gl_screenangle` and `sys_orientation` values.

This preserves the intended order when configs are reloaded and also applies the manifest contract when the config paths are unchanged. The command remains inside `allowreloadconfigs`, so it is not run while FTE deliberately suppresses config processing during an active package download.

The source patcher remains fail-closed and idempotent. Its validation and regression tests now assert that the override block is after `fs_loadedcommand` and after the closing brace of `reloadconfigs`, rather than merely checking that it follows `CL_ExecInitialConfigs()`.

## Build isolation

Only the FTEQW ARM64 Core is selected for recompilation, using NDK 28.2.13676358. No other engine Core is selected or rebuilt. Isolated workflow [#50855475550](https://github.com/Lacee5210/OAgin/actions/runs/50855475550) passed 536 Python tests (2 skipped), compiled only FTEQW ARM64 with NDK 28.2.13676358, and passed ELF64/AArch64, Android dependency closure, 16 KB `PT_LOAD` alignment and source/support-asset provenance checks. The Core Release [oagin-engine-fteqw-50855475550](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50855475550) contains the 8,740,474-byte archive (SHA-256 `b331c97b24a1de5f19f3329e28aae1e29ab487392e7efe438c62909bdfb85987`) plus its SHA-256 sidecar. Combined APK package-only verification is tracked in [workflow #50857278209](https://github.com/Lacee5210/OAgin/actions/runs/50857278209).

## Device acceptance still required

A successful CI build is not proof of correct rendering on the target device. After installing/activating the new FTEQW Core and fully restarting OAgin, verify:

- Classic Quake (`quake1`) menu, HUD and in-game view are upright in landscape.
- A Quake I mission pack also renders upright.
- The FTE native diagnostic reports `gl_screenangle=0` and `sys_orientation=landscape`.

The diagnostic is emitted by the native FTEQW console/log path; it may require Android Logcat in addition to `OAgin/Logs/oagin.log`. Do not mark the physical-device orientation test as passed from CI evidence alone.

## Renderer-scope verification

A source-level follow-up confirms that `gl_screenangle` controls the 3D world view, not only the 2D interface:

- In `third_party/fteqw-master/engine/gl/gl_rmain.c`, `R_SetupGL()` sets `newa[2] = r_refdef.viewangles[2] + gl_screenangle.value` before building the camera/view matrix.
- In `third_party/fteqw-master/engine/sw/sw_rast.c`, `SW_R_RenderView()` applies the same CVar to the world-rendering model-view matrix.
- FTE's 2D rendering path also uses the same screen-angle CVar for HUD/console projection.

Therefore, the enforced `gl_screenangle=0` is the correct renderer-level setting for both the 3D world and the 2D overlay. This source inspection does not replace the target-device retest: the native post-config diagnostic must still show the effective value on the device.
