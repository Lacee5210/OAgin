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
