# DOOM 3 BFG Edition — Android ARM64 port preparation

## Status

**Three isolated BFG attempts have been made. Run 49267677471 stopped during source preparation. Run 49268543163 compiled the engine but failed on the missing `-lopenal` static interface target. Run 49269760801 then compiled and linked both native libraries (Ninja `[1101/1101]`), but stopped when the verifier's `find -type f` failed to detect a symlinked NDK `llvm-readelf`. The fourth attempt fixes executable discovery and preserves the existing BFG source/build cache by disabling checkout cleaning only for the BFG job; other engine jobs retain normal cleaning. APK packaging remains disabled; the module is not launchable until the separate Android host integration is complete.**

This is a separate doom3bfg-runtime engine target. It does not replace or modify dhewm3, the working Quake 4 path, or any of the existing verified engine artifacts. The module is included in Gradle settings for its isolated build configuration, but is deliberately not a dependency of :app; no incomplete BFG Activity or native library is packaged.

The first attempt stopped before CMake. The second reached the final link but lacked the static OpenAL target. The third compiled and linked `libq3eloader.so` and `libRBDoom3BFG.so`, but its post-link verifier could not locate `llvm-readelf`. No verified BFG native engine artifact, Gradle build or APK has yet been published.

## Reviewed upstream source

The selected source is the Android-focused idTech4A++ repository:

- Repository: https://github.com/glKarin/com.n0n3m4.diii4a
- Pinned commit: 413a7b318078286ce5c4f2c4c1923491586999c1
- Commit date: 2026-12-11
- BFG engine source: Q3E/src/main/jni/doom3bfg
- Android JNI glue: Q3E/src/main/jni/q3e
- BFG Android entry point: Q3E JNI loader plus the engine-exported GetIDTechAPI
- BFG source release: 1.4.0
- Required source notices: doom3bfg/LICENSE.md, doom3bfg/LICENSE_EXCEPTIONS.md and doom3bfg/README.md

The upstream README explicitly lists DOOM 3 BFG as an Android title and documents ARM64 Android builds with an OpenGL ES 3 renderer. The source also contains an Android-native platform layer and the RBDoom3BFG shared-library target. The BFG code is not being inferred from the classic DOOM 3 or Quake 4 targets.

The importer script is pinned to the reviewed commit and sparse-checks out the engine plus its build-time dependencies. The first isolated CI attempt did execute the importer and fetched the pinned source successfully; it then exposed an incorrect SDL patch anchor before CMake configuration. The corrected BFG-only retry runs the importer and source verifier again against the exact pinned checkout while preserving only the ignored BFG cache between self-hosted runner jobs. The checkout is stored in .cache/doom3bfg-upstream and is not committed to OAgin.

## Isolated native design

| Component | Prepared choice |
|---|---|
| Runtime module | :doom3bfg-runtime |
| ABI | arm64-v8a only |
| Android minimum | API 29 |
| NDK | 28.2.13676358 |
| Renderer | OpenGL ES 3 |
| Vulkan | Excluded from the initial Android target; upstream builds it as a separate backend |
| SDL2 | Static/PIC SDL2-static target, explicitly linked into libRBDoom3BFG.so |
| OpenAL Soft | Static |
| Oboe | Static |
| Q3E backtrace helper | Static, linked into q3eloader |
| Native targets | RBDoom3BFG and q3eloader only |
| Expected native inventory | libRBDoom3BFG.so, libq3eloader.so, libc++_shared.so |

Static SDL2 avoids adding a generic libSDL2.so to the combined OAgin APK, where other engine runtimes already use their own isolated SDL names. Static OpenAL, Oboe and the Q3E backtrace helper likewise avoid introducing generic extra shared libraries into the application.

The BFG Vulkan target is excluded only for this first Android path. Vulkan is not required for the OpenGL ES port and can be evaluated separately after the GLES runtime works.

## Source and build commands

Source checkout, CMake preparation and source verification are part of the isolated CI build job. Attempt #121 stopped during source preparation; attempt #122 compiled the BFG objects but failed at final linking because OpenAL Soft did not expose its Android `openal` target in STATIC mode. Attempt #123 fixed that link and completed both native shared-library links, but the post-link verifier then failed to find a symlinked NDK `llvm-readelf`. Attempt #124 fixes that lookup and configures the workflow to preserve the ignored BFG source/build cache in the existing self-hosted workspace; only the BFG job disables checkout cleaning, and the build script verifies the saved CMake configuration before reusing compiled objects. APK packaging remains disabled. To reproduce the source-only stage locally:

    bash scripts/import_doom3bfg_runtime.sh
    python3 scripts/verify_doom3bfg_source.py

The explicit single-engine native build command is:

    bash scripts/build_one_android_arm64.sh doom3bfg

That command requires the Android SDK, NDK 28.2.13676358, CMake and Ninja. It builds only this engine's own targets and writes only to doom3bfg-runtime/src/main/jniLibs/arm64-v8a. It does not invoke other engine builders or assemble an APK. The manual option is also separated in the per-engine GitHub Actions workflow; all-pending does not include BFG. For this branch, a push changing `.oagin-build-engine-matrix` also triggers the same workflow, and the marker value `engine=doom3bfg` selects only the BFG target. The build workflow sets packaging to false.

The source verifier checks that `SDL2-static` exists and the BFG renderer selects it in `doom3bfg/neo/CMakeLists.txt`. It also verifies that the pinned OpenAL Soft STATIC branch exposes an Android `openal` interface target forwarding to the actual static `OpenAL` target. The native builder now resolves `llvm-readelf` through a dedicated executable NDK host-tag helper, including symlinks, and reuses the saved BFG Ninja cache after verifying the source, NDK toolchain, ABI and Android API. Checkout cleaning is disabled only for the BFG selector and build jobs so that the ignored cache survives both workspaces; other engines retain the default clean checkout. After a successful native build, scripts/verify_doom3bfg_native.py checks ELF64/AArch64, required exported entry points, the full DT_NEEDED closure and 16 KB PT_LOAD alignment before setting the manifest's native build-complete fields.

## Remaining work before OAgin can launch BFG

The upstream native path is not by itself a complete OAgin Android runtime. The following items remain blocked and are deliberately not marked complete:

1. Import and isolate the Q3E Java host/Activity and its resources into the BFG module.
2. Relocate the Q3E Java package and matching JNI export names into an OAgin-only namespace. The native Q3E loader currently expects upstream com.n0n3m4.q3e.Q3EJNI symbols.
3. Connect the native window, SDL input, focus/pause lifecycle and OAgin touch-control HUD.
4. Implement a private game-data staging and validation plan for a legally owned BFG installation. Retail game data, WADs, resources, saves and mods must not be embedded in the APK.
5. Add a fail-closed runtime adapter and APK verifier only after the actual Activity, native inventory and game-data contract are established.
6. Test the BFG title screen and gameplay on a real ARM64 Android device, including audio, input, suspend/resume and save/load.

Until those steps pass, the BFG module is source-prepared, not launchable. The existing Quake 4 integration and its native outputs are out of scope and remain untouched.
