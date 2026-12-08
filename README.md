# OAgin 0.5.27 — Windows 11 / WSL nélküli ARM64 buildrendszer

OAgin 0.5.27 adds a Windows 11 x64 build host for the project's existing Android ARM64 native-engine pipelines. It uses MSYS2 UCRT64 for GNU/POSIX build tools and the Windows-native Android SDK/NDK binaries; WSL or a Linux virtual machine is not required. The release also retains the previous ARM64 runtime-readiness audit and the verified source-archive bundle.

**Windows build guide:** [`docs/WINDOWS11_ANDROID_ARM64_BUILD.md`](docs/WINDOWS11_ANDROID_ARM64_BUILD.md). Start with `scripts/windows/Bootstrap-OAginWindowsArm64.ps1`, then run `scripts/windows/Invoke-OAginArm64Build.ps1 -PreflightOnly` before starting a full native build.

**Source bundle:** the complete release consists of the main `OAgin-0.5.27-source.zip` plus three `OAgin-0.5.27-engine-sources-part*.zip` files. Extract all four into the same parent directory; see [`docs/SOURCE_BUNDLE_INSTALL.md`](docs/SOURCE_BUNDLE_INSTALL.md).

**Important build status:** only OpenJK currently has a verified ARM64 native library bundle (9 shared libraries). The remaining ten integrated modules are source/build-integrated to varying degrees, but their Android ARM64 native outputs have not been produced in this build session. No placeholder `.so` files or false success attestations were created.

The new audit tool checks actual JNI library files against provenance manifests, ELF64/AArch64 machine identity, SONAME/dependency closure, SHA-256 hashes and 16 KB `PT_LOAD` alignment. It also verifies all retained source archive hashes and lists the missing Android SDK/NDK prerequisites.

**Additional source-candidate findings:**
- The uploaded OpenQ4 dependency archive contains SDL3 3.4.18 and OpenAL Soft, but no Quake 4 engine source.
- iortcw and The Dark Mod source snapshots are retained, but neither currently has an OAgin Android runtime module.
- OpenArena is supported through the ioquake3 runtime profile; its separate engine source is retained for reference.
- The original Wolfenstein 3D source archive is excluded because its license is restrictive. The raw Serious Sam source archive is also excluded because it contains material that must not be redistributed; the curated source subset remains in `serioussam-runtime`.

**Audit:** `python3 tools/audit_android_arm64_readiness.py --root . --sdk-root "$ANDROID_SDK_ROOT"`.

**Builder:** `scripts/build_all_arm64_runtimes.sh` remains the strict aggregate build entry point. The build requires Android SDK Platform 35/36, SDK CMake 3.22.1 and the pinned Windows NDK distributions r27c/r28c/r29. The 0.5.27 Windows build scripts have been validated statically and through host-independent test suites in this workspace; no Windows host/PowerShell/NDK was available here, so a Windows native compile and physical-device tests have not yet been run.

The retained source archives are included under `third_party/sources/`; their SHA-256 values are checked by the readiness audit. See [`BUILD_STATUS.md`](BUILD_STATUS.md), [`docs/ARM64_RUNTIME_BUILD_MATRIX_0.5.26.md`](docs/ARM64_RUNTIME_BUILD_MATRIX_0.5.26.md), [`docs/ARM64_RUNTIME_READINESS_0.5.26.md`](docs/ARM64_RUNTIME_READINESS_0.5.26.md), [`docs/VALIDATION_0.5.26.md`](docs/VALIDATION_0.5.26.md) and [`third_party/SOURCE_ARCHIVE_MANIFEST.json`](third_party/SOURCE_ARCHIVE_MANIFEST.json).

**Version:** 0.5.27  
**Version code:** 35  
**Minimum Android app version:** Android 10 (API 29)  
**Target SDK:** 36  
**Application ID:** `com.oagin.app`

---

## 0.5.22 — dhewm3 / DOOM 3 Android source integration

OAgin now contains a dedicated `:dhewm3-runtime` Android module and `Dhewm3RuntimeAdapter` for DOOM 3 1.3.1 and Resurrection of Evil. The isolated SDL/JNI host uses `com.oagin.dhewm3.sdl` and the unique `libD3SL.so` SONAME. The engine variants build as separate `libdhewm3.so` and `libdhewm3roe.so` targets. Android CMake links OpenAL Soft statically with OpenSL ES and GL4ES statically over an SDL GLES2 context.

The game-data importer validates all nine base PK4 packages (`base/pak000.pk4`–`pak008.pk4`) and, for Resurrection of Evil, the additional `d3xp/pak000.pk4` and `pak001.pk4`. It checks archive bounds, traversal, duplicate/case-colliding entries, symlink escapes and app-private storage. Commercial PK4 files are not bundled. The Android engine is offline/single-player only: network socket implementation, server mode, external mods and online downloads are disabled.

The dhewm3 1.5.5, SDL 2.32.10 and OpenAL Soft 1.25.2 source archives are SHA-256 pinned. The host Linux Release CMake configuration succeeded with CURL disabled; a full compile attempt hit the workspace time limit during SDL/OpenAL compilation, so no completed host executable is claimed. The host target is x86-64, not Android ARM64. The 13-case JVM launch-plan test, native synthetic-AArch64 verifier fixture and complete project suite passed.

**Android runtime boundary:** Android SDK Platform 36 and NDK `28.2.13676358` are not installed in this workspace. No Android `.so`, combined APK or device result was generated. The native manifest remains fail-closed and blocks launch until the four-library `arm64-v8a` inventory passes ELF, JNI/SONAME/dependency, SHA-256 and 16 KB alignment verification.

The current regression suite passes **132/132** tests. The ten-engine Android ARM64 matrix remains **1/10**: OpenJK is the only engine with a verified Android ARM64 native bundle; the remaining nine modules are pending native builds. SDL SONAME/JNI namespaces and declared native-library basenames pass the collision audit. See [`BUILD_STATUS.md`](BUILD_STATUS.md), [`ENGINE_INTEGRATION.md`](ENGINE_INTEGRATION.md), [`docs/DHEWM3_ANDROID_RUNTIME.md`](docs/DHEWM3_ANDROID_RUNTIME.md), [`docs/VALIDATION_0.5.22.md`](docs/VALIDATION_0.5.22.md) and [`RELEASE_NOTES_0.5.22.md`](RELEASE_NOTES_0.5.22.md).

### Android ARM64 runtime status (0.5.22)

| Engine | Android ARM64 libraries | Current result |
|---|---|---|
| OpenJK | 9 imported, structurally verified | Device smoke test pending |
| GZDoom | Not built | Pending |
| FTEQW | Not built | Pending |
| Xash3D | Not built | Pending; full recursive source checkout required |
| Chocolate Doom | Host frontends verified; Android libraries not built | Pending |
| uHexen2 | Host client source/link verified; Android libraries not built | Pending; upstream SDL2 patch experimental |
| Serious Sam | LP64 source port/build pipeline integrated; Android libraries not built | Pending |
| QuakeSpasm | Android adapter and GL4ES/GLES2 build path integrated; native libraries not built | Pending; NDK and pinned GL4ES checkout required |
| ioquake3 | Host Release build and JVM PK3 checks passed; Android libraries not built | Pending |
| dhewm3 | Host CMake configuration and JVM PK4 checks passed; full host compile not completed; Android libraries not built | Pending; Android SDK/NDK unavailable |

All ten runtime modules target `arm64-v8a`, but ABI filters and host builds do not substitute for Android-native binaries. The strict matrix audit reports 1/10 verified and blocks combined APK release until all engine manifests and native inventories are attested.

**Version:** 0.5.22  
**Version code:** 30  
**Minimum Android app version:** Android 10 (API 29)  
**Target SDK:** 36  
**Application ID:** `com.oagin.app`

---

## Previous releases

## 0.5.21 — ioquake3 Android source integration

OAgin added the `:ioquake3-runtime` Android module and adapter for Quake III Arena, Team Arena and OpenArena. It includes an isolated SDL/JNI namespace (`com.oagin.ioquake3.sdl`), unique `libQ3SL.so` SONAME, GLES2 renderer path, private PK3/QVM staging and touch controls. A host Linux Release build and JVM launch-plan harness passed; Android ARM64 binaries and the final APK were not built in that release.

## 0.5.19 — Serious Sam Classic: The Second Encounter ARM64 source port (previous release)

OAgin now contains a dedicated `:serioussam-runtime` Android library module, a concrete `SeriousSamRuntimeAdapter`, a private game Activity and a native Serious Engine 1 Android entrypoint. The supplied 32-bit-only Android wrapper was not made 64-bit by changing an ABI filter: its data model has been audited and ported for LP64. Engine scalar fields used by save/network/graphics code remain fixed-width 32-bit (`SLONG`, `ULONG`, `DWORD`, `LONG`, `INDEX`), while pointer identities use `uintptr_t` or pointer-keyed containers. The native build is configured for `arm64-v8a`, Android API 29, NDK `28.2.13676358`, GLES2/ANativeWindow and 16 KB ELF segments.

The Android integration provides a `SurfaceView`, JNI input/state callbacks, joystick/action touch controls, lifecycle pause/resume and an orderly native `Quit()` path when Android Back is pressed. The adapter stages the eight required Second Encounter GRO archives into a profile-private home directory. GRO is a ZIP container: the importer validates the central directory, entry count/expanded-size metadata, traversal components, duplicate/case-colliding names and the primary `Data/` tree before copying. External mods remain disabled. Commercial game data and upstream signing credentials are explicitly excluded from the module and release package; the Serious Engine GPL-2.0 notice is retained.

**Android binary boundary:** this workspace has no `ANDROID_SDK_ROOT` / `ANDROID_HOME` or Android NDK. The Serious Sam native builder was checked for fail-closed behavior and correctly stops before CMake when NDK `28.2.13676358` is unavailable. No Android ARM64 `.so`, combined APK or device-playability claim is produced in this release. Its manifest keeps native-build, 16 KB and API 29 verification flags false, and the app blocks launch until verified binaries are imported. This is an ARM64 source port/build pipeline, not yet a completed Android ARM64 runtime.

The current project regression suite passes **95/95** tests. The seven-engine ARM64 matrix remains **1/7**: OpenJK is the only engine with an imported, structurally verified Android ARM64 native bundle. The other six engines—including Serious Sam—remain fail-closed pending their native builds. The matrix verifies SDL SONAME/JNI package uniqueness and declared native-library basename collision absence. See [`BUILD_STATUS.md`](BUILD_STATUS.md), [`docs/SERIOUS_SAM_ANDROID_RUNTIME.md`](docs/SERIOUS_SAM_ANDROID_RUNTIME.md), [`docs/VALIDATION_0.5.19.md`](docs/VALIDATION_0.5.19.md) and [`RELEASE_NOTES_0.5.19.md`](RELEASE_NOTES_0.5.19.md).

### Android ARM64 runtime status (0.5.19)

| Engine | Android ARM64 libraries | Current result |
|---|---|---|
| OpenJK | 9 imported, structurally verified | Device smoke test pending |
| GZDoom | Not built | Pending |
| FTEQW | Not built | Pending |
| Xash3D | Not built | Pending; full recursive source checkout required |
| Chocolate Doom | Host frontends verified; Android libraries not built | Pending |
| uHexen2 | Host client source/link verified; Android libraries not built | Pending; upstream SDL2 patch experimental |
| Serious Sam | LP64 source port and Android build pipeline integrated; native libraries not built | Pending; NDK and device verification required |

All seven Gradle runtime modules target `arm64-v8a`, but ABI filters and source-level checks do not substitute for Android-native binaries. The strict matrix audit reports 1/7 verified and blocks combined APK release until every engine manifest and native inventory is attested.

**Version:** 0.5.19  
**Version code:** 27  
**Minimum Android app version:** Android 10 (API 29)  
**Target SDK:** 36  
**Application ID:** `com.oagin.app`

## 0.5.14 and earlier — historical OpenJK integration validation milestones

This update adds a dedicated OpenJK integration regression suite and records the actual validation boundary. Both Jedi titles are wired to the OAgin adapter, but the Android native engine remains launch-blocked because the uploaded upstream source is missing Android SDL/JNI platform support.

- 19 Python integration/regression tests pass.
- OpenJK source-readiness inspection correctly reports Android port blockers.
- The native verifier rejects the ZIP-only source and clears stale success flags.
- Android Gradle compilation was not possible in this environment because Gradle distribution download and Android SDK/NDK access were unavailable.

## 0.5.7 — OpenJK Jedi Knight integration groundwork

This release adds OpenJK as a concrete OAgin engine adapter for Jedi Knight II: Jedi Outcast and Jedi Academy single-player. It adds title-specific profiles, private `base/` data staging, bounded PK3 structure checks and an isolated Android runtime module with an explicit JNI/SDL host contract.

**Runtime boundary:** the uploaded OpenJK tree is a desktop CMake source snapshot, not an Android port. It lacks Android SDL Java/JNI glue, the Android system layer and SDL2 source. No ARM64 native runtime or final APK has been built; OpenJK therefore remains launch-blocked and neither Jedi title is yet claimed playable. Commercial game data is user-supplied and is never bundled.

### 0.5.7 changes

- Replaced the OpenJK metadata descriptor with a concrete fail-closed `OpenJkRuntimeAdapter` and a dedicated `:openjk-runtime` Android library.
- Added Jedi Outcast SP (`jko`) and Jedi Academy SP (`jka`) launch mapping, private per-profile `base/` staging and save/config home directories.
- Added PK3 central-directory checks, traversal/duplicate-path rejection and validation of all present `assetsN.pk3` packages. Archive-only mods are blocked until `fs_game` integration is implemented.
- Added JNI API/capability checks for native start, pause, resume and shutdown hooks; the diagnostic Activity cannot make the runtime appear ready by itself.
- Added source-readiness, native ELF/16 KB alignment, source provenance, SHA-256 and final-APK verification scripts.
- Documented the missing Android port components and required device test gates in `docs/OPENJK_ANDROID_INTEGRATION.md`.

## 0.5.6 — Xash3D SDL/JNI Android integration

This release adds an OAgin-owned SDL-based Xash3D Activity, process isolation, explicit upstream SDL Java-source import, native-library dependency checks, per-library SHA-256 attestation and a final APK verifier. OAgin remains the only launcher UI; the upstream Xash launcher UI and commercial game data are not bundled.

**Runtime boundary:** the supplied Xash3D ZIP omits Git metadata and external Git submodules, and this build workspace has no Android SDK/NDK or connected device. The native ARM64 libraries, actual APK and physical-device playability are therefore not yet verified. The Xash3D adapter remains fail-closed until the full recursive source checkout is built and the final OAgin APK passes the new verification gate.

### 0.5.6 changes

- Added `su.xash.engine.XashActivity`, extending upstream SDL `SDLActivity` and loading `SDL2` before `xash`.
- Declared the Activity as non-exported in a separate `:xash3d` process so upstream engine teardown does not terminate the OAgin launcher process.
- Added controlled Xash environment and command-line hand-off using the upstream `XASH3D_GAME`, `XASH3D_BASEDIR`, `XASH3D_RODIR` and crash-directory contract.
- Added SDL 2.32.8 Java-source importer and preserved SDL's license notice.
- Extended the native build pipeline to record exact Xash3D, SDL and HLSDK source commits and per-library SHA-256 values.
- Strengthened ELF verification with `DT_NEEDED` dependency closure, 16 KB `PT_LOAD` alignment, architecture and symlink checks.
- Added on-device native-library hash verification and an APK verifier for Activity/SDL DEX presence, ARM64 library inventory and commercial game-data exclusion.
- Added a one-command OAgin test/build/APK-verification script and a dedicated Windows 11/WSL2 Xash3D build guide.
- Added 10 targeted regression tests for runtime Activity, manifest isolation, source fail-closed behavior and native ELF integrity.

## 0.5.5 — GoldSrc source-preparation and engine-porting groundwork

This release prepares the next Android engine integration without claiming that any newly researched source tree is already playable. It adds a fail-closed Xash3D FWGS adapter/launch contract, Half-Life family data profiles, a source/build readiness checklist, and source-only catalogue entries for the supplied Chocolate Doom, uHexen2 and Serious Sam projects. A source/license review also excludes the supplied original Wolfenstein 3D DOS source from the runtime catalogue because its bundled limited-use license is not a permissive redistributable license.

**Historical runtime boundary at OAgin 0.5.7:** Xash3D's supplied GitHub ZIP was not a complete reproducible checkout because upstream dependencies are Git submodules. Serious Sam was then an old 32-bit-only (`armeabi-v7a`) source candidate; it has since been source-integrated with an LP64 port and dedicated adapter in 0.5.19. Chocolate Doom and uHexen2 were also integrated in later releases. None of those source integrations alone proves Android ARM64 playability.

### 0.5.5 changes

- Added isolated `:xash3d-runtime` module and `Xash3dRuntimeAdapter` with fail-closed checks for the upstream Activity class, every packaged ARM64 ELF, runtime provenance and 16 KB-alignment attestation.
- Added Xash3D launch planning for Half-Life and Blue Shift; validates the GoldSrc PAK header and directory bounds, follows the upstream `gamedir=valve` / `-game bshift` launch contract, and blocks Opposing Force until its separate ARM64 game-library pipeline is implemented.
- Added private staging for the complete `valve`, `gearbox` and `bshift` folder trees. Archive-only mods are intentionally disabled until the GoldSrc directory/game-library model is implemented.
- Added source-check, upstream Android build/extraction and native ELF/16 KB verification scripts. Extraction alone does not make the runtime launchable.
- Added candidate metadata for Chocolate Doom and uHexen2, while preserving the supplied Serious Sam Android source as an ARM64-port-pending candidate.
- Added `docs/ENGINE_PORTING_MATRIX.md`, `docs/ANDROID_ENGINE_PORT_TEMPLATE.md` and `third_party/ENGINE_SOURCE_INVENTORY.md` to standardize future ports and preserve exact uploaded-source provenance.
- Corrected Xash3D recursive-submodule detection and strengthened the malformed PAK regression fixtures.

## 0.5.4 — FTEQW Quake-family Android adapter

This release adds a dedicated `:fteqw-runtime` Android library and a concrete FTEQW adapter around the upstream FTEDroid native Activity. The adapter, data staging, profile launch planner, provenance checks and reproducible CMake/NDK build scripts are integrated into OAgin.

**Runtime boundary:** the supplied FTEQW source archive and Android support assets are retained in this release, but the ARM64 `libftedroid.so` has not been built in this workspace. No Android SDK/NDK or Gradle distribution was available for a real package build. The runtime therefore remains launch-blocked; this source archive is not a playable APK. The adapter marks itself available only after native ELF verification, APK verification and the Android 10 test gate.

### 0.5.4 changes

- Replaced the FTEQW catalogue placeholder with a registered `FteqwRuntimeAdapter` and a separate Android library module.
- Imported the upstream FTEDroid Activity and only engine-side touch/config assets. OAgin's small local Activity patch passes the profile's private runtime directory and ignores null VIEW/data intents; it is explicitly not submitted upstream.
- Added per-game FTE manifest planning for Quake, both Quake I mission packs, Quake II, both Quake II mission packs, Quake III Arena and Hexen II.
- Mission-pack profiles require and validate the original base-game PAK in addition to the expansion package.
- Game import preserves the complete selected game-directory contents and nested files instead of copying only the detected signature package. Commercial game data remains external to the APK.
- Added bounded PAK directory-entry and PK3 ZIP-path checks, private staging containment, exact mod-directory validation and PAK/PK3-only active add-on installation.
- Added source-archive and engine-asset SHA-256 provenance, import/build scripts, an ARM64 ELF/16 KB verifier, APK content/zipalign verification and an explicit API-29 smoke-test recording gate.
- Failed native verification clears all previous native-ready markers; CMake module-linker flags explicitly request 16 KB pages and the build fails if usable zlib is absent (required for PK3 support).

## 0.5.3 baseline — GZDoom prebuilt import and reproducible native verification

This release adds the first concrete engine adapter and an isolated Android runtime module for the UZDoom/GZDoom Android port. It implements the adapter-to-SDL launch contract, engine resource installation, IWAD/mod command-line planning, native-library/package validation and reproducible upstream import/build scripts.

**Important release boundary:** the upstream GZDoom Android C/C++ source tree and compiled `.so` libraries are not contained in this source archive. The execution environment used to prepare this release could not resolve GitHub/Gradle downloads. Therefore the adapter is implemented, but the native engine itself is not yet present in the ZIP and OAgin must not report GZDoom as playable until the upstream import, NDK build, Gradle build and device checks have passed.


### 0.5.3 changes

- The upstream SDL Java glue uses resources from the `com.msa.freedoom` Android namespace. The importer adds an explicit generated-`R` import in glue files such as `SDLOpenTouch.java`, preventing an `org.libsdl.app.R` package-resolution compile failure.
- The importer requires the upstream `NativeConsoleBox` reflection/JNI callback class before it copies the port.
- Preserved the reference port's Internet, Wi-Fi-state and vibration permissions plus its `largeHeap` application setting.
- Both Kotlin-containing Android library modules target JVM 17 explicitly, matching their Java compilation target.
- The application Gradle configuration filters packaged native libraries to `arm64-v8a`, matching the runtime verifier and adapter support.
- The runtime manifest declares the actual GLES 3.0 minimum used by the UZDoom mobile renderer, and the runtime gate blocks devices that do not report GLES 3.0 support.
- Updated the runtime review and release gates for API 36 and 16 KB ELF + APK ZIP alignment.
- Imported engine support resources are now recorded with SHA-256 digests; installation streams and verifies each resource before replacing the profile copy.
- Engine resources use a `.part` file and atomic replacement. A checksum mismatch leaves the previous file untouched and blocks launch; an existing resource is reused only after its full SHA-256 is revalidated, avoiding large repeated copies.
- Re-importing the upstream port removes stale Java glue, resources and previous ABI libraries before copying the new commit.
- The NDK r27 16 KB page-size patch is idempotent, preserves upstream `Application.mk` content and records the patch in the provenance manifest.
- Native verification now fails closed for unaligned ELF `PT_LOAD` segments and unsafe `GNU_RELRO` boundaries, and verifies the complete `DT_NEEDED` dependency closure.
- Added `scripts/verify_apk_16k.sh` to assert the APK contains every recorded native `.so` (including transitive dependencies), the full runtime payload and passes `zipalign -c -P 16 4`.
- A failed native verification or rebuild clears the prior native-ready markers; the runtime cannot retain a stale successful state after a partial update.
- Runtime readiness requires the 16 KB ELF alignment result for all devices because OAgin targets API 36; the final APK ZIP alignment remains a separate release-time check.
- The upstream importer now also detects and imports prebuilt `arm64-v8a` `.so` files from `doom/src/main/libs/arm64-v8a` when the reference checkout provides them.
- Prebuilt libraries are not trusted by presence alone: the importer immediately runs the same ELF64/AArch64, complete `DT_NEEDED`, `PT_LOAD` and `GNU_RELRO` verifier used for the NDK route.
- The NDK build removes stale upstream and OAgin native outputs before compiling, then records `oagin-ndk-r27` provenance. A failed re-import or rebuild invalidates prior readiness markers.
- The APK verifier now requires the verified `arm64-v8a` ABI and a recognized native import/build method in addition to a complete recorded library set.
- The GZDoom runtime adapter remains blocked until native package validation and device compatibility gates pass.


### App and platform

- Native Android Java application with an OASYS-inspired dark interface and orange accent.
- Android 10 / API 29 minimum in the OAgin app and runtime library Gradle configuration; Android 16 / API 36 compile and target configuration.
- SAF-only storage access. OAgin does not request `MANAGE_EXTERNAL_STORAGE` or broad legacy storage permissions.
- Android 10 window-inset compatibility fix: API 30-only `setDecorFitsSystemWindows()` is guarded.
- Background folder scanning and mod header inspection.

### Game catalog

- Doom family: DOOM, DOOM II, Freedoom, Final Doom (TNT and Plutonia), Heretic, Hexen, Strife, Chex Quest and Hacx. Chocolate Doom is registered as a source-only alternative for the titles it documents; its Android runtime is not integrated.
- Quake family: Quake, Scourge of Armagon (Hipnotic), Dissolution of Eternity (Rogue), Hexen II, Quake II, The Reckoning (Xatrix), Ground Zero (Rogue), Quake III Arena, Team Arena and OpenArena. uHexen2 is registered as a source-only Hexen II alternative.
- DOOM 3 and Quake 4.
- Jedi Knight II: Jedi Outcast and Jedi Academy.
- GoldSrc: Half-Life, Opposing Force and Blue Shift (Xash3D source/adapter preparation; runtime launch remains blocked).
- Serious Sam Classic: The Second Encounter (data signature only; ARM64 runtime port pending).
- Multiple engine options per supported game where appropriate: GZDoom/Zandronum/Chocolate Doom source candidate, FTEQW/QuakeSpasm/DarkPlaces, FTEQW/uHexen2 source candidate, Yamagi/FTEQW and ioquake3/FTEQW.

Detection is a **preliminary filename-signature check**, not proof that a game installation is complete, authentic or playable.

### Mod manager

- Per-game profiles, multiple profiles per game, enable/disable and load-order management.
- Portable profile export/import (`.oagin-profile.json`) using a versioned manifest. Backups preserve engine selection and mod order/state, but intentionally omit Android document URIs and game/mod assets.
- Imported profiles require per-mod source relinking. The selected file is re-inspected before relinking.
- Profile manifests validate game/engine mappings, strict JSON types, filenames, engine-supported extensions, load-order indices and recorded sizes.
- Bounded file-header checks for WAD, Quake PAK, ZIP/PK3/PK4/PKZ, 7-Zip/PK7, BUILD GRP and Quake-family BSP variants.
- Header inspection is not a malware scan and does not fully validate archives or mod compatibility.

### GZDoom Android adapter

The new `GzdoomRuntimeAdapter` targets the Android SDL activity contract used by the community UZDoom mobile port:

- `com.msa.freedoom.Game` as a separate-process landscape SDL Activity.
- Exact upstream library load order: `hidapi`, `saffal`, `openal`, `zmusic_uz`, `touchcontrols`, `SDL2`, `uzdoom`.
- Intent contract: `args`, `game_path`, and `res_div`. The upstream `SDLOpenTouch` ignores the legacy `game` extra and initializes its fixed Doom-family touch-control mode; IWAD selection is driven by `-iwad`.
- GZDoom IWAD selection via `-iwad`; mod profile order is preserved using `-file`; DeHackEd/BEX patches use `-deh`.
- Command paths are restricted to OAgin-private, whitespace-free staging paths because the upstream mobile argument parser splits on spaces instead of parsing shell quoting.
- The primary data file must pass an `IWAD` magic-header check. Add-ons must be inside the staged private directory, non-empty, unique and of a supported extension.
- Engine-only support archives are copied from APK assets to the runtime `res/` directory. Commercial IWADs and user mods are never included in the app bundle.
- Each game/profile has a persistent private runtime directory. GZDoom's `user_files/` save/config directory survives relaunches; the `game/` and `mods/` staging subdirectories are refreshed independently.
- Runtime readiness checks actual ARM64 ELF headers, engine assets, provenance manifest (including all six engine-resource SHA-256 entries), SDL Game Activity, native build marker, Android API 29 smoke-test flag and 16 KB ELF alignment.
- Engine support resources are copied to `res/` through `.part` files, SHA-256 validated against the imported manifest and atomically replaced. A bad/tampered resource is rejected before starting the SDL activity.
- Android 10/API 29 remains launch-blocked until a real API-29 device/emulator smoke test is recorded. The API 36 release target requires all native libraries to pass 16 KB ELF alignment on every device; the APK must separately pass `verify_apk_16k.sh`.

### GZDoom upstream import/build

The first candidate is [`manuelsiuro/GZDoom-Android-2026`](https://github.com/manuelsiuro/GZDoom-Android-2026), a UZDoom/GZDoom-derived SDL Android port. Import and native compilation are intentionally explicit; the upstream launcher is not copied as a second UI.

```bash
# Clone/import upstream Java glue, JNI sources, touch controls,
# engine-only resources and license notices.
./scripts/import_gzdoom_runtime.sh

# Optional: pin an exact 40-character upstream Git commit for reproducible import.
OAGIN_GZDOOM_COMMIT=<full-commit-sha> ./scripts/import_gzdoom_runtime.sh

# The importer automatically copies and verifies upstream prebuilt ARM64 libraries when present.
# If that checkout does not ship them, build from source with Android NDK r27:
./scripts/build_gzdoom_native.sh

# Build and test OAgin after Android SDK/Gradle are installed.
./gradlew testDebugUnitTest
./gradlew assembleDebug
```

The importer records the exact Git commit in `oagin-gzdoom-runtime.json` and calculates SHA-256 digests for each engine support asset. Re-importing a different upstream commit first invalidates old readiness markers and removes stale Java/resource/native output. It copies only named engine support assets and root-level PNG controls; IWADs, user mods and unrelated game content are deliberately excluded. If the upstream checkout contains prebuilt libraries in `doom/src/main/libs/arm64-v8a`, the importer copies them and immediately verifies them. Otherwise the optional NDK r27 path compiles them from source. Both paths require the seven Android library-load dependencies, check every `.so` as ELF64/AArch64, validate the full `DT_NEEDED` dependency closure and record the complete packaged library list (including transitive libraries such as `libc++_shared.so` when present). The runtime status and APK verifier then require every recorded library, not just the seven explicit SDL load calls. It fails rather than marking the runtime complete if any `PT_LOAD` segment is not 16 KB aligned.

After building the APK, run the package-level alignment check as well:

```bash
ANDROID_SDK_ROOT=/path/to/Android/Sdk ./scripts/verify_apk_16k.sh app/build/outputs/apk/debug/app-debug.apk
```

This invokes Build Tools `zipalign -c -P 16` and confirms that the APK contains the complete GZDoom ARM64 library set and engine resource manifest. ELF segment alignment and APK ZIP alignment are separate checks; both are required. Android's official 16 KB guidance explicitly calls for checking both. <https://developer.android.com/guide/practices/page-sizes>

The upstream repository's README and current Android Gradle app configuration have reported different minimum SDK values (README: 23; app module Gradle: 33). OAgin sets its own runtime module floor to API 29 as required, but this is **not proof** that every upstream Java/native call is safe on Android 10. The runtime status stays blocked on API 29 until that exact OS version is tested and recorded.

After successfully completing the Android 10 test matrix, a maintainer may record that result with:

```bash
./scripts/record_android10_smoke_test.sh --confirm-after-successful-api29-device-test
```

That script only updates the provenance flag; it does not perform or simulate testing. Follow its displayed checklist first.

### FTEQW Android adapter

The FTEQW path uses the FTEDroid Activity from the supplied upstream source archive (`third_party/sources/fteqw-master.zip`) and the native `libftedroid.so` CMake target. OAgin does not bundle commercial PAK/PK3 files.

Supported OAgin game IDs are `quake1`, `quake1-hipnotic`, `quake1-rogue`, `quake2`, `quake2-xatrix`, `quake2-rogue`, `quake3` and `hexen2`. Mission-pack profiles require the corresponding original base-game package. Active FTEQW mods are limited to validated `.pak` and `.pk3` archives. Quake III Team Arena and OpenArena are not mapped to this FTEQW profile yet.

The importer retains the FTEDroid Activity and its engine support resources. OAgin's integration patch only passes its private runtime data directory through an Intent extra and makes launch-intent handling null-safe; it is local to this project and is not represented as an upstream contribution. See [`docs/FTEQW_ANDROID_INTEGRATION.md`](docs/FTEQW_ANDROID_INTEGRATION.md).

```bash
# Extract/import Java glue and whitelisted support resources from the retained source archive.
./scripts/import_fteqw_runtime.sh

# Build the Android FTEDroid native module (NDK r27+, ARM64, API 29, 16 KB pages).
ANDROID_NDK_HOME=/path/to/android-ndk-r27 ./scripts/build_fteqw_native.sh

# Run the OAgin Java tests and assemble the app after SDK/Gradle are installed.
./gradlew :app:testDebugUnitTest
./gradlew assembleDebug

# Verify APK inventory, source/asset checksums and 16 KB ZIP alignment.
ANDROID_SDK_ROOT=/path/to/Android/Sdk ./scripts/verify_fteqw_apk.sh app/build/outputs/apk/debug/app-debug.apk
```

After a successful Android 10 / API 29 device test, and only then, record the result:

```bash
./scripts/record_fteqw_android10_smoke_test.sh --confirm-after-successful-api29-device-test
```

The recording script does not run or simulate a device test. `FteqwRuntimeAdapter` remains blocked until the verified native library, imported asset manifest, APK and API-29 gate all agree.

### Native runtime and runtime status

- `:gzdoom-runtime` is the Android library module for SDL/JNI/engine data and native libraries.
- `:gzdoom-touchcontrols` holds the upstream mobile touch-controls library.
- `GzdoomRuntimeAdapter` remains unavailable until the native library set, engine assets, Game Activity and build/provenance flags are present and validated.
- FTEQW now has a concrete Android adapter, but remains launch-blocked until the native build, APK and API-29 gates pass. Zandronum, QuakeSpasm, DarkPlaces, Yamagi, ioquake3, dhewm3, id Tech 4/openQ4 and OpenJK now has a fail-closed adapter and Jedi launch contract, but its Android native port remains pending.
- A passing package check does not establish stable gameplay. A real Gradle build, launch, renderer, sound, touch/gamepad, lifecycle, save/load and mod compatibility tests are still necessary.

## Build and test

Requirements:

- JDK 17 or newer.
- Android SDK Platform 36 and Build Tools 36.0.0.
- Android Gradle Plugin 9.4.0 with built-in Kotlin support, Gradle 9.6.0 and JDK 17. AGP 9 already provides Kotlin compilation; the external `org.jetbrains.kotlin.android` plugin is intentionally not applied.
- For GZDoom and FTEQW native builds: Android NDK r27 or newer and enough free disk space for the source/build trees and generated libraries.

```bash
./gradlew testDebugUnitTest
./gradlew assembleDebug
```

Windows:

```bat
gradlew.bat testDebugUnitTest
gradlew.bat assembleDebug
```

The debug APK is generated at `app/build/outputs/apk/debug/app-debug.apk`.

**Verification status for this source package:** pure-Java launch-planner and ELF-header checks were compiled and executed locally. Bash syntax checks passed. The upstream import script, NDK build, Android Gradle build, JUnit execution on Gradle, APK install and physical-device gameplay tests could not be performed here because the environment has no Android SDK/NDK and cannot resolve external network downloads. Do not treat this package as a playable APK.

## Importing game data

For best results, choose a parent directory with original game folders and keep engine-required relative paths intact:

```text
Games/
  DOOM/doom.wad
  DOOM2/doom2.wad
  Freedoom/freedoom2.wad
  Heretic/heretic.wad
  Hexen/hexen.wad
  Quake/id1/pak0.pak
  Quake2/baseq2/pak0.pak
  Quake3/baseq3/pak0.pk3
  DOOM3/base/pak000.pk4
  Quake4/q4base/pak001.pk4
  JediAcademy/base/assets0.pk3
```

## Licensing and game data

- OAgin application code is MIT-licensed.
- GZDoom/UZDoom engine sources, Android SDL glue, audio libraries, touch controls and mods carry separate licenses/notices. The import script preserves upstream notice files where available; a complete component-by-component license review is required before redistribution.
- The GZDoom engine source uses GPL licensing. Shipping a binary requires corresponding source and build/modification notices under the applicable licenses.
- OAgin does not bundle commercial game data. Users import only game data they are legally entitled to use.

## Project layout

```text
app/src/main/java/com/oagin/app/
  MainActivity.java
  catalog/       games, engine families and detection results
  engine/        adapter contract, launch request and registry
  engine/gzdoom/ runtime contract, ELF validation, IWAD/mod launch planner
  engine/dhewm3/ DOOM 3/RoE launch contract, PK4 validator and native gate
  engine/xash3d/ fail-closed GoldSrc runtime gate and PAK launch planner
  mods/          profiles, archive inspector and pre-launch analyser
  storage/       SAF repository and private staging

gzdoom-runtime/          Android SDL/JNI and engine-data library module
  src/main/assets/       engine support archives + runtime provenance (after import)
  src/main/jniLibs/      generated ARM64 native libraries (after NDK build)
gzdoom-touchcontrols/    upstream mobile touch-control library module
xash3d-runtime/          isolated Xash3D runtime contract/module (upstream Activity and SO files pending)
dhewm3-runtime/          isolated SDL/GL4ES/OpenAL DOOM 3 runtime module and ARM64 build configuration
scripts/                 upstream importer, native build and verification
third_party/             upstream source checkout and license notices (not shipped)
```

## Android ARM64 builder (Linux)

The 0.5.24 source package includes an automated SDK/NDK bootstrap and strict environment verifier. Start with [`docs/ANDROID_BUILDER_LINUX.md`](docs/ANDROID_BUILDER_LINUX.md), then run `scripts/bootstrap_android_builder_linux.sh` and `scripts/verify_android_builder_env.sh`. The complete native build plus APK packaging entry point is `scripts/build_oagin_all_arm64.sh`; it deliberately refuses to package an APK until all eleven ARM64 runtimes pass their native verification gates.
