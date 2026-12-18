# NFS Most Wanted PC — OAgin NativeActivity host integration

**Scope:** the 2005 Windows PC edition of Need for Speed: Most Wanted only. This document does not describe the original Xbox edition.

**Status on 2026-12-18:** source and host-contract audit completed; no Android NFS build was started by this audit; no OAgin launch adapter or device gameplay is claimed.

## Pinned upstream

- Project: [codepdbh/nfsmwpc-recompiled](https://github.com/codepdbh/nfsmwpc-recompiled)
- Pinned source: `df00a1abce60b791db8209984b44007905cd6d2a` (the upstream `main` head inspected on 2026-12-18).
- OAgin's isolated build entry point: `scripts/build_nfsmw_pc_android_arm64.sh`.
- Game executable identity: x86 PE32 `speed.exe`, SHA-256 `80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c`.

Do not advance the upstream pin or replace the executable identity without repeating the source, binary and dependency review.

## Why this is not an ABI v1 plugin yet

The upstream Android target has a different host contract from OAgin Core Host ABI v1:

1. Upstream `GameActivity` extends Android `NativeActivity`. Its manifest selects the native library with `android.app.lib_name=nfsmw_android`.
2. The native CMake target links NDK `native_app_glue` and explicitly keeps `ANativeActivity_onCreate`. Its entry point is `android_main(android_app*)`, which owns an `ALooper`/NativeActivity event loop and receives Android app commands, the native window and input events.
3. Its C++ code exports JNI methods against the fixed Java class `com.nfsmw.androidevolved.GameActivity`. These cover key input, driving state, notices, pointer/text input, language, resolution, frame limit, gamepads, widescreen, mods, network identity/server, minimap, back-buffer/texture compatibility and the custom Vulkan driver. The native status callback also looks up Java `setStatus(String)`.
4. OAgin's generic `CorePluginActivity` is a normal `Activity` with a `SurfaceView`. It calls `oagin_core_query_v1` and forwards Surface, touch, key, motion and lifecycle callbacks through the generic ABI. It does not create an `android_app`, invoke NDK `native_app_glue`, or implement the upstream JNI class.

Therefore a dummy `oagin_core_query_v1` wrapper that only returns success would not make this engine launchable. Do not register NFS as an ABI v1 plugin until the upstream runtime is genuinely refactored to that contract. The compatible path for the current upstream is a dedicated OAgin-owned NativeActivity host/loader, or a separately tested native refactor that removes the NativeActivity dependency.

## Required OAgin adapter work

The PC target needs all of the following before it can appear as playable:

- An OAgin-owned, process-isolated `NativeActivity` and a small APK-owned bridge library. The bridge must load the already SHA-256-verified Core entry point from OAgin's private Core directory and forward `ANativeActivity_onCreate` exactly once. It must keep the loaded library alive for the lifetime of the NativeActivity process and fail closed with a readable error if the entry point is absent.
- An NFS-specific Java host class with the exact JNI contract selected by the native build. Prefer patching the upstream JNI symbol prefix to an OAgin package/class name rather than copying the upstream launcher Java package. The APK host owns the Activity; the downloadable Core owns only native engine libraries.
- A deterministic game-root handoff from `EngineLaunchRequest.gameDirectory`. The current upstream `game_data.h` hardcodes `/storage/emulated/0/nfsmw`; `main.cpp` uses that root to start `speed.exe`. Patch this to an explicitly supplied, canonical OAgin profile directory. Do not silently fall back to shared external storage.
- Validation of the full PC game tree before launch. The current native preflight expects `speed.exe` and non-empty `CARS/`, `FRONTEND/`, `GLOBAL/`, `LANGUAGES/`, `MOVIES/`, `NIS/`, `SOUND/` and `TRACKS/` directories.
- Explicit hardware-gamepad discovery and delivery. The native input callback filters controller events against device IDs supplied by Java; an empty device-ID list means controller events are ignored. The Java host must monitor connect/disconnect and send the accepted IDs.
- A real virtual driving-control overlay or a tested OAgin touch-control mapping. The upstream native callback handles hardware key/gamepad events; the upstream Java launcher supplies the touch UI and calls the JNI key/pointer methods. A blank SurfaceView or an inert overlay is not acceptable.
- Correct pause/resume, surface destruction/recreation, process teardown, save/config/cache paths, back navigation and error reporting. The upstream native worker and Vulkan/D3D9 surface bridge must not outlive the Activity or use a stale window.
- A private Core install/import route. A normal Core Store release is deliberately not available for this game-derived output; the engine's locally generated native libraries must be installed from a user-controlled private package and verified before loading.

## Data and build boundary

The isolated PC builder requires the owner-supplied files outside the repository:

- Exact supported `speed.exe` listed above.
- Matching x86 PE32 `server.dll`.
- Separate x86 PE32 `d3dx9_26.dll`.
- At least one EA AEMS `.abk` file below `SOUND/`.

The previously inspected `d3d9.dll` is not `d3dx9_26.dll` and must not be renamed or substituted. The earlier input inspection found the expected `speed.exe` and an x86 `server.dll`, but did not find the required `d3dx9_26.dll` or an `.abk` sound bank. Conversation uploads are not automatically copied to the self-hosted runner; the owner must stage the full inputs in the private runner directory documented in [NFSMW_ARM64_BUILD.md](NFSMW_ARM64_BUILD.md).

The generated recompilation code is derived from the commercial PC executable. Keep the executable, supporting game modules, generated code, native bundle, logs that expose private file paths, and provenance manifest out of the public repository, Git LFS, public Actions artifacts and public GitHub Releases. OAgin's Core Store remains public for redistributable engine packages; this game-derived bundle needs a user-controlled local/private installation path. Do not infer redistribution permission from a public GitHub repository or an APK release. The upstream repository metadata inspected for this pin has no detected license declaration; source-code reuse/redistribution requires an explicit rights review.

## Validation gates

Do not mark `nfsmw-pc` as playable or build-ready until every gate below passes:

1. Confirm upstream source pin, required user files, PE architecture and executable SHA-256.
2. Apply deterministic host/game-root/JNI patches with exact-match checks; fail if the upstream source layout has changed unexpectedly.
3. Build only `nfsmw-pc` using `scripts/build_one_android_arm64.sh nfsmw-pc`; preserve its isolated cache and do not invoke Xbox or any other engine.
4. Verify every required ARM64 library as ELF64, little-endian AArch64, ET_DYN and 16 KB load-segment aligned; verify the exact library inventory and SHA-256 manifest.
5. Verify the private package/import path, dependency load order, NativeActivity trampoline and all JNI symbols in the OAgin APK.
6. Run Android install/launch/surface lifecycle tests, then test on a physical ARM64 device with the complete original PC game directory, touch controls and a physical controller.
7. Test a complete race, audio, saves/config persistence, pause/resume, orientation/window recreation and clean process exit. Only then change the game catalogue readiness from unavailable to playable.

A successful native link or ELF check alone does not pass gates 5–7. The Xbox target, all existing native engines, their caches and published Core packages remain independent and untouched.
