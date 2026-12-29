# OAgin 0.5.121

## Quake 1: force the patched GLES renderer on Android

- The 0.5.120 device retest showed that the FTEQW Android build could still select Vulkan: upstream CMake enabled `VKQUAKE`, and the Android Vulkan renderer priority (3) exceeds GLES2 (2).
- The previous `__ANDROID__` screen-angle correction covered GLES/OpenGL and software renderers but did not change the active Vulkan renderer.
- The Android FTEQW source patch removes `VKQUAKE` after upstream Vulkan-header detection and Android define setup, while retaining `ANDROID` and `GLQUAKE`.
- A new compile-command verifier requires the Android `gl_viddroid.c` target to use `GLQUAKE` and rejects `VKQUAKE` from all FTEQW compile commands.
- Only FTEQW ARM64 Core is rebuilt. Quake 4, GZDoom, DOOM 3 BFG and all other previously verified cores are reused unchanged.
- App version target: **0.5.121** / versionCode **129**.

## Verification and device acceptance

The full source regression suite and FTEQW-only ARM64 build must pass. The package-only APK build must re-attest all fourteen ARM64 runtime manifests, per-library SHA-256 inventories, ELF dependency closure and 16 KB alignment. CI success does not prove physical display output: after installing 0.5.121, force-stop OAgin, cold-launch classic Quake, and verify that the menu, HUD and 3D world are upright in landscape. The device result remains pending until a new screenshot and `oagin.log` are checked.


## Build result — FTEQW ARM64 Core published

- Isolated workflow: [#52620509461](https://github.com/Lacee5210/OAgin/actions/runs/52620509461) — success.
- Source/regression gate: 659 passed, 2 skipped.
- Backend verification: Android `GLQUAKE` + `ANDROID`; no `VKQUAKE` in the FTEQW compile commands.
- Native verification: ELF64/AArch64, 16 KB `PT_LOAD` alignment and Android dependency closure passed.
- Core Release: [oagin-engine-fteqw-52620509461](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52620509461).
- Archive SHA-256: `770c7a5238d7f899d0e2043dba480418171f61db926a6c8ad3261b6eb81f17a0`.
- Only FTEQW was rebuilt; all other verified Engine Cores are reused unchanged.
- Next step: package-only OAgin 0.5.121 / versionCode 129. Physical-device Quake 1 orientation acceptance remains pending.
