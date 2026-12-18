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

The Android entry point validates private app directories, configures `HOME` and the engine binary directory, applies `-datadir` / `-cfgdir`, then calls `Qcommon_Init`. The engine loads the renderer and game module from the installed Core's private native-library directory, not from the APK's `nativeLibraryDir`. The dedicated server target is excluded from Android builds. External networking/mod loading has not been enabled by this integration.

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

## Core archive compatibility fix — 2026-12-18

The target-device log showed that the original Core Release was rejected by the strict Android TAR extractor before the Yamagi Activity started:

`ENGINE_CORE_INSTALL_FAILED engineId=yamagi message=Core archive contains a path traversal entry.`

The packager used Python `tarfile.PAX_FORMAT`. Filesystem timestamps can cause that format to prepend a PAX extended header named `././@PaxHeader`; the Android extractor correctly rejects the literal `.` path component and intentionally does not support PAX/GNU extension records. This was an archive-format incompatibility, not a Quake II renderer or game-data failure.

The packager now emits POSIX USTAR only, clears filesystem PAX metadata, restricts entries to regular files and directories, and reopens the finished archive to verify that every member is traversal-free and has no PAX headers or unsupported types. A regression test creates a representative Core archive and checks the same constraints. The already verified ARM64 native libraries are reused; this packaging fix does not invoke the Yamagi native build.

## Publisher artifact-source correction — 2026-12-18

The first republish attempt reached the restore step but selected the already published Release archive before consulting the original Actions artifact. That archive is the defective package being replaced; the restore helper then stopped at its SDL2 license-notice path because Release-archive extraction is intentionally limited to the native libraries and provenance manifest. This was not a missing or failed native build.

The restore helper now supports an explicit `--prefer-actions-artifact` mode. The Yamagi publisher uses that mode to download only the `OAgin-ARM64-yamagi` Actions artifact from the previously successful native run `48358104203`, extract its four native libraries and provenance manifest, and re-verify them. The package step then rebuilds the standalone USTAR Core archive and adds the hash-verified Yamagi/SDL license notices from the pinned source trees. It does not read the defective Release archive and does not compile any engine. A regression test verifies that forced Actions mode skips Release asset lookup entirely.

## Standalone Engine Core distribution

The Yamagi native runtime is distributed separately from the base APK, using the existing OAgin Core Store contract:

- Core ID: `yamagi`.
- Release tag: `oagin-engine-yamagi-<build-number>`.
- Archive: `OAgin-ARM64-yamagi-<build-number>.tar.gz` plus its SHA-256 sidecar.
- Install location: `files/oagin/engine-cores/yamagi/<build-number>/payload/`.
- The archive contains only the four verified ARM64 libraries, the runtime manifest and the GPL-2.0 / SDL2 license notices. The SDL notice is copied from the top-level `LICENSE.txt` in the same hash-verified, prepared SDL source tree used for the integration. Its file hash is pinned to `97f35b302b361680ec1e891e95d2d52097bb95abff361434916d99dc1305f127`, and the packager checks the actual zlib-license clauses. It never contains Quake II game data.
- `YamagiCoreLoader` validates the active pointer, source and NDK provenance, exact library inventory, AArch64 ELF identity, 16 KB PT_LOAD alignment and SHA-256 values before mapping each library in the isolated `:yamagi` process.
- The SDL Activity loads the Core by absolute file path. The engine's renderer and game-module search path points to that same installed Core directory.
- `YamagiRuntimeStatus` reports the adapter ready only when a compatible Core is installed and all payload checks pass. The APK verifier rejects the four Yamagi native library names if any are embedded in `lib/arm64-v8a/`.

The native binaries from isolated GitHub Actions run [`48358104203`](https://github.com/Lacee5210/OAgin/actions/runs/48358104203) were already built and passed the native verifier (ELF64/AArch64, SONAMEs, exported symbols, dependency allowlist and 16 KB segments). The dedicated publishing workflow restores that successful artifact and verifies/packages it again; it deliberately does not invoke the native build script. This keeps the Yamagi package operation independent of all other engines.

## Current status / limitations

The independent Core packager, Core Store loader, app readiness check and APK exclusion rule are implemented in source. The build workflow writes the NDK and SONAME attestations into the native manifest for subsequent engine builds. The source-only manifest remains fail-closed; a verified build artifact supplies the attested manifest used by the Core packager.

The standalone prerelease Core is published at [oagin-engine-yamagi-48358104203](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-yamagi-48358104203). Its replacement archive `OAgin-ARM64-yamagi-48358104203.tar.gz` is 4,255,228 bytes with SHA-256 `0e2acabd7cef3709cd99c3076d26dcce9da0c55664fe535d8844fe516c0b4406`; the matching `.sha256` sidecar was replaced in the same Release. Publisher workflow [#50321443296](https://github.com/Lacee5210/OAgin/actions/runs/50321443296) reused the existing native artifact from run `48358104203`, re-verified all four ARM64 libraries and published the USTAR package without recompiling any engine. The device log from 2026-12-18 records `ENGINE_CORE_INSTALL_COMPLETE` with the same archive SHA-256, so the replacement package is installed on the test device. However, the subsequent `PLAY` presses still have no recorded Yamagi staging or Activity handoff event, and actual Quake II startup remains unconfirmed.

The 0.5.75-debug APK did not log Yamagi preflight early returns, so this source revision adds structured OAgin log events for game/profile readiness, the exact missing PAK set, staging start/completion/failure, adapter dispatch, isolated Activity creation, native Core loading and SDL startup. The separate `:yamagi` process writes through the same OAgin diagnostic logger. The package-only APK workflow previously failed because its generic native-artifact restore path rejected the two license notices that the Yamagi Release correctly contains. The downloader now ignores only the exact, traversal-validated `YAMAGI-LICENSE` and `SDL2-LICENSE.txt` entries; unknown extra files still fail closed. Regression tests cover both cases. Build workflow and on-device launch validation for this diagnostic update remain pending. `androidDeviceSmokeTested=false`; Yamagi must not be labelled fully playable until launch, rendering, audio, input, pause/resume and save/load pass on the target device. See [`VALIDATION_0.5.23.md`](VALIDATION_0.5.23.md) and [`../BUILD_STATUS.md`](../BUILD_STATUS.md).


## Keep the Yamagi provenance manifest Core-only — 2026-12-18

The source provenance manifest at `yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json` is an input to the standalone Core packager, not an APK asset. `YamagiRuntimeStatus` reads and validates the copy inside the installed Core's app-private `payload` directory. The Android library module therefore sets `assets.srcDirs = []`; its Java Activity/loader remains in the APK, while the manifest, four native libraries and legal notices remain in the independently installed Core archive. The source manifest stays in the repository so the Core publisher can package it. The APK verifier rejects `assets/yamagi/**` and the test suite guards the Gradle source-set boundary.
