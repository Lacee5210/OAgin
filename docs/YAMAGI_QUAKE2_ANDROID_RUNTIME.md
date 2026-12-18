# Yamagi Quake II 8.70 — OAgin Android Engine Core

## Scope and source provenance

OAgin integrates the pinned Yamagi Quake II 8.70 source archive for three local single-player profiles:

- `quake2` — Quake II (`baseq2/`)
- `quake2-xatrix` — The Reckoning (`xatrix/`)
- `quake2-rogue` — Ground Zero (`rogue/`)

The engine source is retained under `yamagi-runtime/src/main/cpp/vendor/quake2-8.70/` and the original archive is pinned at `third_party/sources/quake2-8.70.zip`. Its SHA-256 is `f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5`. SDL 2.32.10 is pinned separately at `third_party/sources/SDL2-2.32.10.tar.gz`; SHA-256: `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`.

The OpenQ4 archive supplied for this project contains dependency source snapshots, not a complete Quake II or Quake 4 engine. It is not used as the source for this integration.

## Distribution boundary

Yamagi uses a legacy Activity/JNI host with an independently installed native Core. This is intentionally a per-engine migration rather than a replacement of the common Core Host API:

- The base APK retains the OAgin Java adapter, the Yamagi SDL2 Java package, `YamagiActivity`, the shared touch-control view and profile/data validation.
- The separate `yamagi` Core Release contains exactly four ARM64 shared libraries and the `oagin-yamagi-runtime.json` provenance manifest.
- The APK excludes the Yamagi `.so` files and the Yamagi provenance asset. The Gradle source sets for `assets` and `jniLibs` are empty; the same build output folders are retained as inputs to the per-engine archive job.
- The generic Core Store installer validates the Release archive checksum, manifest, AArch64 ELF identity, 16 KB load-segment alignment, library hashes and dependency order before atomically activating the version under `files/oagin/engine-cores/yamagi/<build>/`.
- At launch, `YamagiRuntimeStatus` re-opens the installed Core manifest and re-checks all four library files and hashes. The adapter passes the verified native directory and the fixed upstream Android load order (`libYQ2S.so`, `libref_gles3.so`, `libgame.so`, `libyquake2.so`) to the non-exported `:yamagi` Activity. The runtime-status check rejects any missing or mismatched native file before returning that order.
- The Activity uses `System.load(absolutePath)` for the installed Core libraries and launches `libyquake2.so`. The engine's renderer and game module search directory is passed using `-oagin-libdir`, so `libref_gles3.so` and `libgame.so` are also resolved from the Core payload, not from APK `nativeLibraryDir`.
- The isolated `:yamagi` process is terminated after Activity teardown. This prevents a process that has already mapped an old Core SONAME from being reused after the user updates the Core.

This approach keeps the existing Activity, JNI namespace, control mapping and save-path contract while removing the native engine payload from the base APK. Changes to the Java host still require an OAgin APK update; a compatible native-only Yamagi Core update does not.

## Native library inventory

| Library | Role |
|---|---|
| `libYQ2S.so` | SDL 2.32.10, uniquely renamed to prevent SONAME/JNI collisions with other engines |
| `libyquake2.so` | Yamagi Quake II client and `SDL_main` entry point |
| `libref_gles3.so` | GLES3 renderer exporting `GetRefAPI` |
| `libgame.so` | Quake II game module exporting `GetGameAPI` |

The dedicated server target is excluded from Android builds. Desktop GL, GL1, GLES1 and the software renderer are not built for this Android target. External mods and server/network play are not enabled by this integration.

## Game-data import and launch safety

Commercial Quake II data is not bundled in the repository, APK or Core archive. The OAgin importer stages the three required base packages (`baseq2/pak0.pak`, `pak1.pak`, `pak2.pak`) and the selected mission-pack `pak0.pak` below a profile-private `game-incoming/` directory. Xatrix and Rogue requests must also reference the exact staged `baseq2/pak0.pak` file.

The Java planner checks:

- the `PACK` signature, non-empty 64-byte-aligned directory and file bounds;
- each PAK directory offset/length, entry offset/size and entry-count limit;
- empty, absolute, drive-qualified, traversal and malformed virtual paths;
- duplicate and case-colliding entry names;
- canonical path confinement and exact primary/base-game package selection;
- rejection of enabled external mods.

Configuration and save data use the profile-private `user-data/oagin-yamagi/` directory. Public Core installation provisions `OAgin/Games/Quake II/baseq2`, `xatrix` and `rogue` using the manifest's `gameDataDirectories`. The Activity has touch movement keys, a right-side mouse-look zone and Fire / Jump / Use / Run / Menu controls. This is source-level control wiring; no device control result is claimed until smoke-tested on Android hardware.

## Reproducible preparation and per-engine build

Prepare the vendored Android Java/CMake source. The preparation script checks both source archive hashes, safely extracts SDL, copies and relocates the official SDL Android Java package, rewrites SDL JNI identifiers, then configures the engine-specific Android entry point and loaders:

```bash
python3 tools/prepare_yamagi_android.py \
  --sdl-extract-dir .build/yamagi-android-arm64/SDL2-2.32.10
```

The script is idempotent: re-running it should leave the source tree in the same prepared state.

To build and verify only Yamagi on a Linux build host with Android SDK Platform 29, NDK `28.2.13676358`, CMake 3.31+, Ninja and Python 3 installed:

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
bash scripts/build_one_android_arm64.sh yamagi
```

The workflow's manual `engine=yamagi` selection runs only this engine. It does not select other pending engines or rebuild a previously released Core. The native builder configures API 29 / `arm64-v8a`, GLES3 and flexible 16 KB pages. It refuses missing toolchains, and does not update the manifest's build attestation until the native verifier accepts the staged output.

The verifier checks exact inventory, ELF64/little-endian/AArch64 `ET_DYN`, 16 KB-multiple `PT_LOAD` alignments, SONAMEs, required exported symbols, allowed `DT_NEEDED` dependencies and the SDL alias dependency. It calculates each library SHA-256. The per-engine workflow packages the four libraries and manifest into the standard `OAgin-ARM64-yamagi-<build>.tar.gz` Core archive with its `.sha256` sidecar and publishes an independent prerelease Release.

## Current status / limitations

The Core-aware Java source path and package-exclusion checks are being integrated on the dedicated branch `feature/quake2-yamagi-core`. The 12-case host-JVM launch-plan harness was already recorded as passing before this migration. Source-level changes in the current branch still require the complete Python/JVM/Java compilation regression.

The ARM64 native build has not yet been run for this migration, the four native libraries have not passed the current build verifier in this work session, the Yamagi Core Release has not been published or installed on a device, and physical-device launch/gameplay has not been tested. The manifest therefore remains fail-closed with `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29BuildVerified=false` and `nativeLibrariesPackagedVerified=false`. Until a separate Yamagi Core is built, published, installed and verified, the adapter must refuse launch. See [BUILD_STATUS.md](../BUILD_STATUS.md).
