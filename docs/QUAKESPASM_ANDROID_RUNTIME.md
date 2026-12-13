# QuakeSpasm Android runtime integration — OAgin 0.5.20

## Scope

This module integrates QuakeSpasm 0.97.1 for the original Quake campaign, Scourge of Armagon (`hipnotic`) and Dissolution of Eternity (`rogue`). It is a source/runtime integration, not a claim that the Android ARM64 binary has already been built. The upstream QuakeSpasm archive and SDL 2.32.10 source archive are pinned by SHA-256 in `quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json`.

## Application integration

- Gradle module: `:quakespasm-runtime`, arm64-v8a only, API 29+ and NDK 28.2.13676358.
- Adapter: `QuakeSpasmRuntimeAdapter`, registered in `EngineRegistry` and initialized by `MainActivity`.
- Activity: `com.oagin.quakespasm.QuakeSpasmActivity`, non-exported and isolated in process `:quakespasm`.
- SDL Java/JNI namespace: `com.oagin.quakespasm.sdl`; SDL SONAME: `libQS2S.so`; loader token: `QS2S`. Engine library: `libquakespasm.so`.
- Touch buttons: movement, fire, jump, use, run, map and menu. SDL keyboard codes are sent through the SDLActivity native key callbacks.

## Renderer path

QuakeSpasm uses the SDL2 video backend and legacy OpenGL calls. The Android patch in `Quake/gl_vidsdl.c` requests an OpenGL ES 2.0 context through SDL. After `SDL_GL_CreateContext`, it registers `SDL_GL_GetProcAddress` and the drawable-size callback with GL4ES, then explicitly calls `initialize_gl4es`. During video shutdown it calls `close_gl4es` before deleting the SDL GL context.

GL4ES is configured as a static target (`GL`) linked into `libquakespasm.so`; it is not packaged as a shared `libGL.so`. The builder requires a clean GL4ES Git checkout and an operator-supplied full 40-character expected commit SHA. It checks the actual checkout `HEAD` against that value and rejects tracked local modifications. The chosen options use Android, no X11, no GL4ES-owned EGL creation, no dynamic loader, no init constructor and a GLES2 backend.

## Game data

No commercial game data is bundled. The profile importer stages only the needed files into `files/engines/quakespasm/<profile>/game-incoming/`:

| Profile | Required files | Engine argument |
|---|---|---|
| Quake | `id1/pak0.pak` | none |
| Scourge of Armagon | `id1/pak0.pak`, `id1/pak1.pak`, `hipnotic/pak0.pak` | `-hipnotic` |
| Dissolution of Eternity | `id1/pak0.pak`, `id1/pak1.pak`, `rogue/pak0.pak` | `-rogue` |

The launch planner validates the PACK magic, 32-bit little-endian directory offset/length, 64-byte directory entries, entry count, safe relative paths, duplicate/case-colliding names and referenced data ranges. Canonical-path checks prevent both ordinary path traversal and symlink escape. External mods are disabled until the engine search-path contract is fully tested. User saves/configuration go to a profile-private `user-data` directory.

## Build

Run `scripts/build_quakespasm_android_arm64.sh` after installing:

- Android SDK Platform 36 and Build Tools 36.0.0;
- Android NDK `28.2.13676358`;
- CMake 3.22.1+ and Ninja;
- a clean GL4ES Git checkout and `GL4ES_EXPECTED_COMMIT` equal to the reviewed full 40-character commit SHA.

Example environment (replace the GL4ES SHA with the commit you reviewed):

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
export ANDROID_NDK_HOME="$ANDROID_SDK_ROOT/ndk/28.2.13676358"
export GL4ES_SOURCE_DIR="$HOME/src/gl4es"
export GL4ES_EXPECTED_COMMIT="<40-character-reviewed-commit>"
bash scripts/build_quakespasm_android_arm64.sh
```

The script checks the original source archive hashes, relocates SDL Java and native JNI symbols together, builds the two shared libraries, verifies AArch64 ELF64 / `ET_DYN` / SONAME / dependency closure / JNI exports / 16 KB `PT_LOAD` alignment and only then updates the manifest and copies the GL4ES license.

## Current verification boundary

The workspace used for OAgin 0.5.20 did not have Android SDK/NDK, `adb` or a GL4ES Git checkout. Therefore the Android native libraries, APK and physical-device tests were not produced. `nativeBuildCompleted`, `gl4esSourceVerified`, `native16kAligned`, `androidApi29BuildVerified` and `androidDeviceSmokeTested` remain false. The adapter deliberately refuses to launch until the native inventory and manifest are attested.
