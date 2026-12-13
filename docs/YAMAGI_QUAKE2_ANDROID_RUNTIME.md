# Yamagi Quake II 8.70 — OAgin Android runtime

## Scope and source provenance

OAgin 0.5.23 integrates the supplied Yamagi Quake II 8.70 source archive for three local single-player profiles:

- `quake2` — Quake II (`baseq2/`)
- `quake2-xatrix` — The Reckoning (`xatrix/`)
- `quake2-rogue` — Ground Zero (`rogue/`)

The engine source is retained under `yamagi-runtime/src/main/cpp/vendor/quake2-8.70/` and the original archive is pinned at `third_party/sources/quake2-8.70.zip`. Its SHA-256 is `f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5`. SDL 2.32.10 is pinned separately at `third_party/sources/SDL2-2.32.10.tar.gz`; SHA-256: `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`.

The OpenQ4 archive supplied for this project contains dependency source snapshots, not a complete Quake 4 engine. It is not used as the source for this integration.

## Android module and native contract

- Gradle module: `:yamagi-runtime` (`com.oagin.yamagi.runtime`).
- App adapter: `YamagiRuntimeAdapter`; launch validation: `YamagiLaunchPlan`.
- SDL Java package / native JNI namespace: `com.oagin.yamagi.sdl`.
- Isolated SDL SONAME and loader name: `libYQ2S.so` / `YQ2S`.
- Game Activity: `com.oagin.yamagi.YamagiActivity`, non-exported and hosted in `:yamagi`.
- Build target: `arm64-v8a`, Android API 29, NDK `28.2.13676358`.
- Renderer: GLES3 (`vid_renderer=gles3`). No desktop GL, GL1, GLES1 or software renderer is built for this target.

The intended Android native inventory is deliberately limited to four libraries:

| Library | Role |
|---|---|
| `libYQ2S.so` | SDL 2.32.10, uniquely renamed to prevent SONAME/JNI collisions with other engines |
| `libyquake2.so` | Yamagi Quake II client and `SDL_main` entry point |
| `libref_gles3.so` | GLES3 renderer exporting `GetRefAPI` |
| `libgame.so` | Quake II game module exporting `GetGameAPI` |

The Android entry point validates private app directories, configures `HOME` and the engine binary directory, applies `-datadir` / `-cfgdir`, then calls `Qcommon_Init`. The engine loads the renderer and game module from the app's `nativeLibraryDir`. The dedicated server target is excluded from Android builds. External networking/mod loading has not been enabled by this integration.

## Game-data import and launch safety

Commercial Quake II data is not bundled. The OAgin importer stages the three required base packages (`baseq2/pak0.pak`, `pak1.pak`, `pak2.pak`) and the selected mission-pack `pak0.pak` below a profile-private `game-incoming/` directory. Xatrix and Rogue requests must also reference the exact staged `baseq2/pak0.pak` file.

Before launch, the Java planner checks:

- the `PACK` signature, non-empty 64-byte-aligned directory and file bounds;
- each PAK directory offset/length, entry offset/size and entry-count limit;
- empty, absolute, drive-qualified, traversal and malformed virtual paths;
- duplicate and case-colliding entry names;
- canonical path confinement and exact primary/base-game package selection;
- rejection of enabled external mods.

Configuration and save data use a profile-private `user-data/oagin-yamagi/` directory. The Activity has touch movement keys, a right-side mouse-look zone and Fire / Jump / Use / Run / Menu controls. This is source-level control wiring; no device control result is claimed until smoke-tested on Android hardware.

## Reproducible preparation and build

First prepare the vendored Android Java/CMake source. The preparation script checks both source archive hashes, safely extracts SDL, copies and relocates the official SDL Android Java package, rewrites SDL JNI identifiers, then configures the engine-specific Android entry point and loaders:

```bash
python3 tools/prepare_yamagi_android.py \
  --sdl-extract-dir .build/yamagi-android-arm64/SDL2-2.32.10
```

The script is idempotent: re-running it should leave the source tree in the same prepared state.

To build and verify the native libraries on a Linux build host with Android SDK Platform 29, NDK `28.2.13676358`, CMake 3.31+, Ninja and Python 3 installed:

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
bash tools/build_yamagi_android_arm64.sh
```

The builder configures API 29 / `arm64-v8a`, GLES3 and flexible 16 KB pages. It refuses missing toolchains, and does not copy or mark native libraries complete until the verifier accepts the staged output. The verifier checks exact inventory, ELF64/little-endian/AArch64 `ET_DYN`, 16 KB-multiple `PT_LOAD` alignments, SONAMEs, required exported symbols, allowed `DT_NEEDED` dependencies and the SDL alias dependency. It then calculates each library SHA-256 and only then updates the provenance manifest.

## Current status / limitations

The OAgin source and Java launch integration are present. The 12-case host-JVM launch-plan harness passes. The preparation script completed twice, including its repeatability check. The Android SDK and NDK are not installed/configured in the current workspace, so an ARM64 compile, Android Gradle APK build and physical-device test have not been performed.

Consequently, the four `.so` files are not included, the provenance manifest deliberately keeps `nativeBuildCompleted`, `native16kAligned`, `androidApi29BuildVerified` and `nativeLibrariesPackagedVerified` false, and the app adapter blocks launch. Yamagi is not yet declared playable. See [`VALIDATION_0.5.23.md`](VALIDATION_0.5.23.md) and [`../BUILD_STATUS.md`](../BUILD_STATUS.md).
