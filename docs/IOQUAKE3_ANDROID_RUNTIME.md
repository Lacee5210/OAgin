> **OAgin 0.5.48 display correction:** OpenArena (and the other ioquake3 profiles) now use the same centered 16:9 contain viewport as OpenJK. The SDL SurfaceView and touchscreen HUD are children of the viewport, so the renderer receives 16:9 dimensions and the controls stay aligned with the visible game area. The source preparation script reapplies the patch after copying clean SDL Java classes. No native engine source or binary is changed for this display fix.

# ioquake3 Android runtime integration (OAgin 0.5.21)

## Scope

OAgin 0.5.21 adds a dedicated `:ioquake3-runtime` module for ioquake3 1.36 and the following game-data profiles:

- Quake III Arena (`baseq3`)
- Quake III: Team Arena (`baseq3` + `missionpack`)
- OpenArena (`baseoa`)

The engine is registered through `Ioquake3RuntimeAdapter`, `EngineRegistry`, `GameCatalog` and the app launch flow. The Android host is `Ioquake3Activity`, running in a private `:ioquake3` process. Its SDL Java/JNI package is `com.oagin.ioquake3.sdl` and SDL's unique native SONAME/loader token is `libQ3SL.so` / `Q3SL`. The engine library name is `libioquake3.so`.

## Source pins and preparation

The integration consumes the uploaded sources through SHA-256-pinned archives:

- ioquake3 source: `third_party/sources/ioq3-main.zip` — `18c8e7dcd42d1d4c31189020fcd0a4178ffbee9bb43c322cdc8d8f2cbc0e0023`
- SDL 2.32.10: `third_party/sources/SDL2-2.32.10.tar.gz` — `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`

Run `python3 scripts/prepare_ioquake3_source.py --work-dir <clean-work-dir>` to verify the pins, extract the sources with path/size checks and apply the Android changes. The preparation step:

1. Changes the Android client target into a shared `libioquake3.so` library.
2. Builds the pinned SDL source as `libQ3SL.so`.
3. Relocates the SDL Java package and native `SDL_JAVA_PREFIX` / JNI names together to `com.oagin.ioquake3.sdl`.
4. Enables GLES2-first context selection on Android and statically links the GL2 renderer, avoiding another shared GL renderer library.
5. Copies the SDL Java host into the isolated runtime module.

The source preparation script is repeatable and supports `--verify-only`.

## Data staging and launch safety

`Ioquake3LaunchPlan` stages game archives in app-private profile directories; it does not bundle commercial game data. PK3 validation reads ZIP central-directory metadata and enforces bounds on entry count and expanded size, rejects absolute/traversal paths, duplicate and case-colliding entries, and validates each archive before use. Required VM bytecode assets include `vm/cgame.qvm`, `vm/ui.qvm` and `vm/qagame.qvm`. Team Arena also requires its missionpack game VM and the base Quake III package.

Supported launch mappings are `baseq3`, `missionpack` and `baseoa`. External mods are deliberately disabled until their search-path and profile semantics are separately validated. Launch requests are passed as a bounded argument array, not a shell command string.

The touchscreen Activity provides movement, run, crouch, jump, fire, use, weapon/menu/scoreboard inputs and a right-side relative-look pad. Active keys and mouse buttons are released when the Activity pauses or is destroyed.

## Android build contract

`scripts/build_ioquake3_android_arm64.sh` requires Android SDK Platform 36 and NDK `28.2.13676358`; it configures `arm64-v8a`, Android API 29 and flexible 16 KB page-size support. It builds the engine and SDL and expects exactly:

- `libQ3SL.so`, `DT_SONAME=libQ3SL.so`
- `libioquake3.so`, `DT_SONAME=libioquake3.so`, `DT_NEEDED=libQ3SL.so` and exported `SDL_main`

`scripts/verify_ioquake3_native.py` checks ELF64 little-endian AArch64 `ET_DYN`, 16 KB `PT_LOAD` alignment, SONAME/NEEDED consistency, dependency closure and the `SDL_main` export. The provenance writer updates the runtime manifest only after the verifier succeeds. The combined APK verifier then checks the exact library and resource hash inventory.

## Validation and current boundary

The actual ioquake3 and SDL source preparation succeeded. A fresh host Linux Release CMake build also succeeded for the client and SDL source targets; the produced executable is x86-64 Linux, not Android ARM64. The 10-case host JVM launch-plan harness passed Quake III, Team Arena and OpenArena profiles and rejects malformed PK3 files, traversal entries, case-colliding paths, missing data and paths escaping the private profile. The native verifier was tested with a synthetic AArch64 ELF pair to verify its rejection/acceptance logic; those synthetic files are test fixtures, not engine binaries.

This workspace has no Android SDK/NDK or `adb`. Consequently no Android `libQ3SL.so`, `libioquake3.so`, APK or physical-device result was produced. The runtime manifest intentionally keeps native build and 16 KB flags false, and the app blocks launch until actual ARM64 binaries, provenance and package verification are present. Do not interpret the host build as a playable Android port.
