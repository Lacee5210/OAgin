# OAgin 0.5.28 — game launch and runtime validation fixes

## Fixed

- GZDoom runtime validation now distinguishes the seven ordered `System.loadLibrary` names from the exact eight-file ARM64 ELF inventory, including the unified `libc++_shared.so`.
- GZDoom now checks the relocated SDL 2.32.10 `org.libsdl.app2012` activity under OAgin's `com.oagin.gzdoom.sdl2012` namespace.
- ioquake3 runtime validation accepts the optional unified `libc++_shared.so` only when it is declared in both expected and packaged inventories. Its architecture and SHA-256 are checked along with every other declared native library.
- The game details dialog now offers **PLAY** when game data has been detected and the selected primary runtime passes all readiness checks.
- A default game profile is created automatically on first launch when no profile exists for that game's primary engine.
- Runtime information now presents the complete blocker and warning lists for GZDoom and ioquake3 instead of only a shortened summary.

## Verification and release boundary

- Native runtime readiness remains fail-closed. The update does not bypass ELF architecture, native-library inventory, provenance, dependency or 16 KB alignment checks.
- Game filename detection remains preliminary; the engine still validates game assets during launch.
- A physical-device launch test is still required to confirm renderer, audio, touch input, save/config persistence and suspend/resume behaviour on the target device.
- App version: `0.5.28` (`versionCode 36`).
