# OAgin 0.5.81 — Quake landscape orientation and DOOM 3 BFG early-init correction

Date: 2026-12-19

## Device evidence from the uploaded 0.5.80 log and screenshot

### Quake / FTEQW
- The FTEQW Activity now reaches `OAGIN_FTEQW_NATIVE_START_RESULT started=true` and `OAGIN_FTEQW_NATIVE_READY`; the previous native-axis JNI crash is no longer present in the later 15:51 launch attempt.
- The screenshot shows the game surface and menu rotated by 90 degrees inside a landscape Android display.
- The log records a landscape Surface of 2388 × 1080, so data staging and basic FTEQW startup succeeded. The prior route was still `gameId=quake1`, source prefix `Quake/`, 11 staged files and no Enhanced basedir support file. That attempt does not demonstrate a complete KEX rerelease import: the Enhanced launch planner requires the original `rerelease/id1/pak0.pak` and matching `QuakeEX.kpf`.
- The source manifest already uses a landscape Activity, but the upstream FTE `sys_orientation` callback could override it from an archived config.

### Quake changes
- Set the FTEQW manifest activity to fixed `landscape`.
- Force native `updateOrientation()` requests back to Android `SCREEN_ORIENTATION_LANDSCAPE`, recording both the requested CVar and enforced value.
- Record Surface frame dimensions, display rotation, Android configuration orientation and current requested orientation on every surface resize.
- Add explicit `sys_orientation "landscape"` to packaged `fte.cfg`.
- Add Python regression coverage for manifest/config/orientation clamping and viewport diagnostics.
- The verified FTEQW native artifact #49090407738 is reused. No FTEQW native build is selected.

## DOOM 3 BFG evidence
The latest 0.5.80 device attempt:
- installed Core #50234604313 loads and is verified;
- the BFG Activity and Java host initialize, 37 callbacks register, Q3E PreInit completes, game data and Surface validate;
- `Q3EJNI.init()` begins and Android records the isolated process exit as `SIGNALED`, status 6 (`SIGABRT`);
- no native stdout/stderr files were created, even though Java prepared their paths and started the monitor.

Source inspection against the pinned Q3E commit `413a7b318078286ce5c4f2c4c1923491586999c1` shows why: upstream calls `Q3E_RedirectOutput()` only after `loadLib()`, which performs `dlopen()` and calls the `GetIDTechAPI` symbol, and after `INIT_SDL()`. Therefore the previous monitor could not capture an abort in those early stages. The old loader also called the result of `dlsym("GetIDTechAPI")` without checking for a null/error result or validating the returned callback table.

## BFG changes
- Add `Q3E_RedirectOutputAt(directory)` to the pinned Q3E helper and create the two native output files in the exact private BFG `base/` directory before Q3E environment setup, backtrace setup, dynamic engine loading or SDL initialization.
- Record early phases including output redirection, environment setup, backtrace setup, `GetIDTechAPI` invocation, `dlopen/dlsym` result, callback-table validation and SDL setup to both the output files and Android logcat.
- Check `dlerror()`, the `GetIDTechAPI` function pointer and all required Q3E engine callbacks before invoking the dynamic interface. Missing symbols/callbacks become a controlled JNI initialization failure with a recorded cause.
- Extend source verifier and Python regressions for the patch contract and manifest attestation.
- Build only the `doom3bfg` ARM64 Core with NDK `28.2.13676358`; reuse FTEQW #49090407738 and every other verified engine artifact.
- Keep BFG device validation false until the new Core reaches the title/menu and confirms renderer, audio and input on the target device.

## Build and release validation
Version: `0.5.81`, versionCode `89`. The app package must pass Python/JVM regression, Java compilation, the complete 13-engine SHA-256/ELF inventory and APK 16 KB alignment. A separate BFG-only native build must pass the source verifier and Core package checks before the Core is installed on-device. APK/CI success is not a device gameplay confirmation.
