# Quake 4 launch failure — Core content search path correction

Date: 2026-12-23  
Affected component: OAgin Quake 4 SDL3 Activity / openQ4 v0.15.0  
Application candidate: OAgin 0.5.97 / versionCode 105  
Quake 4 native Core: reused unchanged (latest installed Core build remains independently verified)

## Device evidence

The supplied `oagin.log` records two Quake 4 launch attempts on the HONOR CRT-NX1:

- The game-library scan completed from the cached index.
- The launch staging cache reported 32 staged PK4 archives (2,818,946,572 bytes).
- Both attempts reached `ENGINE_ACTIVITY_HANDOFF` and `QUAKE4_ACTIVITY_HANDOFF`.
- The launcher explicitly recorded `nativeStartup=unconfirmed`; it had no evidence that the isolated `:quake4` process had loaded SDL3 or entered openQ4's native main function.

The log therefore rules out a missing/unfinished game-data staging operation, but by itself does not identify a native crash reason.

## Root cause in the launch contract

The Quake 4 host passed the retail game-data root as `fs_basepath` and exposed the installed Core overlay through `OPENQ4_CONTENT_ROOT`. It did **not** pass the same Core directory through openQ4's standard `fs_cdpath` filesystem variable.

These roots have separate purposes:

- `fs_basepath` points to the directory containing the user's `q4base/` retail archives.
- `fs_cdpath` points to the Core's runtime content root, which contains `baseoq4/`.

The upstream openQ4 Android/setup documentation describes the retail root as the parent of `q4base/`. Its package/path documentation also uses `fs_cdpath` for the packaged openQ4 resources. An OAgin-only environment variable is not a replacement for the engine's standard filesystem search path.

## Correction

`Quake4Activity.getArguments()` now passes all three paths explicitly:

- `fs_basepath = game-incoming/` (the parent of `q4base/`)
- `fs_cdpath = <verified installed Core payload>/quake4-runtime/src/main/assets` (the parent of `baseoq4/`)
- `fs_savepath = user-data/` (the profile-private save root)

The existing `OPENQ4_CONTENT_ROOT`, `OPENQ4_NATIVE_LIBS` and `OPENQ4_SAVE_ROOT` environment variables are retained for the pinned Android runtime. The Core overlay is still read directly from the installed Core; it is not copied into the APK or duplicated into the profile.

## Isolated-process diagnostics

The Quake 4 Activity runs in `:quake4`, which has a separate VM and uncaught-exception handler from the launcher. New diagnostics record:

- isolated process/Activity startup;
- the exact native library-load sequence and result;
- resolved `fs_basepath`, `fs_cdpath`, `fs_savepath`, cache and native-library roots;
- SDL main entry, return and Java-side failures.

The launcher also inspects Android's historical `:quake4` process-exit records after returning to the foreground. It records the exit reason/status, saves an available Android tombstone trace, and copies the tail of a recent `openq4.log` into `OAgin/Logs/oagin.log`.

This makes native startup failures observable without relying on the main process's Java exception handler.

## Build isolation

This is an APK-owned Java host correction and diagnostic addition only.

- No Quake 4 native library was rebuilt.
- The existing verified Quake 4 Core is reused.
- No other engine/Core builder is selected.
- The application version is advanced to 0.5.97 / versionCode 105.
- The Quake 4 regression suite checks the `fs_cdpath` mapping and isolated-process diagnostic wiring.

## Acceptance boundary

Passing source tests and package verification confirms the corrected APK contract, not device gameplay. The change is accepted as device-verified only after OAgin 0.5.97 starts Quake 4 on the HONOR CRT-NX1, creates an openQ4 engine log, reaches the menu, and enters a single-player map. Multiplayer remains a separate validation item.
