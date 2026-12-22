# Return to Castle Wolfenstein — OAgin Android ARM64 integration

**Current state: Android module and OAgin adapter integrated on `feature/rtcw-android-arm64-integration`; first isolated native build is pending. No verified ARM64 libraries, merged APK or device-confirmed launch yet.**

## Selected engine and upstream pins

The implementation uses the iortcw single-player tree and the independently maintained 3DRTCW Android SDL2/GL4ES port. The port source is pinned to `Noneawe/3DsbsRTCW` commit `a96888bbd3c1ac42e7300d2526c4f71194371ed2`. Its setup script fetches:

| Component | Repository | Pinned commit |
|---|---|---|
| iortcw SP | `iortcw/iortcw` | `438e7d413b5f7277187c35b032eb0ef9093ae778` |
| SDL2 | `libsdl-org/SDL` | `0aef2c3612294b8ed4fb9626b8426f4c9c835c6d` |
| GL4ES | `ptitSeb/gl4es` | `a025615bc79ac43ec911dced8fe5b8eb45a0b72d` |

The pinned 3DRTCW setup applies its upstream Android platform and GL4ES patches before OAgin's own source changes. The upstream implementation is a reference baseline, not a byte-for-byte OAgin module.

## OAgin integration

- Gradle library module: `:rtcw-runtime`.
- Engine ID and game ID: `rtcw`.
- Adapter: `RtcwRuntimeAdapter`, registered in `EngineRegistry`.
- Catalogue entry: `Return to Castle Wolfenstein`, requiring a user-provided `main/pak0.pk3` signature.
- Android gate and SDL host: `RtcwActivity` and `RtcwSdlActivity`, both non-exported and isolated in process `:rtcw`.
- SDL Java/JNI namespace: `com.oagin.rtcw.sdl` / `com_oagin_rtcw_sdl`.
- OAgin-private native SONAMEs: `libRTCWSL.so`, `libRTCWGL.so`, `libRTCWMain.so`, `libRTCWCG.so`, `libRTCWQG.so`, `libRTCWUI.so` plus the pinned NDK `libc++_shared.so`.
- Native entrypoint, cgame, qagame and UI module names are remapped together so `System.loadLibrary` and iortcw `dlopen` use the same unique names. This avoids collisions with other SDL/id Tech 3 runtimes in the APK.
- iortcw's Android game-data root is redirected from shared external storage to SDL's app-private internal storage. The adapter supplies the OAgin private staged game directory and per-profile `rtcw-home` save/config path.

The first adapter is a legacy Activity/JNI integration, not yet an `oaginCorePlugin` ABI v1 native-only Core. A future ABI migration can remove the additional Java Activity only after the runtime has a suitable generic Surface/input contract.

## Game-data contract

The initial target is single-player only. The launch gate requires a complete user-owned installation beneath `game-incoming/main/`:

- `pak0.pk3`
- `sp_pak1.pk3`
- `sp_pak2.pk3`
- `sp_pak3.pk3`
- `sp_pak4.pk3`

Each PK3 is checked as a ZIP central directory. The validator rejects absolute paths, `..` and `.` segments, backslashes, drive-like paths, control characters, case-insensitive duplicate entries, excessive entry counts and oversized entries. The adapter also checks canonical path containment. The native engine remains responsible for retail-version and game-content compatibility.

Commercial game data is never included in the repository runtime assets, source checkout or Android library archive. Multiplayer and user mods are deliberately disabled until separate native modules, data contracts, profile handling and input/network lifecycle are implemented and verified.

## Reproducible preparation and build

Run from the repository root on Linux with Android SDK and NDK 28.2.13676358 available:

```bash
bash scripts/bootstrap_rtcw_android_dependencies.sh
bash scripts/build_one_android_arm64.sh rtcw
```

The bootstrap stores the source checkout under `.cache/rtcw-android/3DsbsRTCW`, checks all pinned Git commits, applies OAgin's SDL/JNI/data-path changes, imports the SDL2 Java bridge to its private package, and copies upstream license/NOTICE texts into `rtcw-runtime/src/main/assets/rtcw/licenses/`.

The ARM64 build output is isolated under `.cache/rtcw-build/arm64-v8a/28.2.13676358`. It compiles only the RTCW CMake target set, copies only its seven required libraries to `rtcw-runtime/src/main/jniLibs/arm64-v8a`, and runs `tools/verify_rtcw_native.py`. The verifier checks ELF64, little-endian AArch64 ET_DYN, 16 KB PT_LOAD alignment, SONAMEs, DT_NEEDED closure, `SDL_main` and SHA-256 provenance.

Dedicated CI: [.github/workflows/rtcw-android-arm64.yml](../.github/workflows/rtcw-android-arm64.yml). It builds only `rtcw-runtime`; it does not call the multi-engine matrix, the base APK task or another engine's builder. The module's Gradle `preBuild` gate refuses to package libraries until the native verification manifest is complete.

## Test coverage

- `tests/test_rtcw_integration.py`: idempotent native-source patching, SDL Java namespace relocation, CMake/source isolation, shell syntax and provenance boundary.
- `app/src/test/java/com/oagin/app/engine/rtcw/RtcwLaunchPlanTest.java`: catalogue registration, valid five-PK3 launch plan, missing package rejection, hostile archive path rejection and mod rejection.
- The ARM64 verifier checks the actual output files, not only CMake targets or manifest claims.

Java adapter tests in `app/src/test` require the app's Android/JUnit test environment and are intentionally not run by the engine-only native workflow, because assembling the full app would also build all runtime modules.

## License and attribution

iortcw contains GPL-3.0 and GPL-2.0 components; the Android port and its patches are GPL-3.0; SDL2 is zlib-licensed; GL4ES is MIT-licensed. Bootstrap copies the exact pinned upstream `LICENCE.md`, `LICENSE.txt`, GL4ES `LICENSE`, 3DRTCW `LICENSE` and `NOTICE` files into the runtime asset license directory. Distribution of the Android module requires compliance with the applicable GPL source and notice obligations. The game data is not licensed by these engine projects and remains user-provided.

## Acceptance gates and current blockers

1. Pinned source bootstrap passes on the OAgin Linux runner.
2. CMake successfully builds the six RTCW/SDL/GL4ES engine libraries; NDK libc++ is collected.
3. The exact native library inventory, AArch64 ELF headers, 16 KB program segments, SONAMEs, dependency closure and SHA-256 manifest pass.
4. `:rtcw-runtime:assembleDebug` creates an AAR containing only the expected RTCW runtime libraries, Activity manifest and SDL Java bridge.
5. The combined OAgin APK packages RTCW without native basename/JNI/manifest conflicts. This must be checked separately and must not trigger other engines' native rebuilds as part of the RTCW-only build.
6. Physical ARM64 device smoke test: first launch, menu/map load, rendering, sound, touch/controller input, pause/resume, quit and save/config persistence.

At the time this document was last updated, the first CI run failed before CMake because the self-hosted runner did not export `ANDROID_SDK_ROOT` or `ANDROID_HOME`. The workflow is being changed to discover the already-installed SDK in standard Linux locations and verify existing NDK/CMake packages before attempting the RTCW build. No native build success or playable status is claimed until those gates pass.
