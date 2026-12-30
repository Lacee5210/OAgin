> **OAgin 0.5.92 application-only update:** adds automatic cleanup of obsolete downloaded APKs and inactive Core versions, safe user-confirmed Core removal, and a minimal OAgin/version header. No native engine source or Core artifact is changed; package-only verification reuses all previously verified ARM64 artifacts.

  > **Current main-branch integration baseline:** OAgin 0.5.92 / versionCode 100. Includes the native FTEQW Android landscape renderer lock for Quake 1 and the Core installer `DT_NEEDED`/`DT_STRSZ` parser correction for Quake 4. FTEQW Core #50886566739 was rebuilt independently; all other native Core artifacts are reused. The package-only APK verification and target-device retest are tracked in `BUILD_STATUS.md`. Published stable-release status is tracked in `BUILD_STATUS.md`. The Quake 4 / openQ4 v0.15.0 runtime remains integrated on integrate/doom3bfg-rbdoom-arm64-q4; the user reports that the 0.5.50 Quake 4 candidate launches on the target device. The DOOM 3 BFG RBDoom3BFG 1.4.0 native bundle passed isolated main-branch ARM64 build #130 and was published as the immutable Release [oagin-engine-doom3bfg-49367346653](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653). Its source integration includes the dedicated importer/CMake preparation/build pipeline, `doom3bfg-runtime`, OAgin-namespaced Q3E Java/JNI host, Activity, app adapter and data-inspection classes. The `main` source now registers the BFG adapter and launcher path, stages the complete user-provided BFG `base/` directory privately, and captures native Q3E stdout/stderr in the OAgin log. The combined package-only Gradle/DEX/APK check and real Android device test remain pending; device readiness is not inferred from source integration. The 0.5.51 APK published from the earlier code snapshot is a prerelease, not latest stable. See docs/DOOM3_BFG_ANDROID_RUNTIME.md, docs/VALIDATION_DOOM3_BFG.md, docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md and BUILD_STATUS.md.

## OAgin 0.5.80 launch-failure corrections — 2026-12-19

- The Quake 1/FTEQW device log proved the touchscreen HUD called native `axis()` from `releaseAll()` before `System.loadLibrary("ftedroid")`; OAgin 0.5.80 guards every input callback until native startup returns successfully. Existing FTEQW ARM64 build #49090407738 is reused.
- An existing classic Quake profile is now conditionally routed to the Quake Enhanced profile only when the scanned KEX rerelease tree / matching `QuakeEX.kpf` is actually detected.
- The same log records a BFG isolated-process exit with SIGABRT/status 6 after JNI initialization began, but no native output was captured. OAgin 0.5.80 adds pre-init output monitoring and detailed launch/exit breadcrumbs. BFG Core #50234604313 is reused; no BFG native rebuild is selected without a diagnostic native backtrace/output.
- These source changes still require package verification and physical-device retest. Neither Quake Enhanced nor BFG should be marked playable from CI evidence alone.

## OAgin 0.5.81 — FTEQW landscape and BFG early native startup

- The Quake screenshot/log confirms FTEQW starts on a 2388 × 1080 landscape Surface but renders its menu/game canvas rotated 90 degrees. OAgin 0.5.81 locks the Activity and native orientation callback to landscape, sets the packaged `sys_orientation` CVar to landscape and logs display/surface geometry. The already verified FTEQW native build #49090407738 is reused.
- The same log shows the BFG Core/Activity/data checks succeed, but `Q3EJNI.init()` exits with SIGABRT/status 6 before the upstream loader redirects stdout/stderr. OAgin's pinned BFG source preparation now redirects output into the private `base/` directory before Q3E environment/backtrace/engine loading, adds phase markers, and validates `GetIDTechAPI` plus the required callback table.
- Isolated BFG-only workflow [#50504228365](https://github.com/Lacee5210/OAgin/actions/runs/50504228365) successfully rebuilt and published Core [oagin-engine-doom3bfg-50504228365](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50504228365), with early Q3E stdout/stderr redirection and guarded `GetIDTechAPI` resolution. Only BFG was rebuilt; all other engine artifacts, including FTEQW #49090407738, remain unchanged. The new APK still requires package verification, and BFG/Quake Enhanced both require fresh physical-device retests; CI does not certify gameplay.

## Current device-tested engine status — 2026-12-29

| Engine | Runtime | Device result | Verified scope |
|---|---|---|---|
| Quake II Enhanced / KEX rerelease | Q2REPRO (`q2repro`) | **Rendering accepted by user; movement fix awaiting device retest** | User-supplied 2026-12-30 gameplay capture confirms the world renders correctly. OAgin 0.5.125 disables the profile's automatic Shift injection on full-forward stick, because Q2REPRO's default `cl_run=1` makes `+speed` reduce movement to walking speed. The explicit Crouch button remains separate; device acceptance is pending. |
| Quake 4 / openQ4 | openQ4 0.15.0, Quake 4 Core #399 | **Fully working — user-confirmed** | OAgin 0.5.119 / versionCode 127 on the target Android device. The centered 16:9 viewport is accepted; the previously reported zoom-like gameplay presentation and texture distortion during camera turns are resolved. |

Quake 4's full device acceptance on 2026-12-29 supersedes the previous pending 0.5.119 visual retest note. The successful launch supersedes earlier notes that Q2REPRO had not yet been tested on a device. Detailed evidence scope and remaining test cases are recorded in [`docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md`](docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md).

# OAgin engine integration plan

> **Historical OAgin 0.5.22 baseline (superseded by the 0.5.23 status above):** ten Android runtime modules target `arm64-v8a`; only OpenJK currently has an imported, structurally verified Android ARM64 native bundle (nine libraries; device test pending). dhewm3 is source-integrated for DOOM 3 and Resurrection of Evil as an offline-only id Tech 4 port, with a unique SDL/JNI namespace, private PK4 staging, OpenAL/GL4ES Android CMake configuration and a 13-case JVM harness. Host CMake configuration passed; a complete host compile did not finish within the available execution window. No Android SDK/NDK is available here, so the nine incomplete runtimes remain fail-closed. The global matrix is 1/10. See [`BUILD_STATUS.md`](BUILD_STATUS.md), [`docs/DHEWM3_ANDROID_RUNTIME.md`](docs/DHEWM3_ANDROID_RUNTIME.md) and [`docs/VALIDATION_0.5.22.md`](docs/VALIDATION_0.5.22.md).

## Adapter contract

Each engine is registered by a stable ID and exposes its supported game IDs and add-on extensions through `EngineAdapter`. A concrete Android module must be marked available only after all required native libraries, engine data and lifecycle hooks are packaged and tested.

`EngineLaunchRequest` is the engine-facing immutable request. It carries the engine/game IDs, an app-private filesystem directory, the primary game data file, enabled mods in their profile load order and the profile name. Engine adapters must never receive raw SAF `content://` URIs: OAgin stages source documents into a private path first.

## Historical 0.5.13 runtime state (superseded by the 0.5.14 matrix)

| Engine ID | Target | Status |
|---|---|---|
| `gzdoom` | UZDoom/GZDoom Android SDL runtime | Adapter, Android library modules, asset installer, IWAD/mod planner and import/build scripts implemented; upstream native sources/libraries not included yet |
| `zandronum` | Zandronum Android ARM64 | Metadata registered; runtime not integrated |
| `fteqw` | Quake I / Quake Enhanced / Quake II / Quake III / Hexen II | Previously verified ARM64 `libftedroid.so` build #49090407738; OAgin 0.5.79 adds a separate Quake Enhanced KEX profile and explicit `QuakeEX.kpf` basedir staging. Target-device Quake Enhanced retest is pending. |
| `xash3d` | Half-Life / Opposing Force / Blue Shift | Concrete fail-closed adapter, dedicated Android module, private data staging and PAK launch planner implemented; upstream Android runtime still not imported |
| `chocolate-doom` | DOOM / Heretic / Hexen / Strife | Source-only metadata; Android application/SDL glue and ARM64 runtime not implemented |
| `uhexen2` | Hexen II | Source-only metadata; Android application/native runtime not implemented |
| `serioussam` | Serious Sam Classic: The Second Encounter | Supplied Android source is ARMv7-only; ARM64 port not implemented |
| `quakespasm` | Quake I | Metadata registered; runtime not integrated |
| `darkplaces` | Quake I | Metadata registered; runtime not integrated |
| `yamagi` | Yamagi Quake II 8.70 | Standalone ARM64 Core published; OAgin 0.5.76 adapter update is under APK validation; physical-device gameplay test pending |
| `ioquake3` | Quake III / OpenArena | Metadata registered; runtime not integrated |
| `dhewm3` | DOOM 3 | Metadata registered; runtime not integrated |
| `idtech4` | Quake 4 / id Tech 4 | Metadata registered; runtime not integrated |
| `openjk` | Jedi Outcast SP / Jedi Academy SP | Separate runtime bundle now contains 9 structurally verified ARM64 ELF libraries; fresh NDK build and device tests remain pending; fail-closed |


## OpenJK / Jedi Knight native Android source integration (source work from 0.5.13; runtime update in 0.5.14–0.5.15)

The supplied `OpenJK-master.zip` (SHA-256 `f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295`) contains the Jedi Academy SP tree in `code/` and Jedi Outcast SP tree in `codeJK2/`, but no Android project or Git metadata. OAgin now carries a patched OpenJK source tree and a reproducible bootstrap that downloads checksum-pinned SDL2 2.32.10 and commit-pinned GL4ES v1.1.6, imports the SDL Android Java host into an isolated package and relocates the matching native JNI registrations.

Implemented in OAgin 0.5.13:

- `OpenJkRuntimeAdapter` and `OpenJkLaunchPlan` route `jko` and `jka` to distinct single-player engine variants and validate the profile-private `base/assets0.pk3` plus present `assetsN.pk3` archives.
- OpenJK CMake is patched to build separate Android shared libraries for `openjo_sp` / `jospgame` / `rdjosp-vanilla` and `openjk_sp` / `jagame` / `rdsp-vanilla`.
- SDL2 supplies the Android Activity, EGL surface, native event and lifecycle glue. GL4ES supplies the legacy OpenGL entry points required by the original renderers over GLES.
- Native renderer and SP game-module resolution supports Android SONAME loading when modern uncompressed APK packaging does not expose extracted library files.
- The touch overlay tracks multi-pointer key/button ownership and releases synthetic inputs on cancellation and Activity pause.
- The bootstrap, build, ELF/16 KB, dependency-closure, provenance and APK verification scripts are pinned and fail-closed. The CI workflow installs the matching Android SDK/NDK/CMake versions and runs the verified native build.

The supplied source archive has no Git commit, so source provenance records its exact SHA-256 archive identity. The separate uploaded `openjk-runtime.zip` contains nine prebuilt ARM64 `.so` files; all nine passed the 0.5.15 ELF64/AArch64/ET_DYN, 16 KB `PT_LOAD` alignment and non-system dependency-closure audit. In 0.5.15 the SDL object was renamed to `libOJK2.so`, and dependent `DT_NEEDED` entries plus Java `System.loadLibrary("OJK2")` were updated. These are imported verified binaries, not a fresh NDK build from the vendored source. The Android SDL host, final merged APK and Jedi Outcast/Jedi Academy gameplay have not been device-tested. OpenJK therefore remains **not device-verified/playable**. Commercial Jedi game data is not bundled. See [`docs/OPENJK_ANDROID_NATIVE_PORT.md`](docs/OPENJK_ANDROID_NATIVE_PORT.md) and [`docs/VALIDATION_0.5.16.md`](docs/VALIDATION_0.5.16.md).

## FTEQW / FTEDroid adapter (OAgin 0.5.4)

Reference source: `third_party/sources/fteqw-master.zip` (SHA-256 is recorded in `fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json`). Upstream repository: https://github.com/fte-team/fteqw.

- `:fteqw-runtime` provides the internal `com.fteqw.FTENativeActivity`, Android manifest entry, GLES2 feature, engine-only support assets and ARM64 `jniLibs` slot.
- `FteqwRuntimeAdapter` starts the upstream Activity with the private profile runtime directory. The small local Activity patch receives that directory and ignores missing VIEW/data URIs; it is not submitted upstream.
- `FteqwLaunchPlan` maps Quake I, both Quake I mission packs, Quake II, both Quake II mission packs, Quake III Arena and Hexen II to FTE's `default.fmf` manifest format.
- Quake I and II mission packs require the base-game `pak0.pak`. The primary expansion package is validated separately.
- The importer stages every file beneath the selected game root and preserves safe nested directories. User archives are never unpacked by OAgin. Active mods are validated `.pak` or `.pk3` packages and are installed in explicit profile order.
- The runtime installer stores data below the app-private per-profile `fteqw-data/` directory. Original game content is never bundled. Support assets are checked against imported SHA-256 values before initial installation.
- `scripts/build_fteqw_native.sh` builds the upstream CMake `ftedroid` MODULE for `arm64-v8a`, Android API 29 and NDK r27+, with 16 KB linker page-size flags. It refuses to mark the module complete unless zlib is present for PK3 support.
- `scripts/verify_fteqw_runtime.sh` verifies ELF64/little-endian/AArch64, all `PT_LOAD` alignments, allowed Android `DT_NEEDED` dependencies, asset hashes and retained source archive provenance. Any failure invalidates the native-ready manifest fields.
- `scripts/verify_fteqw_apk.sh` checks the APK's native library and support assets against the verified source tree and runs Build Tools `zipalign -c -P 16 4`.
- API 29 remains launch-blocked until a real Android 10 device/emulator test is recorded through `scripts/record_fteqw_android10_smoke_test.sh`.

The delivered OAgin 0.5.4 source has the adapter and checks but does **not** include a built `libftedroid.so`, assembled APK or real device result. `nativeBuildCompleted`, `native16kAligned` and `androidApi29Verified` intentionally remain false. The adapter is therefore not yet playable in this archive.


## Xash3D FWGS / GoldSrc adapter and ARM64 build path (source preparation through 0.5.16)

The supplied `xash3d-fwgs-master.zip` contains an Android Gradle app and a Java SDL Activity (`su.xash.engine.XashActivity`) with ARM64 in its ABI filters. The source archive itself is not a build-complete checkout: upstream documents that GitHub ZIP downloads omit external dependencies, and its `.gitmodules` file lists multiple renderer, audio, game-library and UI dependencies. The source verifier therefore requires a full recursive Git checkout and rejects missing, uninitialized, modified or conflicted submodules.

Implemented:

- `:xash3d-runtime` is isolated from FTEQW/GZDoom and targets OAgin's Android API/ABI packaging policy.
- `Xash3dRuntimeAdapter` is registered for Half-Life, Opposing Force and Blue Shift. It never starts the upstream Activity unless the runtime gate validates it.
- `Xash3dLaunchPlan` checks canonical private paths, the `PACK` header, minimum PAK size, directory offset/length bounds, base Half-Life packages for expansions, and rejects archive-only mods rather than silently ignoring them. It follows the upstream Android launcher contract by setting `gamedir=valve` and passing `-game bshift` for Blue Shift. Opposing Force is blocked until its separate ARM64 `hlsdk-mega-build` game-library flow is implemented.
- The profile launcher stages the full `valve`, `gearbox` and `bshift` directory subtrees into app-private storage. Original game data is not embedded.
- An OAgin-owned `XashActivity` wrapper and Android manifest entry are present. The small `org.libsdl.app.SDLActivity` source currently in the module is a compile-only placeholder, not an SDL implementation; `sdlJavaSourcesImported` remains false. `Xash3dRuntimeStatus` requires the wrapper class, the real pinned SDL Java import, ARM64 ELF shared libraries, a full source commit, verified recursive submodules, native build completion, an exact expected/packaged library inventory and 16 KB alignment attestation.
- `scripts/verify_xash3d_source.sh`, `scripts/build_xash3d_upstream_android.sh` and `scripts/verify_xash3d_native.sh` separate source completeness, upstream build/extraction and native binary verification. Building the upstream sample APK and extracting `.so` files does not import the Activity/resources into OAgin and cannot make the adapter ready by itself.

Not yet complete:

- No full recursive Xash3D Git checkout or initialized dependency submodules are included.
- The OAgin-owned XashActivity wrapper and manifest declaration are present, but the placeholder SDL Activity is not a usable runtime; pinned SDL 2.32.8 Android Java sources and the upstream runtime assets still need to be imported and attested.
- No Xash3D-specific `libXSH2.so` or `libxash.so` ARM64 libraries have been built/imported into OAgin yet; the existing verified OpenJK library is isolated as `libOJK2.so`.
- A fail-closed Xash3D provenance manifest exists, but native build-success fields remain false until the full recursive Android build and native verification succeed.
- The native upstream build, OAgin Gradle build, APK validation and HONOR 90 Lite gameplay test have not been run.
- GoldSrc archive-only mod profiles remain disabled; real GoldSrc mods need game-directory and native game-library support.

The Xash3D adapter is therefore **prepared but not launchable** in this source package.

## Other supplied Android port candidates

The exact uploaded source archive filenames and SHA-256 digests reviewed for this release are recorded in `third_party/ENGINE_SOURCE_INVENTORY.md`; the upstream ZIPs remain in the project uploads and are not duplicated into this OAgin release ZIP.
The mandatory porting workflow and the precise meaning of each readiness state are standardized in `docs/ANDROID_ENGINE_PORT_TEMPLATE.md`.

- **Chocolate Doom (completed in 0.5.17):** the metadata-only descriptor has been replaced by a dedicated Android library module, relocated SDL 2.32.10 Java/JNI host, four native game frontends (Doom-family, Heretic, Hexen and Strife), touch controls, profile-private IWAD/mod staging and fail-closed native/APK attestation. All frontends pass a host Release CMake build with verified unique SONAME/DT_NEEDED relationships. Android NDK compilation and device testing remain pending; it is not yet counted as a verified Android ARM64 runtime.
- **uHexen2 / Hammer of Thyrion (integrated in 0.5.18):** a dedicated, fail-closed Android module now handles Hexen II and Portal of Praevus profiles, private PAK staging and an isolated SDL Activity/JNI namespace. The host Release client compiles, but the upstream SDL2 patch remains experimental and an Android NDK/device build is still pending; see the detailed runtime guide.
- **Serious Sam Classic: The Second Encounter:** source-integrated in OAgin 0.5.19 with a dedicated runtime module, LP64 source-port changes, JNI/Activity, validated eight-GRO private staging and a pinned ARM64 NDK builder. Its actual Android ARM64 libraries and device tests are still pending; see the current runtime guide.
- **dhewm3:** the Android manifest/Gradle files found in the archive belong to a vendored Dear ImGui Android example, not to the dhewm3 engine. The engine itself has CMake source but no complete Android app entry point in the supplied archive.
- **UZDoom:** Android-looking Gradle files in this archive are under vendored FluidSynth's `test-android` sample, not a UZDoom engine app. The existing OAgin GZDoom Android port continues to use its separately documented port source.
- **ioquake3, OpenArena engine, OpenJK, iortcw, QuakeSpasm, The Dark Mod, Wolf3D and Quake4 dependency bundle:** supplied archives contain engine or dependency source, but the inspected archive roots do not provide a complete Android application/manifest. They remain per-engine port candidates; a common descriptor is not evidence of Android readiness. Yamagi Quake II is now handled separately by the native Core integration below.
- **Original Wolfenstein 3D source:** the supplied archive is the old DOS source release and includes a restrictive `LICENCE.DOC` (educational source-use terms, plus prohibitions on redistribution/commercial exploitation). It is not treated as a permissive redistributable engine and is deliberately excluded from OAgin runtime registration pending independent legal review.
- **Freedoom:** this is freely licensed Doom-family game data, not an engine, so it must not receive its own runtime adapter.

## First native target: UZDoom/GZDoom family

Reference source project:

- https://github.com/manuelsiuro/GZDoom-Android-2026
- https://github.com/ZandronumGT/GZDoom-Android-2026-prebuild
- Upstream engine: https://github.com/ZDoom/gzdoom

The selected reference is an Android SDL port around UZDoom 5.0.0-pre / GZDoom 4.15-derived code. The current OAgin integration is based on its documented `Game` Activity, SDL/JNI library load order, `SDLOpenTouch` launch arguments and engine support assets. It does not import the upstream launcher UI.

### Implemented in OAgin 0.5.3

- `:gzdoom-runtime` and `:gzdoom-touchcontrols` Android library modules, minSdk 29.
- A concrete `GzdoomRuntimeAdapter` registered in `EngineRegistry`.
- An explicit upstream importer (`scripts/import_gzdoom_runtime.sh`) that copies engine JNI sources, SDL Java glue, touch-controls source, runtime assets and available license notices into the isolated modules. It records the source Git commit.
- A separate NDK build script and structural verifier for the seven explicit `arm64-v8a` SDL load dependencies plus every additional shared library emitted by the native build.
- The upstream importer automatically detects and copies prebuilt ARM64 `.so` files when the selected checkout provides them, and immediately invokes the same verifier. If prebuilt files are absent, the NDK r27 source-build path remains available.
- Re-import/build operations invalidate prior readiness flags and clear stale native outputs before replacing them; the APK verifier requires the exact verified native library manifest, ABI and import/build provenance.
- `GzdoomRuntimeStatus` validates native ELF64/AArch64 headers, engine support assets, runtime provenance, imported SDL/Game Activity classes, native build completion and Android version gates.
- `GzdoomLaunchPlan` creates the upstream command line using `-iwad`, ordered `-file`, and `-deh` switches. It verifies an IWAD header and rejects paths outside the private runtime directory, duplicate files, unsupported extensions and whitespace that the upstream split-on-space argument parser cannot safely handle.
- `GzdoomRuntimeInstaller` copies engine-only support archives into `<game_path>/res`, validates imported SHA-256 values, atomically replaces resources and creates the user files directory.
- Native verification checks all `DT_NEEDED` dependencies, 16 KB ELF load-segment alignment and safe `GNU_RELRO` page boundaries, then records every packaged `.so`; runtime status validates the full recorded set, and a separate APK verifier confirms every library appears in the APK before running `zipalign -c -P 16 4`. Failed verification clears stale native-ready markers.
- The Mod Manager presents a launch action only when the runtime status is ready.
- Per-game/profile persistent paths preserve GZDoom `user_files/` saves and configuration while re-staging only the current IWAD and active mods.

### Not yet completed

- The upstream third-party checkout is not included in the source archive.
- Native C/C++ sources have not been imported into the module in this workspace.
- No ARM64 `.so` libraries or engine support asset PK3/SF2 resources are included.
- The upstream NDK build has not been run.
- The Android Gradle build and unit tests have not been run against a real Android SDK in this workspace.
- APK ZIP alignment (`zipalign -P 16`) and on-device 16 KB-page-size tests remain release gates.
- No Android 10 or current-device gameplay test has been performed.

Consequently `GzdoomRuntimeAdapter.isRuntimeBundled()` remains false in the delivered package. The app does not claim any game is playable.

### Import/build instructions

```bash
./scripts/import_gzdoom_runtime.sh
ANDROID_NDK_HOME=/path/to/android-ndk-r27 ./scripts/build_gzdoom_native.sh
./gradlew testDebugUnitTest
./gradlew assembleDebug
```

Do not replace these checks with copied binaries from an unknown APK. Retain the source commit, source changes, complete third-party notices, build configuration, ABI verification and actual device results.

### Android 10 requirement and source discrepancy

The OAgin app and runtime modules are configured with `minSdk 29`. The selected upstream project's README has advertised minSdk 23, while its current app module Gradle configuration has declared minSdk 33. OAgin therefore treats API 29 as a required compatibility target, not an already-proven runtime target. The status gate blocks launch on API 29 until the Android 10 checklist is completed and recorded by `scripts/record_android10_smoke_test.sh`.

### Runtime compatibility matrix

A successful engine package check only proves that required classes, files and native library headers are present. It does not prove renderer, audio, touch, suspend/resume, save/load or individual mod compatibility. Record exact upstream commit, game/IWAD, mod version, load order, phone/GPU, renderer and test outcome for each compatibility result.

## Import and staging safety

- Header/extension validation is bounded and does not execute scripts or extract archives.
- The staging service preserves safe relative paths, hashes copied files with SHA-256 and rejects duplicate destination paths.
- GZDoom uses a profile-specific persistent private directory because the upstream port writes saves/configuration below `game_path/user_files`.
- Refresh operations clear only `game/` and `mods/`, not `user_files/` or `res/`.
- A failed staging transaction rolls back only the files written by that transaction; it must not erase a profile's persistent saves.
- Default staging limits are 4 GiB per file and 8 GiB per session.
- SAF document references are retained only when Android returns a persistable read grant.

## Important compatibility boundaries

- A shared engine family does not guarantee every game, expansion or mod will work. Engine/game versions and content requirements vary.
- File extension and magic-header checks are preliminary validation only. They do not verify archive checksums, dependencies, malware safety, script correctness or mod compatibility.
- The staging layer preserves each package and never extracts user archives. The selected runtime remains responsible for package parsing.
- Native Windows DLL/EXE plugins cannot be loaded as Android ARM64 libraries. A mod that depends on one needs an Android-native port.
- GPL engine integration can affect distribution obligations. Keep exact source, build patches and notices, and complete the license review before shipping an APK containing the engine.

## Later runtime families

After the Doom and FTEQW adapters are stable, integrate one adapter at a time:

- Quake 1–3: dedicated QuakeSpasm, ioquake3 and Yamagi Quake II adapters are now present; DarkPlaces remains a separate candidate. Engine game-code and mod support is not interchangeable.
- id Tech 4: DOOM 3 and Quake 4 require separate runtime/game-code validation; an engine name match is not enough.
- Jedi: OpenJK's supported SP/MP branches and asset requirements need separate tests for Outcast and Academy.

See [`docs/GZDOOM_ANDROID_INTEGRATION.md`](docs/GZDOOM_ANDROID_INTEGRATION.md) and [`docs/PROFILE_MANIFEST.md`](docs/PROFILE_MANIFEST.md).


## 0.5.6 Xash3D SDL/JNI Android integration

The Xash3D runtime module now contains an OAgin-owned `su.xash.engine.XashActivity` based on upstream SDL `SDLActivity`. It loads `SDL2` then `xash`, passes the Xash environment and validated argv from OAgin, and is isolated in a dedicated `:xash3d` process so the upstream native-global teardown does not terminate OAgin's UI process. The module manifest declares it as a non-exported Activity.

The native import/build pipeline now imports SDL 2.32.8 Java sources and its license notice, and creates runtime provenance only after the recursive Xash3D checkout, pinned SDL and HLSDK revisions, native ELF/16 KB alignment and dependency-closure checks pass. The runtime status gate re-hashes every installed native library and compares it with the provenance manifest. A final APK verifier checks the Activity and SDL DEX classes, exact ARM64 native inventory/hashes and that commercial GoldSrc PAK files are not bundled.

**Still not a playable build:** the uploaded Xash3D ZIP lacks Git metadata and submodules, while this workspace cannot resolve GitHub and has no Android SDK/NDK. No Xash3D ARM64 `.so`, final OAgin APK or physical-device test was produced here. The runtime remains blocked until the Windows 11/WSL2 build guide is followed on a host with the full recursive upstream checkout and the final APK passes verification and device testing.


## uHexen2 / Hammer of Thyrion Android adapter (OAgin 0.5.18)

OAgin now includes the `:uhexen2-runtime` module and `UHexen2RuntimeAdapter` for Hexen II (`hexen2`) and Hexen II: Portal of Praevus (`hexen2-portals`). The private, non-exported SDL Activity loads `H2SL` and `uhexen2`; SDL Java/JNI classes reside only in `com.oagin.uhexen2.sdl`. The SDL SONAME is `libH2SL.so`, distinct from all other OAgin SDL ports.

The source archive `uhexen2-master.zip` is pinned by SHA-256 (`4fd8f9e632d69df6cd39d7777d4122af7ceec61f2d309b6bad8c2bb8bda2cb71`); SDL 2.32.10 is also pinned. `scripts/prepare_uhexen2_source.py` verifies the source archive, applies the supplied `patches/sdl2.patch` and OAgin patches for app-private `-basedir` and the `SDL_main` Activity entry point. Upstream labels this SDL2 patch experimental, so the adapter remains fail-closed until a real Android native build and device test pass.

`UHexen2LaunchPlan` validates Quake PACK headers, directory bounds and archive entry extents, rejects path traversal, and requires both `data1/pak0.pak` and `data1/pak1.pak`. Portal of Praevus additionally requires `portals/pak3.pak` and the same base game packages. The installer copies verified game packs into per-profile `uhexen2-data`; saves/config data is separated under `uhexen2-user`. Archive-only mods remain blocked until upstream directory-based mod behavior is validated. Commercial assets are not bundled.

A host/Linux Release build produced a shared client exporting `SDL_main`; `readelf` confirmed an x86-64 ELF64 `ET_DYN`, `DT_SONAME=libuhexen2.so` and a host SDL dependency. This is not an Android ABI build. NDK `28.2.13676358`, API 29 Clang and 16 KB ELF verification are pinned in `scripts/build_uhexen2_android_arm64.sh` / `scripts/verify_uhexen2_runtime.py`, but those scripts cannot run in the current workspace because the Android SDK/NDK is absent. The uHexen2 runtime manifest remains un-attested and launch remains blocked.

## SDL2 multi-engine namespace isolation (OAgin 0.5.15–0.5.22)

The SDL-based engines now have fixed-width, distinct ELF names and distinct Java/JNI package namespaces:

| Engine | ELF file / `DT_SONAME` | `System.loadLibrary` token | Java package |
|---|---|---|---|
| GZDoom | `libGZDM.so` | `GZDM` | `com.oagin.gzdoom.sdl` |
| Xash3D | `libXSH2.so` | `XSH2` | `org.libsdl.app` |
| OpenJK | `libOJK2.so` | `OJK2` | `com.oagin.openjk.sdl` |
| Chocolate Doom | `libCDSL.so` | `CDSL` | `com.oagin.chocdoom.sdl` |
| uHexen2 | `libH2SL.so` | `H2SL` | `com.oagin.uhexen2.sdl` |
| QuakeSpasm | `libQS2S.so` | `QS2S` | `com.oagin.quakespasm.sdl` |
| ioquake3 | `libQ3SL.so` | `Q3SL` | `com.oagin.ioquake3.sdl` |
| dhewm3 | `libD3SL.so` | `D3SL` | `com.oagin.dhewm3.sdl` |

`tools/namespace_sdl_elf.py` edits the ELF dynamic string table in-place (the aliases are the same byte length as `libSDL2.so`) so the SDL object's `DT_SONAME` and every engine library's `DT_NEEDED` agree without moving ELF sections. The importers relocate Java/Kotlin sources and rewrite JNI `FindClass` strings, exported JNI symbol prefixes and SDL native `SDL_JAVA_PREFIX` declarations together, including the ioquake3 package relocation. The matrix audit rejects duplicate aliases, duplicate Java packages, stale `libSDL2.so` references, unresolved dynamic dependencies and same-basename library collisions. Gradle `pickFirst` is not used. See [`docs/SDL_NATIVE_LIBRARY_NAMESPACING.md`](docs/SDL_NATIVE_LIBRARY_NAMESPACING.md).

The Xash3D upstream build was selected as the next engine after OpenJK based on `docs/ENGINE_PORTING_MATRIX.md`. Its build/normalization/import/verifier path is prepared, but its actual native ARM64 outputs cannot be produced from the uploaded ZIP snapshot: it has no Git metadata or initialized submodules, and the required Android SDK/NDK are absent from this workspace.


## Chocolate Doom Android adapter (OAgin 0.5.17)

The source-only Chocolate Doom descriptor has been replaced by `ChocolateDoomRuntimeAdapter` and the `:chocolate-doom-runtime` Android module. The source versions are Chocolate Doom 3.1.1 and SDL 2.32.10, each archive checksum-pinned. The Android SDL package is isolated under `com.oagin.chocdoom.sdl` and the SDL shared library has the unique `libCDSL.so` SONAME.

The runtime has separate shared entrypoints for Doom-family IWADs, Heretic, Hexen and Strife. OAgin stages user-owned IWADs and WAD/DEH/BEX add-ons in private profile storage, checks WAD headers/directory bounds and path containment, creates profile-local config/save directories, and passes arguments as an argv array. Touch controls send SDL key events. The app does not bundle commercial IWADs.

The host Release build completed for all four frontends. `readelf` verified `DT_SONAME=libCDSL.so` and each engine frontend's `DT_NEEDED=libCDSL.so`. A malformed `libCDSL.so.` edge case was found during Release testing and fixed before handoff. Android NDK compilation, final APK verification and device tests remain pending because the workspace has no Android SDK/NDK; the native manifest stays false and launch is blocked. See [`docs/CHOCOLATE_DOOM_ANDROID_RUNTIME.md`](docs/CHOCOLATE_DOOM_ANDROID_RUNTIME.md).

## QuakeSpasm Android adapter (OAgin 0.5.20)

QuakeSpasm is registered as a real adapter rather than a catalogue-only descriptor. The current profiles cover the original Quake data directory (`id1`), Scourge of Armagon (`hipnotic`) and Dissolution of Eternity (`rogue`). The adapter stages required PACK archives into app-private per-profile storage and rejects path escapes, malformed directory bounds, duplicate/case-colliding entries and symlink paths that resolve outside the profile. Mission packs require `id1/pak0.pak` and `id1/pak1.pak`; only the selected mission pack is added to the launch path. External mods are disabled.

The Android host uses `com.oagin.quakespasm.sdl` and the unique SDL SONAME `libQS2S.so`. The SDL source importer relocates Java classes and the native `SDL_JAVA_PREFIX` macro/JNI declarations together. The native engine remains `libquakespasm.so`. QuakeSpasm's legacy OpenGL calls are routed through statically linked GL4ES on a GLES2 context: SDL creates the context, then the Android patch supplies proc-address and framebuffer-size callbacks and explicitly initializes the compatibility layer. The build is pinned to NDK `28.2.13676358`, API 29+, and 16 KB ELF segment alignment. A clean GL4ES Git checkout and full expected commit SHA must be supplied by the build operator; no GL4ES source snapshot is silently vendored.

The native manifest is still fail-closed. This workspace has no Android SDK/NDK, `adb` or pinned GL4ES checkout, so the Android libraries and APK have not been built, and the adapter does not launch. See [`docs/QUAKESPASM_ANDROID_RUNTIME.md`](docs/QUAKESPASM_ANDROID_RUNTIME.md), [`BUILD_STATUS.md`](BUILD_STATUS.md) and [`docs/VALIDATION_0.5.20.md`](docs/VALIDATION_0.5.20.md).


## ioquake3 Android integration (OAgin 0.5.21)

OAgin adds the `:ioquake3-runtime` module and `Ioquake3RuntimeAdapter` for Quake III Arena (`baseq3`), Team Arena (`missionpack`) and OpenArena (`baseoa`). The app's SDL host is isolated under `com.oagin.ioquake3.sdl`; SDL is `libQ3SL.so` / `Q3SL`, and the engine target is `libioquake3.so`. SDL Java package references and native `SDL_JAVA_PREFIX`/JNI registrations are relocated together.

The renderer uses the engine's static GL2 renderer on an Android GLES2 context; this build does not add a GL4ES shared library. The adapter validates PK3 central-directory entries, entry/expanded-size limits, traversal/duplicate/case-collision paths and mandatory QVM files. Team Arena also requires its base Quake III package and missionpack QVM. Game data is staged into profile-private storage; commercial PK3 files are not bundled, and external mods remain blocked.

A clean host Linux Release CMake build succeeded for the ioquake3 client and SDL 2.32.10 sources, and the host JVM launch-plan harness passed 10/10. The host executable is x86-64 Linux, not Android ARM64. Android SDK Platform 36 and NDK `28.2.13676358` are not available in this workspace; no Android `.so`, merged APK or device test was produced. The manifest remains fail-closed until the real native outputs pass AArch64 ELF, `SDL_main`, `DT_SONAME`, `DT_NEEDED`, dependency-closure, SHA-256 and 16 KB segment checks. See [`docs/IOQUAKE3_ANDROID_RUNTIME.md`](docs/IOQUAKE3_ANDROID_RUNTIME.md) and [`docs/VALIDATION_0.5.21.md`](docs/VALIDATION_0.5.21.md).


## dhewm3 Android integration (OAgin 0.5.22)

OAgin adds `:dhewm3-runtime` and `Dhewm3RuntimeAdapter` for DOOM 3 1.3.1 (`doom3`) and Resurrection of Evil (`doom3-roe`). The isolated SDL host uses `com.oagin.dhewm3.sdl`, `libD3SL.so` / `D3SL`, and loads the selected `libdhewm3.so` or `libdhewm3roe.so` engine. The Activity runs in its own non-exported `:dhewm3` process.

The source set is pinned to dhewm3 1.5.5, SDL 2.32.10 and OpenAL Soft 1.25.2. Android CMake builds SDL shared under its unique SONAME, OpenAL Soft statically with OpenSL ES, and GL4ES statically over SDL GLES2. The base and RoE engine variants are separate shared entrypoints. The expected native inventory is `libD3SL.so`, `libdhewm3.so`, `libdhewm3roe.so` and NDK `libc++_shared.so`; that C++ runtime is permitted as a shared basename across modules only when the manifest hashes are byte-identical.

The launch planner validates nine base PK4 files (`base/pak000.pk4` through `base/pak008.pk4`) and the two additional RoE PK4s (`d3xp/pak000.pk4`, `d3xp/pak001.pk4`). It bounds ZIP metadata, rejects traversal, duplicate/case-colliding entries and paths/symlinks escaping app-private storage, and stages game data per profile. Commercial game data is not included. Multiplayer, online downloads and external mods are intentionally disabled on Android; the build inserts a no-socket networking implementation and launch arguments force dedicated networking and port off.

The host Release CMake configuration succeeded on x86-64 Linux with CURL disabled. A full host rebuild was attempted but the execution window expired during SDL/OpenAL compilation without a compiler diagnostic; no completed host executable is claimed. This is not Android ARM64. Android SDK Platform 36, NDK `28.2.13676358` and `adb` are absent here; no Android native libraries, merged APK or device result were generated. The native manifest remains fail-closed until the four-library AArch64 inventory passes SONAME/DT_NEEDED/dependency closure, JNI entrypoint, SHA-256 and 16 KB segment alignment checks. See [`docs/DHEWM3_ANDROID_RUNTIME.md`](docs/DHEWM3_ANDROID_RUNTIME.md), [`docs/VALIDATION_0.5.22.md`](docs/VALIDATION_0.5.22.md) and [`BUILD_STATUS.md`](BUILD_STATUS.md).


## Modular Engine Cores — RetroArch-style distribution foundation

OAgin is introducing a separate Core Store so each engine's ARM64 native bundle can be downloaded and updated independently from its GitHub Release. The first implementation branch is `feature/modular-engine-cores-library-scan-cache`.

The app discovers the current `oagin-engine-<engine-id>-<build-number>` Releases and expects the matching `OAgin-ARM64-<engine-id>-<build-number>.tar.gz` archive and SHA-256 sidecar. It installs each version into private app storage, checks the source manifest, the archive checksum, AArch64 ELF headers, 16 KB PT_LOAD alignment and every packaged native library hash, and only then changes the active-version pointer. A failed install preserves the prior version. An optional fine-grained GitHub token with Contents: Read-only permission is encrypted by Android Keystore; it is not embedded in the APK.

The first phase is intentionally fail-closed. It adds discovery, secure download, versioned storage and native loading primitives, but does **not** remove any current engine module from `app/build.gradle` or switch existing launch adapters to downloaded libraries yet. A downloaded Core is not considered a launchable engine until that engine's Activity/JNI bridge, renderer, touch/gamepad input, audio, process lifecycle, app-private data staging and update/rollback path have been migrated and tested on the target device.

The migration must proceed one engine at a time, starting with a known-good device baseline such as GZDoom. DOOM 3 BFG, Quake 4, OpenJK and every other runtime retain their current APK path until their own Core adapters pass. This prevents a single failed Core update from breaking the other engines.

For a new engine to be added without an OAgin APK update, it must implement a stable, versioned OAgin Core Host ABI already supported by the installed app. Engines requiring a new Java Activity, Android manifest declaration, permission or unsupported host ABI still need an app update until that generic host layer is complete. See [docs/ENGINE_CORES.md](docs/ENGINE_CORES.md).


## 2026-12-19 — follow-up: renderer angle and BFG callback validation

- Quake: FTEQW's upstream gl_screenangle controls the renderer framebuffer orientation independently of Android Activity orientation. Add -set gl_screenangle 0 to the freshly generated FTE manifest so previously retained FTE configuration cannot leave the renderer at a 90-degree angle. The already verified FTEQW Core remains #49090407738 and is not rebuilt.
- DOOM 3 BFG: the pinned BFG Android sys_android.cpp explicitly assigns ptr->mouseEvent = NULL. The Q3E JNI bridge does not invoke its onMouseEvent pointer; it only stores the value from the interface table. OAgin's callback guard now treats that one entry as optional and continues requiring the other engine callbacks. Availability is written to native stdout and Android logcat for the next device diagnostic.
- The BFG-only build selector is set to doom3bfg; Quake, FTEQW, Doom 3 and every other Core are excluded. Both fixes are covered by source-contract regression tests. Physical-device verification remains pending.


## 2026-12-19 — BFG regression assertion correction

- Narrowed the new mouseEvent regression test to check only the mandatory callback marker tuple, while asserting separately that the verifier rejects accidental reintroduction of mouseEvent into that tuple.
- No native engine source or binary changes; the next workflow remains a single BFG-only build.


## 2026-12-19 — exact upstream BFG mouse callback contract

- Corrected the documentation and regression to match the pinned BFG Android glue: it explicitly assigns a NULL mouse callback, while the two Q3E JNI send/queue entry points guard callback use. The verifier now checks those guards and the event-queue dispatch path rather than relying on a text-occurrence count.


## OAgin 0.5.82 — FTEQW landscape Surface gate and current BFG Core

- The 2026-12-19 device log confirms FTEQW startup occurred while Android still reported a portrait Surface (1080x1755, orientation 1), before the final 2388x1080 landscape Surface (orientation 2). The app requests landscape, but request time and actual Surface rotation are asynchronous.
- OAgin 0.5.82 delays FTEQW native library loading and startup until surfaceChanged()/onResume() sees a valid width-greater-than-height Surface and ORIENTATION_LANDSCAPE. The actual landscape Surface is then attached to FTEQW.
- No FTEQW native engine rebuild: verified Core #49090407738 is reused.
- DOOM 3 BFG Core #50529736283 has been built and installed, but the latest device log's two BFG launch attempts occurred before restarting OAgin's main process. The Core loader correctly rejected activation of the newer native library inside a process that had already loaded #50504228365. These attempts do not test the current Core.
- The app-only package pins BFG Core #50529736283 and reuses every other verified ARM64 engine artifact. Device testing remains required; CI is not gameplay certification.


## 2026-12-22 — RTCW standalone Engine Core integration

- The RTCW runtime is now split between an APK-owned Android/SDL host and a separately downloadable ARM64 Core. The host AAR is compiled without native libraries; the Core Store installs the seven pinned native libraries and their verified manifest into OAgin-private storage.
- Added strict Core loading and app-private VM module lookup for the cgame/qagame/UI modules, an idempotent source bootstrap, a standalone POSIX USTAR Core packager, a separate GPL corresponding-source asset and targeted per-engine checks.
- Updated the existing isolated ARM64 engine workflow to build/publish only RTCW when selected; other engine artifacts and their source/build jobs are not selected.
- Earlier runner output had already built and verified the native RTCW libraries, but failed at Gradle host packaging due to repeating an upstream patch. The corrected flow still needs a fresh runner build and Core Release publication. Physical-device launch, graphics, audio, touch/controller and lifecycle verification remains pending; RTCW is not yet claimed playable.
- Details and acceptance gates: [docs/RTCW_ANDROID_PORT_ANALYSIS.md](docs/RTCW_ANDROID_PORT_ANALYSIS.md).
