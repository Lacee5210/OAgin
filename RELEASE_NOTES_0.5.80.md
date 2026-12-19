# OAgin 0.5.80

- Fix the FTEQW startup crash caused by touchscreen-control reset callbacks invoking JNI before `libftedroid.so` has been loaded and native startup has completed.
- Guard all FTEQW touch, key, mouse, joystick and motion callbacks until the native runtime is ready.
- Automatically route an existing classic Quake 1 profile to the Quake Enhanced / KEX profile only when the scanned files confirm a rerelease PAK or matching `QuakeEX.kpf`.
- Add explicit logging for FTEQW profile selection, game-data staging and Activity hand-off.
- Add DOOM 3 BFG phase logging for staging, adapter preparation, Core installation, Activity launch and native initialization.
- Start BFG stdout/stderr monitoring before JNI initialization, clear only the previous launch's two private output files, and recover the newest valid output after an isolated process exit.
- Reuse the existing FTEQW, DOOM 3 BFG and all other independently verified native artifacts. This is an application/package-only update; no engine-native build is selected.
- BFG gameplay remains unconfirmed until a new device run reaches the title/menu and records renderer/audio/input progress.
