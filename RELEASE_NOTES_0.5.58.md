# OAgin 0.5.58 — DOOM 3 BFG Android launch correction

## DOOM 3 BFG Edition

- Added the DOOM 3 BFG Edition profile to the game catalogue and registered its dedicated RBDoom3BFG runtime adapter.
- Connected the Game Library and profile Play actions to a separate BFG launch path.
- Added private per-profile staging of the complete user-provided BFG `base/` directory. The launcher rejects ambiguous multiple installations, unsafe paths, case-collisions and external mods in this offline profile.
- Re-validates the staged BFG `.resources` containers before Activity hand-off and explicitly starts the `base` game directory.
- Added lifecycle, surface, JNI and native-thread diagnostics inside the isolated BFG Android process.
- Captures the Q3E native `stdout.txt` and `stderr.txt` files and forwards their messages to `OAgin/Logs/oagin.log` (or the app-private fallback).
- Corrected the BFG readiness gate so that `commercialGameDataBundled=false` is accepted and bundling commercial game data is rejected.
- Added package-time host manifest attestation and APK checks for the Activity/JNI host, touch controls, game-data inspector and no-commercial-data policy.

## Engine build policy

- No native engine was rebuilt for this change.
- DOOM 3 BFG reuses immutable isolated ARM64 build #130: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653
- Quake 4 reuses immutable isolated ARM64 build #120: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681
- The package-only workflow restores and verifies these artifacts before compiling the combined APK.

## Validation boundary

- The uploaded 0.5.57 log confirms that data import, Activity creation, JNI callback registration, native initialization and native-thread creation completed.
- The old log did not contain native stdout/stderr after thread startup; this release adds that capture so the next run can reveal whether startup stops in GLES/EGL, renderer setup or game-data initialization.
- A successful package build is not a physical-device gameplay test. GLES context creation, title/menu, audio, touch/keyboard input, pause/resume, campaign launch and save/load still require confirmation on the target ARM64 device.
- The device-smoke-test attestation remains false until those checks are completed.