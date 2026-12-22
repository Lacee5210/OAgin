# OAgin — Android engine-porting matrix

> **Current project status (OAgin 0.5.44):** this file remains the historical source-ingestion and prioritization matrix originally prepared for OAgin 0.5.23; its old 1/11 snapshot is not the current package status. The 0.5.44 release validated all eleven ARM64 runtimes and 48 native library payloads in the combined APK, including hashes, dependency closure and 16 KB alignment. The app-only changes reused existing per-engine build artifacts; no native engine was rebuilt. [OAgin 0.5.44](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.44) is published. Physical-device launch/gameplay testing remains separate and pending. See [`../BUILD_STATUS.md`](../BUILD_STATUS.md), [`VALIDATION_0.5.43.md`](VALIDATION_0.5.43.md) and [`VALIDATION_0.5.44.md`](VALIDATION_0.5.44.md). The remainder of this document preserves the original port-candidate evidence and should not be read as a current per-engine build audit.

This matrix separates **source availability**, **Android platform support**, **OAgin adapter work**, and **playable-runtime verification**. A source archive, host build or catalogue entry is not evidence of a working Android ARM64 runtime.

## Runtime states

- **Adapter integrated** — OAgin can describe, validate and route a launch request to a runtime contract; it does not imply native code is present.
- **Source-prepared** — the source/build path and integration blockers are documented and checked.
- **Catalogue only** — the game/engine mapping exists, but no Android runtime adapter is ready.
- **Playable** — native ELF, package contents, Activity/JNI, renderer/audio/input and device checks have all passed. No engine in this release is marked playable.

## Prioritized candidates

| Priority | Engine / family | Supplied source evidence | Android / ARM64 status from supplied source | OAgin 0.5.7 action | Remaining blockers |
|---|---|---|---|---|---|
| 1 | Xash3D FWGS / GoldSrc | Android Gradle app, upstream `XashActivity`, SDL Java source contract, `configure-ninja.py` and ARM64 ABI configuration | Android project declares `ndkVersion = 29.0.14206865`, compile API 35 and Android-native build steps; upstream README requires a 64-bit-compatible game DLL set on a 64-bit engine | Concrete fail-closed adapter, dedicated module, OAgin-owned SDL Activity, isolated process, Half-Life/Blue Shift launch plan, private staging, SDL import, native/source/provenance/APK verifiers | Full recursive Git checkout and all dependencies; actual `.so` build; OAgin Gradle/APK build; compatible game DLLs and device tests |
| 2 | Chocolate Doom | CMake project, SDL discovery and README list Doom, Heretic, Hexen and Strife; `COPYING.md` contains GPL v2 | OAgin supplies its own SDL Activity and per-game shared entrypoints; ARM64 is configured and host Release compiles all four frontends | Integrated in OAgin 0.5.17: dedicated module/adapter, isolated SDL Java/JNI namespace, touch controls, private IWAD/mod staging, WAD/DEH validation and fail-closed build/APK verification | Android NDK `arm64-v8a` build, ELF/16 KB verification, final APK verification and physical-device renderer/audio/input tests |
| 3 | uHexen2 / Hammer of Thyrion | Hexen II 1.5.10 source, GPL-2.0, upstream experimental SDL2 patch | OAgin provides an isolated SDL Activity and ARM64 build script; host Release client compiles and exports SDL_main | Integrated in OAgin 0.5.18: dedicated module/adapter, unique `libH2SL.so`, Hexen II + Portal data staging, PAK validation and touch controls | Validate/replace experimental SDL2 Android patch, build NDK ARM64 ELF, verify dependencies/16 KB alignment, assemble APK and test on device |
| 4 | Serious Sam Classic: The Second Encounter | Android wrapper, CMake native build, Java surface/input layer and Serious Engine 1 source; GPL-2.0 engine | Upstream wrapper is armeabi-v7a-only; OAgin now has an LP64 audited arm64-v8a port and NDK 28.2/API 29 builder | Integrated in OAgin 0.5.19: dedicated module/adapter, JNI Activity, GLES2 NativeWindow surface, eight-GRO private staging, archive validation, touch controls, native/APK verifier | Execute the pinned Android NDK build; verify AArch64 ELF/JNI/dependencies/16 KB, assemble APK and test graphics/audio/input/pause/resume on device |
| 5 | QuakeSpasm (Quake / Hipnotic / Rogue) | QuakeSpasm SDL2 engine + static GL4ES compatibility; GPL-2.0 | Legacy OpenGL renderer requires GLES2 translation; SDL Java/JNI namespace must be isolated | Integrated in OAgin 0.5.20: adapter, private PAK staging, GL4ES GLES2 context bridge, unique `libQS2S.so`, NDK builder and fail-closed native verifier | Supply clean GL4ES checkout pinned by full SHA; build with NDK 28.2/API 29; verify ARM64 ELF/16 KB/JNI/SONAME; build APK and test renderer/audio/input on device |
| 6 | ioquake3 / OpenArena engine / iortcw | ioquake3 1.36 SDL source, Android client entrypoint and static GL2 renderer | ioquake3 source has an OAgin Android Activity/JNI/GLES2 port; supplied iortcw remains a separate candidate | Integrated in OAgin 0.5.21: Quake III/Team Arena/OpenArena adapter, `libQ3SL.so`, isolated SDL namespace, PK3/QVM staging and validation, touch-look controls and NDK builder/verifiers | Execute NDK ARM64 build, verify AArch64 ELF/SONAME/DT_NEEDED/16 KB, build APK and run device tests; iortcw remains separate |
| 6 | dhewm3 / The Dark Mod | CMake source trees; dhewm3 contains an unrelated Android ImGui sample | No complete Android engine application was found in the supplied tree | Existing descriptors retained | Engine-specific Android platform layer, native dependencies, data licensing and device tests |
| 8 | OpenJK | Jedi Academy SP (`code/`) and Jedi Outcast SP (`codeJK2/`); CMake project | Desktop build only; no Android manifest, SDL Android glue/source, JNI host or Android system layer in supplied ZIP | Concrete fail-closed OAgin adapter, separate Activity contract, Jedi SP launch plans, private `base/` staging and PK3 validation | Implement/verify Android SDL/JNI platform port, both SP targets, renderer/audio/input, native libraries, final APK and device gameplay tests |
| 9 | Yamagi Quake II 8.70 / Quake II, The Reckoning and Ground Zero | Supplied `quake2-8.70.zip` is the full Yamagi engine source; OpenQ4 ZIP is only a dependency source bundle | Desktop upstream source; OAgin prepares an Android SDL2 client and GLES3 ARM64 target | Integrated in OAgin 0.5.23: dedicated module/adapter, relocated SDL 2.32.10 Java/JNI (`libYQ2S.so`), `libyquake2.so` / `libref_gles3.so` / `libgame.so` contract, private PAK staging, strict archive validation and touch-look controls | Execute NDK 28.2/API 29 build; verify exact four ELF64/AArch64 libraries, SONAMEs/exports/dependencies/16 KB; assemble APK and physically test graphics/audio/input/lifecycle |
| 10 | Original Wolfenstein 3D source | Supplied archive is the 2012 original DOS source release, expects Borland C++ 3.0/3.1 and includes 16-bit assembly | No Android application/build; source README says it may not even build with modern toolchains | Kept out of the runnable catalog and Android runtime | Its included `LICENCE.DOC` grants only limited educational source use and prohibits redistribution/commercial exploitation of the software; a new port needs an independent legal review and clean replacement/permission path before integration |
| — | Freedoom | Freely licensed Doom-family game-data project | Game data, not an engine | Kept as data compatible with Doom-family runtimes | No runtime adapter should be created for Freedoom itself. |

| 11 | Need for Speed: Most Wanted (2005), original Xbox Black Edition | NFSMW-Recompiled-Mobile static XBE recompilation; original-Xbox NTSC-U image identity pinned | Private Android ARM64 builder prepared with NDK 28.2, SDL3/Vulkan, ELF/16 KB verifier | Added isolated nfsmw-xbox build target; not in all-pending and not public-release eligible | Owner-provided NTSC-U default.xbe with SHA-1 f636a16af04171089f879a4bed646e185c734233; OAgin Activity/JNI host, data staging, input adapter and device validation remain |
| 12 | Need for Speed: Most Wanted (2005), PC release | PC static recompilation from Speed.exe using pcrecomp, DXVK native and libadrenotools | Private Android ARM64 builder prepared with NDK 28.2, guest codegen, DXVK shader validation and ELF/16 KB verifier | Added isolated nfsmw-pc build target; not in all-pending and not public-release eligible | Exact supported Speed.exe SHA-256 80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c; matching server.dll, d3dx9_26.dll and SOUND/*.abk needed; OAgin NativeActivity/JNI adapter, data staging and device validation remain |

The Wolf3D archive is especially important to keep separate: its embedded `LICENCE.DOC` is a restrictive limited-use license, not a permissive open-source license. The old source snapshot must not be bundled or treated as an approved redistributable engine.

The Serious Sam Android README lists eight data archives for a complete Second Encounter installation: `SE1_00.gro`, `SE1_00_Extra.gro`, `SE1_00_ExtraTools.gro`, `SE1_00_Levels.gro`, `SE1_00_Logo.gro`, `SE1_00_Music.gro`, `1_04_patch.gro` and `1_07_tools.gro`. The catalog's `SE1_00.gro` is only a detection signature, not a completeness check.

## OpenJK source snapshot findings

The supplied `OpenJK-master.zip` SHA-256 is `f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295`. It contains the desktop CMake trees for Academy and Outcast single-player, but the CMake targets are not Android targets. `BuildJK2SPEngine` must be explicitly enabled for Jedi Outcast SP. The supplied `lib/SDL2` has no SDL2 `src/` tree or Android Java/JNI bridge. A separate `openjk-runtime.zip` was later supplied and its nine ARM64 native libraries passed ELF/AArch64/16 KB/dependency checks in OAgin 0.5.14. This is a structurally verified native bundle, not a fresh NDK build or device-playability claim; the SDL host and both game launch paths still need physical-device testing. See [`OPENJK_ANDROID_INTEGRATION.md`](OPENJK_ANDROID_INTEGRATION.md) and [`OPENJK_ANDROID_NATIVE_PORT.md`](OPENJK_ANDROID_NATIVE_PORT.md).

## uHexen2 / Hammer of Thyrion integration (0.5.18)

The source-only catalogue descriptor has been replaced by an OAgin Android runtime module for Hexen II and Portal of Praevus. The pinned source is uHexen2 1.5.10. `UHexen2Activity` uses a separately relocated SDL 2.32.10 Java/JNI namespace (`com.oagin.uhexen2.sdl`), unique SDL library alias `libH2SL.so` and engine library name `libuhexen2.so`.

The source-preparation script verifies the original source archive SHA-256, applies upstream `patches/sdl2.patch`, then applies OAgin changes for an app-private `-basedir` and SDLActivity `SDL_main` entry. The supplied upstream patch is explicitly experimental; it is not sufficient evidence for a completed Android platform port.

The launch planner accepts only base Hexen II and Portal of Praevus profiles, validates Quake PACK headers, directory bounds and entry extents, rejects unsafe paths and copies the data into private profile folders. Hexen II requires `data1/pak0.pak` and `data1/pak1.pak`; Portal of Praevus also requires `portals/pak3.pak`. Archive-only mods are disabled until directory-based mod behavior has been tested.

A host Release shared client was linked and exported `SDL_main`; host `readelf` showed ELF64 x86-64, `ET_DYN`, `libuhexen2.so` SONAME and host SDL dependency. This is not an ARM64 Android build. Android NDK `28.2.13676358`, API 29 and 16 KB segments are pinned in the native builder/verifier, but the tools are unavailable in this workspace. The manifest is pending and launch is blocked. See [`UHEXEN2_ANDROID_RUNTIME.md`](UHEXEN2_ANDROID_RUNTIME.md) and [`VALIDATION_0.5.18.md`](VALIDATION_0.5.18.md).

## Chocolate Doom OAgin integration (0.5.17)

The former metadata-only entry is now a concrete Android runtime module. Source versions are Chocolate Doom 3.1.1 and SDL 2.32.10, pinned by archive SHA-256 in the module manifest. `ChocolateDoomActivity` extends the relocated `com.oagin.chocdoom.sdl.SDLActivity`; its native loader selects one of four shared game entrypoints and loads the unique `libCDSL.so` SDL host.

The native entrypoints are `libcdoom.so` (Doom family/Final Doom/Freedoom), `libcheretic.so`, `libchexen.so` and `libcstrife.so`. OAgin validates and stages user-provided IWADs plus ordered WAD/DEH/BEX add-ons into private profile storage, validates WAD headers/directory bounds and rejects path escapes. Config/save directories are profile-local, touch controls are included, and commercial IWAD data is not bundled.

The four source frontends compile in host Release mode. A host linker issue that produced `libCDSL.so.` was found and fixed; `readelf` now confirms every frontend records `DT_NEEDED=libCDSL.so` and its expected `DT_SONAME`. This is **not** an Android ABI build: the workspace lacks Android SDK/NDK, so native provenance remains false and the launcher remains fail-closed. See [`CHOCOLATE_DOOM_ANDROID_RUNTIME.md`](CHOCOLATE_DOOM_ANDROID_RUNTIME.md), [`VALIDATION_0.5.17.md`](VALIDATION_0.5.17.md) and [`../BUILD_STATUS.md`](../BUILD_STATUS.md).

## Xash3D source snapshot findings

The uploaded `xash3d-fwgs-master.zip` SHA-256 is:

`060740d6590206b835b37127d656df278d81bab09c07b3e3ea236b968785b422`

The source README explicitly warns that GitHub ZIP archives omit external dependencies. The included `.gitmodules` lists engine dependencies such as `mainui_cpp`, renderer libraries, SDL-related components, game libraries and extras. `scripts/configure-ninja.py` also obtains SDL 2.32.8 and `hlsdk-portable` during Android configuration. The uploaded ZIP is therefore suitable for source review, but **not a sufficient reproducible build checkout**.

The OAgin XashActivity calls `System.loadLibrary("XSH2")` followed by `System.loadLibrary("xash")`. The build normalizer renames the SDL output/ELF SONAME to `libXSH2.so` and rewrites all dependent `DT_NEEDED` references before native verification. The runtime gate accordingly requires `libXSH2.so` and `libxash.so`, plus every additional native library present in the final ARM64 APK. XashActivity accepts `basedir`, `gamedir` and `argv` intent extras. OAgin's adapter uses those documented keys, but cannot launch until that Activity and its dependencies are imported.

## GoldSrc data boundaries

- Half-Life uses the `valve` game directory.
- The upstream Android launcher keeps `gamedir=valve` and passes non-base game directories with `-game <directory>`; OAgin's plan now follows that launch contract.
- Blue Shift uses `bshift`, requires the base `valve` data directory and is listed in the upstream `mobileHacksGames` set for the bundled mobile HLSDK path.
- Opposing Force uses `gearbox` and requires the base `valve` data directory, but the supplied launcher routes it through the separate `hlsdk-mega-build` game-library downloader. OAgin does not yet implement that external ARM64 game-library download/verification, so Opposing Force is deliberately blocked at launch even though its data can be detected and staged.
- OAgin only checks PAK container signatures and directory bounds as an initial gate. Xash3D remains responsible for full package parsing and game-version compatibility.
- OAgin does not bundle commercial GoldSrc game data.
- Archive-only profile mods are intentionally rejected for Xash3D. GoldSrc mods require game directories/game libraries; the current file-only mod profile model must be extended before enabling them.

## Build and verification order

1. Obtain a full Xash3D FWGS Git checkout with `git clone --recurse-submodules` (not another ZIP download).
2. The upstream README separately calls out two renderer submodules with `update = none`; initialize them explicitly as upstream documents: `git submodule update --init --checkout 3rdparty/nanogl 3rdparty/gl4es/gl4es`.
3. Run `scripts/verify_xash3d_source.sh` with `XASH3D_SOURCE_DIR` pointing to that checkout. The verifier rejects modified/conflicted submodules and strictly requires the Android build submodules (`mainui`, `xash-extras`, `nanogl`, `gl4es`) at their recorded Git revisions; optional upstream `update=none` submodules may remain absent.
4. Install the exact Android NDK version declared by the Xash Android project (`29.0.14206865`), Android SDK Platform 35, Python, CMake and Ninja.
5. Run `scripts/build_xash3d_upstream_android.sh` to build the upstream Android app and extract its ARM64 native libraries for review. This step does **not** integrate the upstream launcher UI into OAgin.
6. Import and adapt the upstream SDL Activity, required Java helpers, resources and runtime assets into `:xash3d-runtime`; keep OAgin as the only launcher UI.
7. Run `scripts/verify_xash3d_native.sh`, then Gradle unit tests, APK/ELF verification and on-device tests.
8. Only then may the Xash3D adapter be considered launch-ready.

## Serious Sam Classic: The Second Encounter integration (0.5.19)

The supplied Android wrapper uses a 32-bit-only `armeabi-v7a` build and cannot be used unchanged. OAgin now carries a curated Serious Engine 1 source tree and a separate Android library module, but does not claim the engine is already built for ARM64. The LP64 port fixes serialized scalar widths (`SLONG`, `ULONG`, `DWORD`, `LONG`, `INDEX`, `RESULT`) at 32 bits and changes pointer identities to `uintptr_t`/pointer-keyed containers. This prevents 64-bit pointers from being truncated while preserving legacy file/network data widths. An Android-side compile-time assertion requires 64-bit pointers.

The JNI host is relocated to `com.oagin.serioussam`; one `libSeriousSamOagin.so` shared entrypoint statically links the game and engine code, and `libc++_shared.so` is the only additional expected library. The Activity owns an OpenGL ES 2 `SurfaceView`, NativeWindow references are acquired/released during surface replacement, and input/state/error callbacks are marshalled to Java. Android Back requests the engine's own `Quit();` command and the Activity closes after the native main thread reports exit. This avoids abandoning the engine's pause loop or terminating the OAgin process.

The game installer requires eight Second Encounter GRO archives, validates their ZIP central directory and path metadata, rejects traversal and duplicate/case-colliding entries, requires the base `Data/` tree and stages all archives into an app-private profile home. External mods are blocked; commercial GRO data and upstream signing credentials are not bundled. The upstream Serious Engine GPL-2.0 notice remains included.

`scripts/build_serioussam_android_arm64.sh` pins NDK `28.2.13676358`, API 29, `arm64-v8a`, CMake static game linkage and 16 KB ELF linker alignment. `scripts/verify_serioussam_runtime.py` checks AArch64 `ET_DYN`, every `PT_LOAD` alignment, `DT_SONAME`, dependency closure, JNI exports and hashes before setting manifest flags. The APK verifier rejects bundled game data and signing keys. The workspace has no Android SDK/NDK, so the builder currently exits before CMake and the manifest remains deliberately fail-closed. See [`SERIOUS_SAM_ANDROID_RUNTIME.md`](SERIOUS_SAM_ANDROID_RUNTIME.md) and [`VALIDATION_0.5.19.md`](VALIDATION_0.5.19.md).

## QuakeSpasm Android integration (0.5.20)

The QuakeSpasm adapter is assigned to three game profiles: original Quake (`id1`), Scourge of Armagon (`hipnotic`) and Dissolution of Eternity (`rogue`). OAgin stages the validated `pak0.pak` and `pak1.pak` files to profile-private storage. Mission packs require the original base game PAKs. PACK validation checks the `PACK` signature, little-endian directory bounds, entry offsets/sizes, unsafe path components and duplicate/case-colliding paths. The planner also canonicalizes and confines `pak1.pak` so a symlink cannot escape the profile. External mods remain blocked until the engine's search path is safely integrated.

QuakeSpasm uses a dedicated SDL 2.32.10 Android package (`com.oagin.quakespasm.sdl`) and unique SDL SONAME `libQS2S.so`. The source relocation helper patches Java packages, JNI references and SDL's native `SDL_JAVA_PREFIX` macro together. The Android patch asks SDL for an ES 2.0 context, then calls GL4ES `set_getprocaddress`, `set_getmainfbsize` and `initialize_gl4es` after context creation; `close_gl4es` is called before context teardown. GL4ES is a static link dependency, so no shared `libGL.so` basename is added to the merged APK.

`scripts/build_quakespasm_android_arm64.sh` requires Android SDK Platform 36, NDK `28.2.13676358`, a clean GL4ES Git checkout and the exact expected 40-character commit SHA. It pins both uploaded source archives by SHA-256 and does not set manifest success flags until `libQS2S.so` and `libquakespasm.so` pass the AArch64 ELF, `DT_SONAME`, `DT_NEEDED`, dependency-closure, SHA-256 and 16 KB `PT_LOAD` checks. The workspace has no Android toolchain or GL4ES checkout, so these native libraries are not built and the runtime manifest remains pending. See [`QUAKESPASM_ANDROID_RUNTIME.md`](QUAKESPASM_ANDROID_RUNTIME.md) and [`VALIDATION_0.5.20.md`](VALIDATION_0.5.20.md).


## ioquake3 Android runtime integration (0.5.21)

The OAgin module supports Quake III Arena (`baseq3`), Team Arena (`missionpack`) and OpenArena (`baseoa`). It uses `com.oagin.ioquake3.sdl`, SDL `libQ3SL.so` / loader `Q3SL`, and engine library `libioquake3.so`. Java classes and native `SDL_JAVA_PREFIX`/JNI names are relocated together. The renderer selects an ES 2.0 context and statically links the GL2 renderer, avoiding a shared GL4ES/GL library collision.

The launch plan validates PK3 central directories, QVM files, entry count/expanded-size limits, path traversal, duplicate and case-colliding paths. Team Arena also requires the base Quake III package and its missionpack QVM. Game packages are profile-private and commercial data is not bundled. External mods remain disabled.

The host Linux Release CMake build and 10-case JVM launch-plan/security harness passed. The resulting host executable is x86-64 Linux. Android SDK Platform 36 and NDK `28.2.13676358` are absent; no Android ARM64 `.so`, APK or physical-device test was generated. See [`IOQUAKE3_ANDROID_RUNTIME.md`](IOQUAKE3_ANDROID_RUNTIME.md) and [`VALIDATION_0.5.21.md`](VALIDATION_0.5.21.md).


## Return to Castle Wolfenstein — standalone Android Core integration (2026-12-22)

The OAgin main branch now contains the isolated `:rtcw-runtime` Android host, fail-closed game-data validation, an app-private Core loader, and an iortcw patch that loads the native cgame/qagame/UI modules from the active Core directory. The Android host AAR intentionally contains no native RTCW libraries. A separate Core archive contains the seven ARM64 libraries, provenance, SHA-256 inventory and license notices; the corresponding GPL source and OAgin patches are published as a second asset. The existing per-engine workflow can select `rtcw` by itself, and the build cache is isolated under `.cache/rtcw`.

The final RTCW-only workflow [#51050588562](https://github.com/Lacee5210/OAgin/actions/runs/51050588562) completed successfully. It compiled the seven ARM64 native libraries with NDK 28.2.13676358, verified AArch64/SONAME/DT_NEEDED/16 KB alignment and SHA-256 provenance, passed 14 Python integration tests and 7 Android host JUnit tests, compiled the app-side Java adapter, and built the release host AAR without embedding native engine libraries. The independent Core and GPL source packages were published at [oagin-engine-rtcw-51050588562](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-rtcw-51050588562), each with a SHA-256 sidecar. The Core Store naming convention is compatible with its existing GitHub Releases parser. Commercial game data is user-provided. **Physical-device installation, first gameplay launch, graphics, audio, input and lifecycle checks remain pending; RTCW is not yet device-verified or marked playable.** See [RTCW_ANDROID_PORT_ANALYSIS.md](RTCW_ANDROID_PORT_ANALYSIS.md) for asset names, hashes and the detailed CI record.
