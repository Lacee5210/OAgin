# OAgin 0.5.129

## Jedi Knight II: Jedi Outcast Multiplayer renderer startup fix

- Patch the separately pinned JK2MV client's own `src/sdl/sdl_window.cpp` to resolve legacy OpenGL extension procedures through the app-private GL4ES library and `gl4es_GetProcAddress()` before SDL's GLES fallback.
- Patch JK2MV's own `src/renderer/tr_init.cpp` so missing `glLockArraysEXT` / `glUnlockArraysEXT` disables the optional compiled-vertex-array optimization on Android and uses the existing legacy vertex-submission path instead of aborting with `bad getprocaddress`.
- Preserve the original desktop renderer failure behavior.
- Keep the JK2MV and MVSDK source commits pinned; verify the patcher's second run is idempotent and require both new JK2MV markers in native provenance verification.
- Rebuild **only** the OpenJK Engine Core, which owns `libjk2mvmp.so` and the JK2MV modules. Reuse all other successful engine Core Releases.
- Package app version **0.5.129** / versionCode **137** only after the isolated native Core is verified.

## Validation

Automated source/bootstrap, regression, native ELF/AArch64, dependency closure, 16 KB alignment and APK provenance checks are required. The fix is not considered device-verified until the user installs the new APK and confirms the Jedi Outcast Multiplayer menu, server browser and a real server join, as well as controls, audio and pause/resume.
