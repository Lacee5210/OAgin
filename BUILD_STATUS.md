# OAgin 0.5.42 — Restore complete Jedi game-data staging

## Regression diagnosis and correction

- The 0.5.40 folder-independent Jedi importer selected only files whose immediate parent exactly matched the directory containing the detected `assets0.pk3`. This differed from the previous importer, which retained the complete subtree below the game's `base/` directory, and could omit nested game-data files.
- Added `OpenJkGameDataStager`: it selects the complete subtree below the detected `assets0.pk3` parent (regardless of that directory's name) and maps the preserved relative paths into OAgin's private `game-incoming/base/` directory.
- The staging contract still requires the primary `assets0.pk3`, rejects traversal/control-character paths and case-colliding destination paths, and retains the existing PK3 validation in `OpenJkLaunchPlan`.
- Added JVM regression tests for ordinary `base/` layouts, arbitrary source-folder names, nested files, case-insensitive source matching, path traversal, duplicate paths and a missing primary package.
- This is an app-side staging correction. The OpenJK native C/C++ source and its attested ARM64 libraries are unchanged; the combined APK packaging workflow restores all eleven previously verified per-engine runtimes and does not rebuild them.

## Validation

- Python regression suite: **passed** on PR run [49097398769](https://github.com/Lacee5210/OAgin/actions/runs/49097398769) and main-branch run [49097514195](https://github.com/Lacee5210/OAgin/actions/runs/49097514195).
- Standalone Java 21 compile/smoke harness for `OpenJkGameDataStager`: **passed** (four focused scenarios: complete subtree, root-level marker, case collision and traversal rejection).
- Android Gradle/JVM test and APK assembly: **not yet run**. Package attempts [49097514096](https://github.com/Lacee5210/OAgin/actions/runs/49097514096) and [49098004552](https://github.com/Lacee5210/OAgin/actions/runs/49098004552) failed during runner setup because the self-hosted machine could not download actions/checkout from codeload.github.com:443. The failure happened before source checkout or Gradle and is not an application compile failure.
- A follow-up action-free packaging workflow is being introduced on branch [fix/actionless-apk-packaging-0.5.42](https://github.com/Lacee5210/OAgin/tree/fix/actionless-apk-packaging-0.5.42). It uses direct authenticated Git/LFS checkout, the cached Temurin JDK 21 and GitHub REST API helpers, avoiding third-party action archive downloads. This removes the observed codeload.github.com dependency; remaining SDK/source downloads are still checked by the build itself.
- The package workflow restores the ten individually verified engine Release assets and the earlier checksum-attested Xash3D artifact; it does not invoke any native engine build script. New helper tests cover Xash3D hash/path validation, APK sidecar validation and the no-engine-rebuild workflow contract.
- Eleven-engine checksum/provenance audit, Android Gradle/JVM tests and 16 KB APK alignment are still pending until the revised packaging workflow completes. No 0.5.42 APK has been produced yet.
- Actual Jedi Outcast SP / Jedi Academy SP and MP gameplay on a physical Android device remains a separate validation step; CI cannot establish device gameplay.

---

# OAgin 0.5.41 — Game-mode launch gating and Android startup diagnostics

## Reported defects addressed

- Added a separate **Jedi Knight II: Jedi Outcast Multiplayer** catalogue entry. The existing byte-exact Outcast retail product ID in `assets0.pk3` also marks this entry as DATA FOUND, regardless of the parent folder name.
- The current Android OpenJK binary set does not include a Jedi Outcast multiplayer client. The new entry therefore uses a metadata-only descriptor, is clearly marked catalogue-only, and never offers PLAY. No unsupported native game mode is claimed to work.
- The PLAY gate now checks `EngineAdapter.supportsGame(game.id)` as well as native-package readiness and data detection. Unsupported game/mode combinations are blocked before profile creation or Activity launch.
- Direct launch now honours a currently selected profile when its engine is an allowed option for the selected game; otherwise it falls back to the catalogue's primary engine.
- Launch hand-off exceptions are logged under `OAgin.Launch` and displayed in a failure dialog rather than a short toast. Success copy now states that Android accepted the Activity request; it no longer claims the native game has started.
- OpenJK's launch gate/SDL host and ioquake3's SDL Activity record library selection, SDL library-load state, process/lifecycle events and native Activity hand-off under `OAgin.OpenJK` and `OAgin.ioquake3`.

## Runtime and validation boundary

- FTEQW, OpenJK and GZDoom native libraries are reused from their individually verified, checksum-protected GitHub Release assets. They are **not rebuilt** for this application-source update.
- Android package version: **0.5.41** (versionCode 49).
- Native ELF/provenance checks prove that the packaged libraries meet the static ARM64 inventory and alignment contract; they do not prove that every engine starts successfully on a physical Android device.
- SDL/native process crashes that happen after Android accepts `startActivity()` cannot be caught by the launcher process. The new log tags make the failing stage identifiable; device-side launch and gameplay smoke tests remain required.
- **Published successfully:** the combined APK passed its app/JVM checks, full eleven-engine runtime-matrix audit, native SHA-256 attestation, APK content checks and 16 KB alignment verification. Release: [OAgin 0.5.41](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.41). APK: [OAgin-v0.5.41-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.41/OAgin-v0.5.41-Android-ARM64-debug.apk) (483,581,805 bytes; SHA-256: `676b2c13fe75d1b72f3ddeaf7b11e8d6b38677cdb9e665457b83b9c11ee03dca`).
- Validation record: [docs/VALIDATION_0.5.41.md](docs/VALIDATION_0.5.41.md). Full Python regression suite: 282 passed, 2 skipped; package workflow: success.
- Physical-device smoke tests remain pending. A successful ARM64/ELF/APK validation does not establish that a native engine starts and reaches gameplay on the target device.

---

# OAgin 0.5.40 — Folder-independent Jedi game identification

## Detection contract

Jedi titles are identified from the original product-id bytes embedded in their PK3 archives; the selected directory name is not used as a title signal.

- Jedi Outcast: byte-exact 165-byte retail product ID in `assets0.pk3`.
- Jedi Academy: byte-exact 165-byte retail product ID in `assets2.pk3`, with sibling `assets0.pk3` present in that same data directory.
- Jedi Academy SP and MP are listed for the same verified data set.
- Unknown or modified product IDs, wrong archive placement, conflicting identifiers, missing required Academy base data or unreadable archives produce an ambiguous result rather than a guessed title.

The detector reads the ZIP central directory and only the small `productid.txt` entry; it does not unpack the game PK3s. The OpenJK launch staging code maps sibling PK3 files into the private `base/` directory regardless of the source directory's name. OpenJK performs its own product ID and archive validation again at launch.

## Version and verification

- Android package version: **0.5.40** (versionCode 48).
- Retains the verified OpenJK ARM64 SP/MP runtime and the other engine payloads.
- Added unit tests for ZIP entry reads, exact retail product-id hashes, arbitrary directory names, wrong/mixed identifiers and incomplete installs.
- The package workflow runs the ZIP product-id reader, Jedi data inspector and catalog JVM unit-test classes before APK assembly. The separate Python regression workflow continues to run the complete Python suite.
- Physical-device SAF import and launch tests remain required.

---

---

# OAgin 0.5.39 — Jedi game-data detection and folder-scan repair

## Root cause and correction

The Android SAF scanner previously omitted the display name of the selected folder from every relative path. When the selected root was itself named "Jedi Academy" or "Jedi Knight II", the app received only base/assets0.pk3 and discarded the title context required to distinguish the two games. Manual assets0.pk3 selection also failed the path-based signature and could appear as NOT IMPORTED.

The scanner now prefixes the selected root's display name. Jedi assets0.pk3 candidates selected without sufficient path context are reported as AMBIGUOUS with instructions rather than disappearing from detection. Library scans also expose SAF access failures and file/folder counts instead of swallowing exceptions.

## Version and verification

- Android package version: **0.5.39** (versionCode 47).
- Retains the verified OpenJK ARM64 SP/MP native runtime and all other engine payloads.
- Added regression tests for Jedi Academy, Jedi Outcast, multiplayer data detection, manual file selection and SAF root path preservation.
- Actions artifact archival is best-effort; the GitHub Release upload remains the authoritative APK publication step.
- Device-side SAF-provider and game-launch checks are still required.

---

# OAgin 0.5.38 — OpenJK Android renderer viewport correction

## Rendering defect and source correction

The Android SDL backend sets the native SDL window to the actual SurfaceView width and height. OpenJK's SDL window setup previously retained the selected or persisted r_mode dimensions in glConfig, so the renderer's viewport could cover only a smaller lower-left rectangle while the Android surface and touch layer filled the screen.

The Android-only OAGIN_SyncAndroidRendererResolution guard now reads the created SDL window size and copies those dimensions into glConfig before fullscreen display-mode handling and EGL context creation. It is applied to both SDL window creation paths and rejects invalid dimensions. Regression coverage verifies the Android SDL surface-size contract and the ordering of the viewport correction.

## Version and verification

- Android package version: **0.5.38** (versionCode 46).
- Preserved Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP variants.
- Native ARM64 compilation, runtime provenance, 16 KB alignment, merged APK verification and release publication are performed by the self-hosted GitHub Actions package workflow.
- This source change is not yet a physical-device rendering attestation. Install and test the resulting APK on the target device before treating the visual correction as device-confirmed.

---

# OAgin 0.5.27 — Windows 11 / WSL nélküli ARM64 buildrendszer

## Windows build host hozzáadva

- PowerShell bootstrap készíti elő az MSYS2 UCRT64 környezetet, a JDK 21-et, a Windows Android SDK-t és a projekthez rögzített Windows NDK-kiadásokat.
- A command-line tools archívum SHA-256, az NDK r27c/r28c/r29 Windows ZIP-ek hivatalos SHA-1 összeggel, majd `source.properties` revízióval ellenőrzöttek.
- Az NDK-host feloldó `windows-x86_64` / `.exe` eszközöket választ, és a kiválasztott NDK LLVM könyvtárát a PATH elejére helyezi a Python ELF-verifikátorok számára.
- A Windows PowerShell futtató elvégzi az előellenőrzést, majd a 11 jelenleg integrált natív ARM64 motor buildjét futtatja. Az APK-összeállítás külön `-AssembleApk` kapcsolóval kérhető.
- A pontos motorlefedettséget és a három még nem integrált katalógusbejegyzés státuszát a `docs/WINDOWS11_ARM64_ENGINE_MATRIX.md` dokumentálja.

## Validáció

- Projekt pytest: **162 passed, 2 skipped** (164 összegyűjtött teszt); a futások három izolált csoportban történtek.
- Paraméterezett tesztek: **22 subtests passed**.
- Minden `scripts/` és `tools/` alatti Bash-szkript `bash -n` szintaktikai ellenőrzése sikeres.
- `python -m compileall -q scripts tools tests` sikeres.
- Szintetikus MSYS2-host ellenőrzés: `windows-x86_64`, `clang.exe` és `llvm-readelf.exe` útvonal helyes.
- Forrásarchívum-audit: **17/17 SHA-256 egyezés**, 0 hiba.
- Natív ARM64 futtatókörnyezet-állapot: **1/11 verified** (OpenJK); a tíz másik motor buildjét ezen a munkaterületen nem futtattuk le.

## Validációs korlát

A build környezetben nincs Windows 11 host, PowerShell, Windows NDK vagy Android SDK, ezért a PowerShell-szkripteket itt csak statikusan lehetett átnézni. **A tényleges Windows fordítás, APK-összeállítás és fizikai Android-eszköz tesztelés még nem történt meg.** A 11 motoros Windows build automatizálása nem teszi a még hiányzó natív portokat kész runtime-má: Zandronum és DarkPlaces csak katalógusbejegyzés, az OpenQ4 csomag pedig csak függőségi forrásokat tartalmaz.

---

# OAgin 0.5.26 — ARM64 runtime audit and source handoff

## Changes

- Retained eight additional uploaded engine/dependency source ZIPs in the companion source-archive parts, overlaid under `third_party/sources/` with a SHA-256 manifest: OpenJK, Xash3D, GZDoom, UZDoom, iortcw, OpenArena Engine, The Dark Mod and OpenQ4 dependency sources.
- Added `tools/audit_android_arm64_readiness.py`. It verifies each runtime's actual `jniLibs/arm64-v8a` inventory, manifest attestations, ELF64/AArch64 identity, SHA-256 provenance and 16 KB load-segment alignment. It also audits SDK/NDK prerequisites and retained source hashes.
- Split the complete source release into a core project archive and two source-archive companion parts; `docs/ENGINE_SOURCE_BUNDLE_INSTALL.md` documents the exact overlay extraction commands.
- Added a runtime matrix and machine-readable audit report. The tool never changes success flags or creates placeholder native libraries.
- Clarified source-only candidates: OpenQ4 dependencies do not include the Quake 4 engine; iortcw and The Dark Mod lack OAgin Android runtime ports; OpenArena is currently routed through ioquake3; restrictive Wolf3D source and unfiltered Serious Sam upload are not redistributed.

## Validation

- Python regression suite: **154 passed, 22 subtests passed**.
- Runtime audit: **1/11 verified**; OpenJK is the only module with a native payload passing current provenance/ELF/16 KB checks.
- All 17 retained engine/dependency source archives pass SHA-256 verification.
- SDK inventory confirms Platform 36, Build-Tools 36.0.0, Platform-Tools and Command-line Tools are present.
- The builder environment is missing Platform 35, SDK CMake 3.22.1, NDK r27c, NDK r28c and NDK r29.

## Important limitation

This release does **not** claim that the ten pending native runtime builds are complete. The required NDK packages are not present in the active workspace, and the Google SDK host could not be resolved. Additional upstream full Git checkouts are still required for the GZDoom Android port, Xash3D recursive submodules and GL4ES. The OpenQ4 upload is dependency-only and cannot produce a Quake 4 engine binary. No new Android `.so` libraries, merged APK or playable-engine claim were generated.

---

# OAgin 0.5.25 — ARM64 runtime hardening handoff

## Changes in this revision

- FTEQW: moved native library loading after `super.onCreate`; validated the runtime directory is under app-private storage; made launch-intent handling null-safe; added explicit SurfaceHolder attach/detach handling across resume/pause; added native shutdown on a worker thread; removed all `System.exit()` paths.
- Process isolation: FTEQW and Serious Sam now run in dedicated Android processes so native crashes or engine exit cannot directly terminate the OAgin launcher process.
- Builder correctness: added exact NDK `29.0.14206865` checks for Xash3D, including API 35 / NDK r29 early checks in the aggregate build script.
- Added regression coverage for the FTEQW lifecycle hardener, idempotence, private-data path checks, and manifest process isolation.

## Validation boundary

The FTEQW Activity compiled against Android API 36 `android.jar`; all 16 manifests parsed; the suite passed **150 tests plus 22 subtests**; and every `scripts/*.sh` file passed Bash syntax validation. Details are in `docs/VALIDATION_0.5.25.md`. The actual Android native build remains blocked: API 35, SDK CMake 3.22.1, NDK r27c/r28c/r29 are not installed; the workspace cannot resolve `dl.google.com`; and external full Git checkouts are required for Xash3D, GL4ES and the chosen GZDoom Android port.

The native runtime inventory remains **1/11 verified** (OpenJK). No new `.so` libraries, merged APK or playable runtime are claimed. These changes improve lifecycle/process safety and build preflight; they do not make the ten pending native runtimes complete.

---

# OAgin 0.5.24 — Android ARM64 builder handoff

## Builder tooling added

- `scripts/bootstrap_android_builder_linux.sh` imports the uploaded Command-line Tools, Platform-Tools, SDK Platform 36 and Build-Tools archives, then installs the pinned API 35/API 36, SDK CMake 3.22.1 and NDK packages through `sdkmanager`.
- `scripts/verify_android_builder_env.sh` checks JDK 21, host CMake 3.31+, Ninja, Android SDK API 35/36, Build-Tools 36.0.0, `adb`, SDK CMake 3.22.1, NDK 27.2.12479018 and NDK 28.2.13676358.
- `scripts/build_oagin_all_arm64.sh` is the strict all-engine entry point. It verifies Xash3D and GL4ES Git checkouts and the expected source commits before handing off to the existing 11-engine builder.
- `docs/ANDROID_BUILDER_LINUX.md` documents setup, source checkouts and commands.

## Handoff verification

- SDK Platform 36 rev. 2 was extracted and its package metadata recognized by `sdkmanager`.
- Build-Tools 36.0.0 and Platform-Tools were extracted; the local SDK manager recognized them.
- Uploaded source ZIPs for Chocolate Doom, dhewm3, FTEQW, ioquake3, Yamagi Quake II, QuakeSpasm and uHexen2 were SHA-256 compared against the release's retained source snapshots; all seven matched exactly.
- Existing OpenJK native bundle remains the only structurally verified ARM64 bundle: **1/11**.
- Full Python regression suite, including five new Android-builder tests: **147/147 passed**. Bash syntax checks passed for the new builder scripts and the aggregate engine builder.

## Build limitation

The uploaded SDK set does not contain SDK Platform 35, SDK CMake 3.22.1, NDK 27.2.12479018 or NDK 28.2.13676358. The workspace cannot resolve `dl.google.com`, so these missing packages could not be installed here. The full native build and Gradle APK packaging were therefore not run; no new `.so` files or APK are claimed. The full all-engine build also requires the Git metadata/submodules and commit pins described in `docs/ANDROID_BUILDER_LINUX.md`.

---

# OAgin 0.5.23 — Android ARM64 runtime status

## Yamagi Quake II 8.70 integration

OAgin adds `:yamagi-runtime`, `YamagiRuntimeAdapter`, an isolated `YamagiActivity` and explicit Quake II / The Reckoning / Ground Zero profiles. The vendor source is pinned to the supplied `quake2-8.70.zip` SHA-256, while SDL 2.32.10 is separately pinned and relocated to `com.oagin.yamagi.sdl` / `libYQ2S.so`.

The source-preparation path now supplies an Android `SDL_main`, a GLES3-only renderer build, app-private home/data directories, an Android library loader for `libgame.so` and `libref_gles3.so`, and 16 KB link flags. The game importer validates the required base PAKs and selected mission-pack PAKs, including header/directory/file bounds, safe virtual paths, duplicate/case-collision rejection and canonical package selection. Mods are disabled; commercial Quake II data is not bundled.

The Java launch-plan harness passed **12/12** positive/negative cases. The full project regression suite passed **142/142** tests. The source-preparation script was run repeatedly to check repeatability. The manifest records the reviewed source/CMake/GLES3 integration, but native build, ELF alignment, API 29 build and packaging attestations remain false.

## Current validation boundary

- Android SDK / NDK: **not installed or configured in this workspace**. The dedicated builder exits before CMake and does not create placeholder `.so` files. The Gradle Java-compile attempt could not download Gradle 9.6.0 because `services.gradle.org` was not resolvable from this workspace.
- Android ARM64 libraries / APK: **not built**. No Quake II device-playability claim is made.
- Runtime matrix: **1/11** verified; OpenJK remains the only structurally verified ARM64 bundle. Yamagi is source-integrated and launch-blocked until its four native libraries are built and verified.
- Touch controls are implemented in source (movement, look, fire, jump, use, run and menu), but cannot be device-tested in this environment.

See [`docs/YAMAGI_QUAKE2_ANDROID_RUNTIME.md`](docs/YAMAGI_QUAKE2_ANDROID_RUNTIME.md), [`docs/VALIDATION_0.5.23.md`](docs/VALIDATION_0.5.23.md), [`RELEASE_NOTES_0.5.23.md`](RELEASE_NOTES_0.5.23.md), [`docs/ENGINE_PORTING_MATRIX.md`](docs/ENGINE_PORTING_MATRIX.md) and [`ENGINE_INTEGRATION.md`](ENGINE_INTEGRATION.md).

---

# OAgin 0.5.22 — Android ARM64 runtime status

This report distinguishes source integration, Android ABI configuration, host/source checks, verified Android native binaries and physical-device playability. A Gradle ABI filter, static source checks or a host build do not prove that an Android ARM64 library exists.

## Integrated runtime matrix

| Runtime | ABI configured | Verified Android ARM64 libraries | 16 KB ELF alignment | Current state |
|---|---:|---:|---:|---|
| OpenJK (Jedi Outcast SP + Jedi Academy SP) | Yes | 9 | Pass | Imported bundle structurally verified; device smoke test pending |
| GZDoom / UZDoom | Yes | Not built | Pending | Adapter and source import/build flow prepared; fail-closed |
| FTEQW | Yes | Not built | Pending | Adapter and native build/verification flow prepared; fail-closed |
| Xash3D FWGS | Yes | Not built | Pending | Adapter and build path prepared; recursive upstream checkout required; fail-closed |
| Chocolate Doom / Heretic / Hexen / Strife | Yes | Not built for Android | Pending | Four host frontends source-integrated; Android build pending |
| uHexen2 / Hammer of Thyrion | Yes | Not built for Android | Pending | Source-integrated Android module and host client path; upstream SDL2 patch experimental |
| Serious Sam Classic: The Second Encounter | Yes | Not built for Android | Pending | LP64 source port, JNI/Activity, GRO staging and pinned NDK builder integrated; native build pending |
| QuakeSpasm | Yes | Not built for Android | Pending | Quake/Hipnotic/Rogue adapter, SDL/JNI namespace, static GL4ES/GLES2 path and pinned NDK builder integrated; native build pending |
| ioquake3 / Quake III / Team Arena / OpenArena | Yes | Not built for Android | Pending | Dedicated SDL Activity/JNI namespace, GLES2 renderer path, Quake3/Team Arena/OpenArena launch adapter, PK3/QVM validation and pinned NDK builder integrated; native build pending |
| dhewm3 / DOOM 3 / Resurrection of Evil | Yes | Not built for Android | Pending | Offline single-player module, SDL/JNI isolation, GL4ES/GLES2 and OpenAL Soft build pipeline, PK4 validation and NDK builder integrated; native build pending |

The global matrix is **1/10 Android-native runtimes verified**. OpenJK is the only current verified ARM64 native inventory. All incomplete modules remain fail-closed and are not represented as playable.

## dhewm3 integration (0.5.22)

- Added `:dhewm3-runtime`, `Dhewm3RuntimeAdapter`, a dedicated isolated SDL Activity and two explicit launch profiles: DOOM 3 1.3.1 and Resurrection of Evil. The activity loads `D3SL` followed by the selected `dhewm3` or `dhewm3roe` engine library.
- Pinned dhewm3 1.5.5, SDL 2.32.10 and OpenAL Soft 1.25.2 source archives by SHA-256. The Android build configures SDL as a unique `libD3SL.so`, OpenAL Soft statically with OpenSL ES, and GL4ES statically over an SDL-created GLES2 context. No additional `libGL.so` or OpenAL SONAME is introduced by this design.
- Android native output inventory is four libraries: `libD3SL.so`, `libdhewm3.so`, `libdhewm3roe.so` and the NDK-supplied `libc++_shared.so`. The latter is byte-hash pinned and is the only shared filename permitted across engine modules; the Gradle `pickFirst` is guarded by the cross-module identical SHA-256 audit.
- Added a private PK4 staging and launch plan. Base DOOM 3 requires `base/pak000.pk4` through `base/pak008.pk4`; Resurrection of Evil additionally requires `d3xp/pak000.pk4` and `d3xp/pak001.pk4`. The validator checks PK4/ZIP central-directory bounds, entry limits, malformed names, traversal, duplicate/case-colliding entries, symlink containment and app-private staging. Commercial PK4 files are not bundled.
- Multiplayer and online downloads are deliberately disabled in the Android source build: the platform build substitutes a no-socket networking stub, forces dedicated networking and port off in launch arguments, and blocks external mods. This is an offline single-player integration only.
- Added `scripts/prepare_dhewm3_source.py`, `scripts/build_dhewm3_android_arm64.sh`, `scripts/verify_dhewm3_native.py` and `scripts/write_dhewm3_provenance.py`. The native verifier requires ELF64/AArch64 shared objects, the exact SONAME and dependency graph, `SDL_main`, 16 KB `PT_LOAD` alignment and matching provenance hashes.

### dhewm3 verification boundary

Host Release CMake configuration succeeded for x86-64 Linux with CURL disabled. Compilation was attempted and progressed through SDL/OpenAL sources, but the available execution window expired before the full target completed; this is not counted as a passed full host build and is not an Android runtime. This workspace has no Android SDK Platform 36, NDK `28.2.13676358`, Android `llvm-readelf` or `adb`, so no Android ARM64 `.so`, APK or physical-device result was generated. The manifest correctly keeps `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29BuildVerified=false` and `androidDeviceSmokeTested=false`; the adapter remains fail-closed. The 13-case JVM launch-plan harness and AArch64 synthetic-ELF verifier fixture passed, but synthetic objects are test-only and are not shipped.

## dhewm3 detailed validation (0.5.22)

- Project-wide Python test suite: **132/132 passed**.
- dhewm3 JVM launch-plan/security harness: **13/13 passed**, covering DOOM 3 and RoE argument/data mapping, missing PK4s, malformed PK4/ZIP structures, duplicate and case-colliding entries, traversal, symlink escape, unsupported engine/game IDs and rejection of external mods.
- dhewm3 native verifier: accepted a synthetic four-library AArch64 ELF dependency graph with 16 KB `PT_LOAD` alignment and `SDL_main`. This validates verifier behavior only; the temporary synthetic files are not part of the product or release ZIP.
- Patched dhewm3 source configured successfully for a host Release build on x86-64 Linux with CURL disabled. A full rebuild was attempted in this environment but hit the execution time limit during SDL/OpenAL compilation without a compiler diagnostic; no completed host executable is claimed in this validation run.
- `android_net_disabled.cpp` passed host C++ syntax validation; the Android source patch removes network socket implementation and the app launch plan disables server mode/port.
- The Android native builder's missing-SDK check exits before CMake when SDK Platform 36 is unavailable. No `.so` is staged and no native success marker is set.
- SDL/JNI namespace audit passed for all ten runtime modules. `libD3SL.so` / `D3SL` / `com.oagin.dhewm3.sdl` is unique. The only permitted cross-engine basename, `libc++_shared.so`, is accepted only with identical pinned SHA-256 provenance.
- The host builder uses `CMAKE_DISABLE_FIND_PACKAGE_CURL=ON` to avoid accidentally linking a host system libcurl with unrecorded optional TLS/HTTP dependencies; Android networking is compiled out separately.

## ioquake3 integration (0.5.21)

- Added `:ioquake3-runtime`, `Ioquake3RuntimeAdapter`, fail-closed status verification, Activity and profile-private installer/launch planner for Quake III Arena, Team Arena and OpenArena.
- Pinned the supplied ioquake3 1.36 source ZIP (`18c8e7dcd42d1d4c31189020fcd0a4178ffbee9bb43c322cdc8d8f2cbc0e0023`) and SDL 2.32.10 source (`5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`). The preparation script rejects unsafe archive paths and patches the Android client into a shared `libioquake3.so` target.
- Isolated SDL under `libQ3SL.so`, loader `Q3SL` and Java/JNI package `com.oagin.ioquake3.sdl`; the importer changes the Java package and SDL native `SDL_JAVA_PREFIX` together.
- Android requests an OpenGL ES 2.0 context (`r_preferOpenGLES=1`) and statically links the GL2 renderer (`USE_RENDERER_DLOPEN=OFF`). Unlike QuakeSpasm, no GL4ES compatibility layer is required by this build configuration.
- Added baseq3, missionpack and baseoa staging. The PK3 validator checks ZIP central-directory paths, entry counts, expanded sizes, duplicate/case-colliding entries and the required `cgame.qvm`, `ui.qvm` and `qagame.qvm` modules; Team Arena also requires the base Quake III package and missionpack QVM. External mods remain disabled.
- Added touchscreen movement/action controls and a right-side relative mouse-look pad, releasing active keys/buttons when the Activity pauses or is destroyed.
- Host Linux Release CMake build succeeded for the client and SDL2 source targets. This produced a host x86-64 executable, not Android ARM64 libraries. The Android manifest remains fail-closed pending NDK `28.2.13676358`, API 29, AArch64 ELF, `SDL_main`, SONAME/DT_NEEDED, dependency closure, SHA-256 and 16 KB `PT_LOAD` verification.

### ioquake3 verification boundary

This workspace has no Android SDK/NDK or `adb`, so no `libQ3SL.so`, `libioquake3.so`, merged APK or device result was generated. A synthetic AArch64 pair was used to test the native verifier only; it is not bundled or represented as engine code. The 10-case JVM launch-plan harness passed Quake III, Team Arena and OpenArena argument/data checks plus malformed-PK3, path traversal, case-collision and path-containment rejection. The adapter refuses launch until native provenance and actual APK payload pass.

## QuakeSpasm integration (0.5.20)

- Added `:quakespasm-runtime`, `QuakeSpasmRuntimeAdapter`, status checks, launch planner, private installer and isolated SDL `QuakeSpasmActivity`.
- Pinned the uploaded QuakeSpasm source archive by SHA-256 and SDL 2.32.10 source archive by SHA-256. The CMake build compiles the reviewed Quake SDL2 source set and uses the engine's `gl_vidsdl.c` Android patch.
- Added unique SDL SONAME `libQS2S.so`, loader token `QS2S` and Java/JNI namespace `com.oagin.quakespasm.sdl`. The SDL importer rewrites both Java package names and native `SDL_JAVA_PREFIX` declarations so `FindClass`/JNI symbols remain consistent.
- Added a GL4ES static compatibility target (linked as `GL`, not packaged as a conflicting `libGL.so`). SDL creates a GLES2 context first; QuakeSpasm then supplies `SDL_GL_GetProcAddress` and framebuffer-size callbacks to GL4ES and explicitly initializes/closes it.
- The QuakeSpasm Activity requests the two runtime libraries in order, validates the argument array, and supplies on-screen movement, fire, jump, use, run, map and menu controls.
- Added launch profiles for Quake (`id1`), Scourge of Armagon (`hipnotic`) and Dissolution of Eternity (`rogue`). The installer stages only the required PAK files into private profile storage. The planner validates PACK headers, directory ranges, entry paths, duplicates, case collisions and symlink containment. Mission packs require the base `id1/pak1.pak`; external mods remain disabled.
- Commercial game data is not bundled. The builder requires a clean, externally supplied GL4ES Git checkout and a full 40-character expected commit SHA, Android SDK Platform 36 and NDK `28.2.13676358`.
- The manifest remains fail-closed: `gl4esSourceVerified=false`, `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29BuildVerified=false` and `androidDeviceSmokeTested=false` until a real native build and device test pass.

### QuakeSpasm verification boundary

The workspace has no `ANDROID_SDK_ROOT`, `ANDROID_HOME`, Android NDK, `adb` or GL4ES Git checkout. Thus no `libQS2S.so`, `libquakespasm.so`, merged APK or device result was generated. The build script exits before CMake when the SDK/NDK/GL4ES dependency is absent. The adapter refuses launch until both expected AArch64 libraries pass ELF/SONAME/dependency/SHA-256/16 KB checks and the manifest is attested.

## Serious Sam Classic integration (0.5.19)

- Added `:serioussam-runtime`, `SeriousSamRuntimeAdapter`, runtime status checks, launch plan, installer and private `SeriousSamActivity`/`SeriousSamSurface`.
- Curated source from `Serious-Sam-Android-master.zip`; source archive SHA-256: `24f35054cbb5fec0c5041bec953ddddbb34f6623276705684c902de98ffbc3ea`. The upstream checkout was not included as a second uncurated copy in the release ZIP.
- Kept the Serious Engine GPL-2.0 license notice. Removed the upstream commercial `SE1_10.gro` and `serious-sam.jks` from the workspace/package; no game archives or private signing keys are bundled.
- Audited LP64 assumptions rather than only changing the ABI filter. Serialized engine scalar types (`SLONG`, `ULONG`, `DWORD`, `LONG`, `INDEX`, `RESULT`) are fixed at 32 bits. Runtime pointer identity and pointer maps use `uintptr_t` or pointer-keyed STL containers. Android adapters require `sizeof(void*) == 8`.
- Relocated all JNI bindings to `com.oagin.serioussam`, exported one native shared entrypoint (`libSeriousSamOagin.so`) and retained `libc++_shared.so` as the only additional expected packaged library.
- Added the Android NativeWindow/GLES2 surface adapter, input/state JNI callbacks, on-screen controls, lifecycle pause/resume, error callbacks and a Back-key `Quit();` request. The Activity waits for the native-exit callback rather than abandoning the engine main thread.
- The native root uses static engine/game linkage for one JNI `.so`, NDK CMake, Android `arm64-v8a`, API 29, and 16 KB linker page alignment. The builder pins NDK `28.2.13676358` and verifies ELF header, `ET_DYN`, `DT_SONAME`, `DT_NEEDED`, dependency closure, JNI exports, hashes and every `PT_LOAD` alignment before attestation.
- The launch contract requires all eight Second Encounter archives: `SE1_00.gro`, `SE1_00_Extra.gro`, `SE1_00_ExtraTools.gro`, `SE1_00_Levels.gro`, `SE1_00_Logo.gro`, `SE1_00_Music.gro`, `1_04_patch.gro`, `1_07_tools.gro`. The engine copies them into profile-private `user_files/serioussam`. GRO validation opens the ZIP central directory, limits entry count and expanded-size metadata, rejects traversal/unsafe/case-colliding paths, and requires the base `Data/` tree. Mods are intentionally disabled.
- Runtime provenance keeps `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29Verified=false` and `androidDeviceSmokeTested=false` until the actual toolchain/build/device gates pass.

### Serious Sam verification boundary

The current environment exposes host CMake/Ninja/JDK, but no `ANDROID_SDK_ROOT`, `ANDROID_HOME`, Android NDK, `adb`, `llvm-readelf` or Android platform `android.jar`. Running `scripts/build_serioussam_android_arm64.sh` therefore fails closed with the explicit NDK requirement before invoking CMake. No `libSeriousSamOagin.so`, Android `libc++_shared.so`, merged APK or device result was generated in this workspace. Do not treat this source integration as a playable Android ARM64 engine yet.

## SDL and native-library namespace audit

| Engine | SDL/native filename / SONAME | Loader token | Java/JNI package |
|---|---|---|---|
| GZDoom | `libGZDM.so` | `GZDM` | `com.oagin.gzdoom.sdl` |
| Xash3D | `libXSH2.so` | `XSH2` | `org.libsdl.app` |
| OpenJK | `libOJK2.so` | `OJK2` | `com.oagin.openjk.sdl` |
| Chocolate Doom | `libCDSL.so` | `CDSL` | `com.oagin.chocdoom.sdl` |
| uHexen2 | `libH2SL.so` | `H2SL` | `com.oagin.uhexen2.sdl` |
| Serious Sam | `libSeriousSamOagin.so` | `SeriousSamOagin` | `com.oagin.serioussam` (not SDL) |
| FTEQW | `libftedroid.so` | `ftedroid` | upstream FTEDroid host |
| QuakeSpasm | `libQS2S.so` | `QS2S` | `com.oagin.quakespasm.sdl` |
| ioquake3 | `libQ3SL.so` | `Q3SL` | `com.oagin.ioquake3.sdl` |
| dhewm3 | `libD3SL.so` | `D3SL` | `com.oagin.dhewm3.sdl` |

The global matrix audit checks manifest-declared native basenames as well as present `.so` files, plus SDL SONAME and Java/JNI uniqueness. It reports no current collision; APK assembly is still blocked by incomplete native manifests. No `pickFirst` workaround is used to mask conflicts.

## Existing OpenJK native bundle

The separate supplied OpenJK runtime package has nine libraries in `openjk-runtime/src/main/jniLibs/arm64-v8a/`. They passed ELF64, little-endian, AArch64, `ET_DYN`, 16 KB `PT_LOAD` alignment and non-system dependency-closure checks. Manifest SHA-256 values match the actual files. The Android SDL host, merged APK and gameplay have not been tested on a device; commercial Jedi game data is not bundled.

## Build and verification gates

- Per-engine builders are coordinated by `scripts/build_all_arm64_runtimes.sh`.
- Serious Sam native builder: `scripts/build_serioussam_android_arm64.sh`.
- Serious Sam native verifier: `scripts/verify_serioussam_runtime.py`.
- Serious Sam APK verifier: `scripts/verify_serioussam_apk.py`.
- Matrix verifier: `scripts/verify_arm64_runtime_matrix.py`; the strict `--require-all` option must pass before the app APK task is invoked.
- Combined APK and 16 KB ZIP/ELF checks run after all per-engine attestations.

## Validation in this workspace

- Python regression suite: **132/132 passed** (`python3 -m unittest discover -s tests -v`).
- ioquake3 Java launch-plan/security harness: **10/10 passed**; QuakeSpasm Java launch-plan/security harness: **10/10 passed** on the host JVM, including Quake III, Team Arena and OpenArena launch arguments, PK3/QVM validation and rejection cases.
- Runtime matrix: **1/10**; OpenJK passes, nine engines remain pending. No new engine is marked Android-playable.
- SDL SONAME and Java/JNI package uniqueness: passed, including QuakeSpasm `libQS2S.so` / `QS2S` / `com.oagin.quakespasm.sdl`, ioquake3 `libQ3SL.so` / `Q3SL` / `com.oagin.ioquake3.sdl` and dhewm3 `libD3SL.so` / `D3SL` / `com.oagin.dhewm3.sdl`.
- Declared and present native-library basename collision audit: passed.
- QuakeSpasm and ioquake3 SDL package relocation: Java packages, JNI symbols and native `SDL_JAVA_PREFIX` were rewritten and checked together. ioquake3 source preparation and host Release CMake build passed; the result is x86-64 Linux, not Android ARM64.
- QuakeSpasm GL4ES patch checks: one init flag declaration; GLES2 context creation precedes explicit GL4ES initialization; GL4ES closes before SDL context destruction.
- ioquake3 native build's missing-SDK negative test: exits before CMake with the expected SDK Platform 36 requirement; no success flags or fake `.so` files were generated.
- ioquake3 PK3 launch plan: Quake III, Team Arena and OpenArena argument mappings pass; malformed PK3, path traversal, case-colliding entries, missing QVM/base data and out-of-profile paths are rejected.
- QuakeSpasm native build's missing-SDK negative test: exits before CMake with the expected SDK Platform 36 requirement; no success flags or fake `.so` files were generated.
- QuakeSpasm PAK launch plan: base, Hipnotic and Rogue cases pass; malformed PACK, path traversal, case-colliding entry, incomplete base data, invalid primary path and symlinked `pak1.pak` outside the profile are rejected.
- Serious Sam source inventory scan: no `.gro`, `.jks`, `.keystore` or `.p12` files in the release workspace/package.
- Serious Sam GRO launch-plan/security harness and native lifecycle source checks remain green.
- OAgin-authored `scripts/*.sh` syntax (`bash -n`) and OAgin `scripts/`, `tests/`, `tools/` Python syntax: passed. Legacy Python 2 utilities and CRLF shell samples inside vendored upstream trees were not normalized or treated as OAgin build scripts.
- Android SDK/NDK, Android platform jar, `adb`, device and QuakeSpasm/ioquake3 Android native binaries: unavailable; Android Gradle/APK and physical-device tests were not run.


See [`docs/DHEWM3_ANDROID_RUNTIME.md`](docs/DHEWM3_ANDROID_RUNTIME.md), [`docs/VALIDATION_0.5.22.md`](docs/VALIDATION_0.5.22.md), [`RELEASE_NOTES_0.5.22.md`](RELEASE_NOTES_0.5.22.md), [`docs/IOQUAKE3_ANDROID_RUNTIME.md`](docs/IOQUAKE3_ANDROID_RUNTIME.md), [`docs/VALIDATION_0.5.21.md`](docs/VALIDATION_0.5.21.md), [`docs/SERIOUS_SAM_ANDROID_RUNTIME.md`](docs/SERIOUS_SAM_ANDROID_RUNTIME.md), [`docs/VALIDATION_0.5.20.md`](docs/VALIDATION_0.5.20.md), [`docs/ENGINE_PORTING_MATRIX.md`](docs/ENGINE_PORTING_MATRIX.md) and [`RELEASE_NOTES_0.5.21.md`](RELEASE_NOTES_0.5.21.md).

**Release state:** dhewm3 is source-integrated and its CMake configuration, PK4/JVM validation and synthetic ELF verifier tests passed; a complete host build did not finish within this workspace execution window. ioquake3 passed its host Release/JVM validation. Neither has a verified Android ARM64 native build in this workspace. Serious Sam is source-integrated and has a dedicated ARM64-oriented LP64 port/build/verification pipeline. It is not yet an Android ARM64 binary runtime and is not declared playable. OAgin 0.5.22 remains a source release, not a complete ten-engine Android ARM64 APK.
