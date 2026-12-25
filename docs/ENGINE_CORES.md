# OAgin Engine Cores — modular runtime distribution

## Goal

Move native engine binaries out of the base OAgin APK and distribute them as independent, versioned ARM64 Engine Cores, following the general model used by RetroArch cores:

- The base application owns the library, profiles, storage, touch/UI, Core Store and stable Android host contract.
- Each engine has a separate GitHub Release and a separate versioned Core archive.
- A user can download or update one engine without rebuilding the application or the other engines.
- A failed Core update must leave the previous installed Core intact.
- Repeated game-data staging is shared across engines and reused per game/profile when its source fingerprint and staged files remain valid.
- A new engine can be added without an APK update once it implements the published OAgin Core Host API and the app already supports that API version.

## Stable Core Host API v1 — new engines do not require a new APK

OAgin implements the generic APK-owned Android/native connection layer in `main` as of v0.5.71; package verification and physical-device validation are tracked separately below.

- SDK header: `core-host-sdk/include/oagin/core_plugin_api_v1.h`.
- ABI symbol: `oagin_core_query_v1(uint32_t requested_abi)`.
- Native APK host: `liboagin_core_host.so`, which loads a verified Core entrypoint using `dlopen` and resolves the versioned C function table.
- Android host Activity: `CorePluginActivity`, which forwards Surface, lifecycle, touch, key and controller motion events.
- Runtime descriptor: the `oaginCorePlugin` object inside the Core's existing `oagin-*-runtime.json` manifest.
- Dynamic launch registration: installed ABI v1 plugin Cores populate `EngineRegistry` and `GameCatalog` without hard-coded Java engine adapters.
- Catalogue-only compatibility: installed Cores can contribute a game-library entry through `oaginCatalog`; older manifests receive a safe fallback title, game-data folder and available data-file signature. This metadata does not make a legacy native Core launchable.
- Legacy folder compatibility: when an older Core has no explicit game-folder declaration, the catalogue fallback reuses the established folder layout for that engine (including all OpenJK game folders). An explicit `gameDataDirectories` or `catalogLibraryDirectory` remains authoritative; unknown engines receive a readable default folder.
- Data staging: ABI v1 manifests list required game files, allowed directories/files and accepted mod extensions. OAgin creates the declared public game-data folders and copies only approved launch files to private app storage before passing paths to the plugin.

A new ABI v1 engine is therefore built and released independently. Its Core archive must include the engine libraries, the `lib<engine-id>_oagin_plugin.so` entrypoint and the `oaginCorePlugin` manifest descriptor. The entrypoint is included in the exact expected/packaged native-library inventory and SHA-256 manifest. The installer validates the descriptor and entrypoint before activating the Core. On the next Core Store refresh/install, the engine and its declared game modes register automatically in the already-installed OAgin APK.

The manifest schema, callbacks, launch request, build example and security requirements are specified in [CORE_HOST_API_V1.md](CORE_HOST_API_V1.md). A minimal implementation is provided in [core-host-sdk](../core-host-sdk/README.md).

**Compatibility boundary:** a legacy Core without an ABI v1 plugin is still exposed as a catalogue entry from its verified runtime metadata (or a readable engine-name fallback), and its declared game-data directory is provisioned. It remains catalogue-only unless the installed APK already has a compatible adapter. Porting a legacy Activity/JNI engine to the common host is a one-time migration; after that migration, later engine changes are Core-only. ABI v1 plugins contain native code only; OAgin never downloads or executes DEX/JAR/Activity classes from a Core.

The generic host is a stable base, not proof that arbitrary engine code will start correctly. A plugin still has to implement its renderer, audio, game-data validation and input mapping, and pass physical-device tests. The APK host forwards touch and controller input; game-specific virtual button layout remains part of the engine plugin's implementation.

## Implementation state — first Core Store phase

This branch adds the Core Store and native package lifecycle foundation:

- GitHub Release discovery for tags of the form oagin-engine-<engine-id>-<build-number>.
- Exact archive names: OAgin-ARM64-<engine-id>-<build-number>.tar.gz and matching .sha256 sidecar.
- Public GitHub Release discovery and asset download from `Lacee5210/OAgin`, with no account, personal access token or API key required. The Android client never sends an Authorization header.
- A Core Store tab for repository configuration, checking available releases and downloading/updating a Core.
- A transactional app-private installer under files/oagin/engine-cores/<engine-id>/<build-number>/.
- SHA-256 validation, a strict TAR extractor, AArch64 ELF checks, 16 KB PT_LOAD alignment checks, manifest checks and native dependency ordering.
- An atomic active-version pointer and retention of a previous version for rollback.
- A process loader that re-hashes native libraries before loading them and refuses an in-process replacement of a loaded version.

**Current boundary:** the generic Core Store installs and verifies native packages. The GZDoom Activity host bridge selects an installed GZDoom Core inside the dedicated `:GzdoomGame` process and verifies its provenance, native-library hashes, ELF64/AArch64 identity and 16 KB PT_LOAD alignment before loading; its APK-bundled fallback remains available when no Core is installed. The Quake 4 host requires an installed Quake 4 Core for its redistributable `baseoq4` overlay; those support assets are read directly from the Core payload and excluded from the base APK. Quake 4's seven native libraries and SDL3 Java host remain in the APK because its renderer/SP/MP modules still resolve from Android `nativeLibraryDir`. **DOOM 3 BFG is migrated to a Core-only native payload:** its Java Activity/JNI host, touch controls and launch adapter remain in the APK, but `libRBDoom3BFG.so` and `libq3eloader.so` plus the BFG provenance manifest are excluded from the APK and installed as a separately versioned DOOM 3 BFG Core. The isolated `:doom3bfg` process validates and loads that Core from app-private storage before initializing Q3E JNI. GZDoom native libraries/support assets and Quake 4 native libraries still remain in the APK; other engine adapters have not yet been migrated. The BFG code path is source- and package-verifiable, but device-confirmed launch/gameplay still requires physical-device smoke tests.

**Yamagi Quake II is now migrated to a Core-only native payload.** Its four ARM64 libraries (`libYQ2S.so`, `libyquake2.so`, `libref_gles3.so`, `libgame.so`) are excluded from the base APK. The non-exported SDL Activity and launch adapter remain in the APK; the isolated `:yamagi` process loads the libraries by absolute path from `files/oagin/engine-cores/yamagi/<build>/payload/`. The Core loader independently validates the active pointer, pinned Yamagi 8.70 / SDL 2.32.10 source hashes, NDK r28c provenance, exact SONAME inventory, ELF64/AArch64 identity, 16 KB PT_LOAD alignment and SHA-256 values before mapping the libraries. The dedicated workflow packages the previously successful native artifact from run `48358104203`; it intentionally does not rebuild Yamagi or any other engine. The standalone prerelease Core has been published at [oagin-engine-yamagi-48358104203](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-yamagi-48358104203). Quake II commercial data remains user-provided. A 2026-12-18 device log exposed that the first Core archive used PAX extended headers (including `././@PaxHeader`), which the strict Android TAR extractor correctly rejects. The packager now emits and verifies plain USTAR records only. The publisher restores from the original successful `OAgin-ARM64-yamagi` Actions artifact in run `48358104203`, never from the defective Release it replaces, and re-verifies all four native libraries plus the provenance manifest. Publisher run [#50321443296](https://github.com/Lacee5210/OAgin/actions/runs/50321443296) replaced the archive and checksum without recompiling. The current archive is 4,255,228 bytes with SHA-256 `0e2acabd7cef3709cd99c3076d26dcce9da0c55664fe535d8844fe516c0b4406`; the target-device installer log confirms the same digest.

The general Release-artifact restore helper accepts only the native library inventory and provenance manifest for most engines. Since a Yamagi Release also carries two required license notices, the helper now skips only these exact, traversal-validated entries during native restoration: `yamagi-runtime/src/main/assets/yamagi/licenses/YAMAGI-LICENSE` and `yamagi-runtime/src/main/assets/yamagi/licenses/SDL2-LICENSE.txt`. Other unexpected files, path traversal and unsupported TAR members remain rejected. Regression tests cover both the two permitted notices and rejection of an unknown extra license file.

The 0.5.75-debug device log shows the replacement Core installed successfully but does not show the subsequent Yamagi preflight, PAK staging or Activity handoff. The current app source therefore adds structured launch diagnostics from preflight through the isolated SDL process; the diagnostic APK build and on-device launch test are still pending. No native engine was rebuilt by the republish or these launch-diagnostic changes.

## Release contract

Every distributable Core Release uses:

- Tag: oagin-engine-<engine-id>-<numeric-build>
- Archive: OAgin-ARM64-<engine-id>-<numeric-build>.tar.gz
- Checksum: the archive filename with .sha256 appended.
- A single oagin-*-runtime.json provenance manifest in the archive.
- The exact native library inventory and SHA-256 values recorded in that manifest.
- nativeBuildCompleted=true, nativeBuildAbi=arm64-v8a (or the current legacy nativeAbi field), native16kAligned=true, and the explicit commercialGameDataBundled=false flag.

The GitHub Release API asset URLs must belong to the configured owner/repository; only HTTPS api.github.com/repos/<owner>/<repo>/releases/assets/<id> URLs are accepted. Redirects to GitHub's HTTPS object storage are followed without forwarding the private token.

## Installation layout

    files/
    └── oagin/
        └── engine-cores/
            ├── gzdoom/
            │   ├── active-core.json
            │   ├── 49753493713/
            │   │   ├── installed-core.json
            │   │   └── payload/
            │   └── <new-build>/
            ├── doom3bfg/
            └── quake4/

The installer stages an archive in a hidden .installing-<build> directory, checks its sidecar SHA-256, rejects archive traversal and link/device entries, extracts into a private payload, validates the manifest and every declared native library, then renames the complete version directory into place. Only after that succeeds does it atomically update active-core.json. A failed download, checksum, extraction or ELF check leaves the previous active pointer unchanged.

**Archive format requirement:** Core assets must use the POSIX USTAR subset accepted by `EngineCoreInstaller.TarGzExtractor`: regular-file and directory records only. PAX/GNU extension records, links and device records are rejected. In particular, Python `tarfile.PAX_FORMAT` can emit a `././@PaxHeader` record for filesystem timestamp metadata; the safe path validator correctly rejects its `.` component. Build Core archives with `tarfile.USTAR_FORMAT`, clear filesystem PAX metadata and validate the final archive member list before publishing.

A Core update does not unload or replace libraries already mapped into the running Android process. If the current process has loaded an older version or a shared SONAME with a different hash, the loader refuses to switch it. The user must restart OAgin to activate the updated Core.

## Runtime readiness refresh after Core activation — 2026-12-17

A runtime-status cache is only an in-memory UI snapshot; it is not the authoritative record of installed Core versions. After a Core installer confirms a successful transactional activation and returns the verified `InstalledCore`, MainActivity must clear the readiness snapshot and schedule a new background inspection.

The inspection carries the runtime-status generation captured when the scan begins. Core installation increments the generation. A scan that completes with an older generation is discarded and a fresh scan is scheduled, preventing a pre-install “not installed” result from overwriting the state after the Core has become active. The app logs installation success/failure, cache invalidation, superseded scans and the generation of the new cache. Until the refresh completes, launch remains fail-closed.

## Public Core Releases from the original OAgin repository — 2026-12-17

The selected distribution model is to make the original `Lacee5210/OAgin` repository public and serve Core Releases directly from it. The Core Store default is therefore `Lacee5210/OAgin`. No copy of existing Core archives into the separate `OAgin-Core-Store` repository is required; the original repository already contains versioned Core Releases and their matching SHA-256 sidecars.

The currently verified latest completed Core builds are:

- GZDoom — `49753493713`
- Quake 4 — `51810279726`
- DOOM 3 BFG — `49367346653`
- OpenJK — `49140667702`
- FTEQW — `49090407738`

The Core Store reads the public GitHub Releases API without a user-supplied token. It selects the highest numeric build for each engine and ignores drafts. Downloads remain fail-closed: archive checksum, runtime provenance, native-library inventory, AArch64 ELF identity and 16 KB alignment are validated before activation.

Changing repository visibility does not change any engine build or release asset. Existing release tags, archives and checksums remain at their original URLs. The new `OAgin-Core-Store` repository is not used by the app in this model and may remain empty.

**Visibility change is an owner-side GitHub Settings action.** Before making the repository public, review the complete Git history and current files for committed secrets, private data, proprietary source and non-redistributable game content. GitHub states that private-to-public exposes the code and Actions history/logs to everyone, and anyone can fork the repository. See the [GitHub visibility documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility).

## Public Core download access

The application is configured to use the public `Lacee5210/OAgin` repository as its only Core source. Release discovery uses the public GitHub Releases API; archive and checksum assets are downloaded over HTTPS through GitHub's public asset endpoint. No GitHub login, personal access token, API key, credential field or secret configuration is required on the device.

The Android HTTP client does not send an `Authorization` header. GitHub's temporary asset redirect is followed over HTTPS without forwarding credentials. The app still validates repository-bound asset URLs, SHA-256 sidecars, runtime provenance, native-library hashes, AArch64 ELF identity and 16 KB alignment before activating the Core. Public access removes the credential requirement; it does not weaken package verification.

## Launch/runtime migration plan

A native .so download alone is not a complete engine plugin. Existing OAgin engines have distinct Java Activities, SDL/JNI namespaces, launch argument contracts, resources, touch controls and process/lifecycle behavior. Those host pieces must be migrated deliberately.

The migration is per-engine:

1. Keep the existing engine module and APK-bundled libraries working.
2. Ensure the Core Release contains the exact native inventory and provenance manifest.
3. Add a Core-aware status gate and load the Core from app-private storage in that engine's adapter.
4. Verify its custom Activity/JNI host and support assets still resolve when native libraries are external to the APK.
5. Test launch, pause/resume, touch/gamepad, audio, save/load, repeated launch and update/rollback on the target device.
6. Only then remove that engine's native .so files from the base APK dependency path and record the per-engine migration as complete.

The first candidate should be an engine with a known-good device baseline, with GZDoom a practical initial migration target. DOOM 3 BFG and Quake 4 must be migrated independently; they must not be coupled to a GZDoom Core update.

## DOOM 3 BFG Core-only migration — 2026-12-17

DOOM 3 BFG now uses the existing Core Store for its native runtime. The base APK retains only the Android host needed to launch the game: the OAgin-owned Activity, Q3E JNI declarations/callbacks, SDL Java support, touch-control integration, profile launcher and game-data staging. The BFG Gradle module explicitly has empty `assets` and `jniLibs` source sets, so neither the BFG provenance JSON nor its native libraries are packaged into the launcher.

The independently released `doom3bfg` Core contains the three verified ARM64 libraries (`libc++_shared.so`, `libq3eloader.so`, `libRBDoom3BFG.so`) and its native provenance manifest. Core Store installation checks the archive SHA-256, runtime manifest, ELF64/AArch64 identity, 16 KB PT_LOAD alignment, library hashes and dependency order before atomically activating a version under `files/oagin/engine-cores/doom3bfg/<build>/`. The app's BFG readiness gate reads the manifest and native files from this installed Core, not from APK assets or `nativeLibraryDir`.

The `:doom3bfg` Activity loads the active Core inside its own Android process. It verifies the active pointer, installed metadata, exact native library inventory and SHA-256 values, then calls `System.load()` for the libraries in the installer-generated dependency order. Only after that succeeds does it invoke the Q3E JNI methods. The Q3E JNI class no longer calls `System.loadLibrary()`, because the engine is not an APK dependency. Missing, damaged or incompatible Cores fail closed and direct the user to the CORES tab.

The packaging verifier has the opposite requirement from the earlier BFG package preview: it verifies the restored Core artifact and the Java/JNI host, and fails if `libRBDoom3BFG.so`, `libq3eloader.so` or BFG provenance assets appear in the APK. The generic Core Store release discovery and installer are reused; GZDoom and Quake 4 builds are not rebuilt or modified by this migration.

The Java host still requires an OAgin APK update when its Activity/JNI implementation changes. This migration removes the BFG engine binary payload from the APK; it does not yet implement a universal ABI that can introduce arbitrary new Activities without an APK update. Source/package CI and physical-device smoke testing are separate gates, and no device gameplay validation is claimed until the target-device test passes.

**Device status update (2026-12-20):** the user has confirmed that DOOM 3 BFG Edition launches and works with the published Core [#50660928840](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50660928840). This is user-reported physical-device confirmation, not a CI claim. The report confirms overall operation; individual audio/input/lifecycle/save-load coverage is not itemized. The Core is independently distributed, so this confirmation does not imply that another engine or the base APK was rebuilt. See [the BFG validation record](VALIDATION_DOOM3_BFG.md) for the failure history, correction and exact build provenance.

## Stable host API v1 — implementation and validation boundary

The APK-owned Core Host ABI v1 is implemented in `main` as of v0.5.71:

- `liboagin_core_host.so` exposes a JNI bridge that loads only the installed, hash-verified plugin entrypoint with `dlopen` and resolves `oagin_core_query_v1`.
- `CorePluginActivity` provides the shared Surface, Android lifecycle, touch, key and controller event bridge in the isolated `:oaginCoreHost` process.
- `CorePluginDescriptor` validates the archive-covered runtime descriptor, ABI range, engine-specific entrypoint, unique game IDs and app-private staging allow-list before Core activation.
- `CorePluginRegistry` discovers installed plugin-capable Cores and merges their engine/game declarations into `EngineRegistry` and `GameCatalog`; invalid plugins are skipped and logged. Built-in runtime adapters cannot be shadowed.
- The generic launch adapter stages only manifest-approved game files and explicitly allowed mod extensions; SAF URIs and external-storage paths do not cross the native ABI.
- The SDK includes a minimal native example, manifest example, Android NDK CMake target, descriptor unit tests and an ELF verifier for the exported entrypoint and 16 KB load-segment alignment.

A future engine that implements ABI v1 can therefore be built and published as its own Core; the already-installed compatible OAgin APK discovers and launches it without a new Java adapter, Activity, Gradle module, registry edit or APK build. This applies only to engines that genuinely implement the documented ABI and data contract.

**Remaining release gates:** the full Python/Gradle/CMake package workflow must pass, the SDK example must compile as Android `arm64-v8a`, and at least one real ABI v1 engine Core must pass on-device startup, rendering, audio, input, pause/resume, repeated launch and update/rollback checks. CI success alone does not prove gameplay.

**Legacy migration:** current engines that require their own Activity/JNI stack keep using their existing APK adapters until migrated individually. Their native-only Core archives are not automatically converted to ABI v1 plugins. Each legacy engine needs a one-time native wrapper/adapter migration; subsequent compatible engine updates can then remain Core-only. No existing engine build is coupled to this host-only package work.


## Quake 4 Core asset relocation — 2026-12-17

The Quake 4 ARM64 Core archive already contains the redistributable openQ4 `baseoq4` overlay and its signed-off package manifest. The app now uses that installed Core payload as the source of `OPENQ4_CONTENT_ROOT`; it no longer copies the overlay from Android APK assets into a second private directory. The Quake 4 Gradle module excludes its asset source set from the base APK, while keeping the SDL3 Java host and seven native libraries in the APK.

The Core-host activity verifies the active Core pointer, runtime provenance path, package-manifest revision and every `baseoq4` file's declared size and SHA-256 before passing the Core asset directory to openQ4. The app's runtime status requires the Quake 4 Core to be installed and reads the native/asset inventory from that Core's provenance manifest. APK verification still checks all Quake 4 source assets and their hashes in the restored Core workspace, and additionally fails if the overlay or its package manifests appear in the APK.

This is a package-only migration of redistributable Quake 4 content. It reuses the already published Quake 4 native bundle; it does not rebuild Quake 4 or any other engine. Quake 4 native libraries remain in the APK in this phase because openQ4 dynamically loads its renderer and SP/MP game modules from `nativeLibraryDir`. The new Core asset-loading path must pass the package workflow and target-device launch test before the migration is considered complete.


## OAgin 0.5.69 public Core access and package-only release

The 0.5.69 launcher uses the original public `Lacee5210/OAgin` repository as the fixed Core Store source. Core discovery and download are unauthenticated: the UI no longer shows a token input or repository override, and the HTTP client never emits an Authorization header. The installer continues to validate the SHA-256 sidecar, manifest, native inventory, ARM64 ELF headers and 16 KB alignment.

The 0.5.69 release workflow is a package-only handoff. The build marker selects `engine=package`, which bypasses all isolated native engine compilation and assembles the APK from the last successful per-engine Release assets. A failed package verification therefore does not require successful engine builds to be repeated. The package workflow publishes the stable `v0.5.69` release only after APK and native inventory verification succeed.

## Automatic game-data folders after Core download — 2026-12-18

After a Core archive has passed the existing SHA-256, runtime-manifest, AArch64 ELF and dependency checks and its active-version pointer has been committed, OAgin creates the corresponding user-facing game-data folders. This is an application/storage operation; it does not compile, download or modify any engine binaries.

- ABI v1 Cores may set `libraryDirectory` on each game descriptor. OAgin creates `OAgin/Games/<libraryDirectory>/`, then the declared `stageDirectories` and parent directories required by `stageFiles` and `requiredFiles`.
- Legacy Cores may declare a top-level `gameDataDirectories` string array in their runtime manifest. The paths are relative to `OAgin/Games` and are validated before use.
- Existing legacy packages without either declaration use OAgin's engine-ID layout map (including `Outlast`, `DOOM 3 BFG Edition/base` and `Quake 4/q4base`); unknown IDs receive a readable engine-name folder.
- Creation is idempotent. Existing game files are never replaced or removed. Absolute paths, traversal, symbolic links, non-directory collisions and paths escaping the selected root are rejected.
- Android 11+ uses the existing user-granted all-files access for `/storage/emulated/0/OAgin/Games`. If that permission is unavailable, OAgin uses a previously selected writable SAF tree. If neither is available, Core activation still succeeds, the Core tab reports that folder setup is pending, and OAgin retries after storage access is granted or the app resumes.
- The app provisions already-installed Cores on startup as well as newly downloaded/updated packages. This makes the folder addition effective for existing installations after installing the updated APK.

The provisioner is `app/src/main/java/com/oagin/app/cores/CoreGameDirectoryProvisioner.java`. Its JVM tests cover Outlast/BFG defaults, plugin-declared paths, idempotency, preservation of existing files, traversal rejection and symlink rejection. The package workflow runs this test alongside the Core Host descriptor tests. No native engine build is selected by this change.

## Package-only hand-off for OAgin 0.5.73 — 2026-12-18

The `.oagin-build-engine-matrix` marker is set to `engine=package` for this application/storage-only release. The package workflow must validate and reuse the twelve immutable ARM64 engine Releases already recorded in `.oagin-engine-artifact-runs.json`; it must not start a native engine build. The separate per-engine selector treats `package` as an empty engine matrix.


## Outlast Linux ARM64 Core — 2026-12-18

Outlast is a legacy Activity/JNI integration, not an ABI v1 plugin. Its ARM64 native libraries remain in the independently published Core Store package, while the app owns the namespaced SDL2 Java host, the isolated `:outlast` Activity and its launch adapter.

- Native Core Release: [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977), built independently in [workflow #188](https://github.com/Lacee5210/OAgin/actions/runs/50256201977).
- Native library inventory: `libOLSL.so` and `liboutlast.so`, arm64-v8a, with SHA-256 and 16 KB ELF validation.
- Required user data: `Binaries/Linux/OLGame.x86_64`, `Engine/` and `OLGame/`. A Windows `Binaries/Win32/OLGame.exe` or `Binaries/Win64/OLGame.exe` is a different executable format and is rejected.
- The APK-side data inspector rejects incomplete trees, symbolic links and paths escaping the selected game root. The full import is capped at 50,000 regular files and 8 GiB.
- The app-only integration reuses the already published Outlast Core and all previously verified engine artefacts. Do not select `all-pending` for this change; the application release uses `engine=package` and the existing verified-package workflow.
- External mods and Whistleblower are not enabled. Physical-device launch, graphics, audio, input, lifecycle and gameplay remain unverified until tested on the target device.

See [Outlast Linux ARM64 Core](OUTLAST_LINUX_ANDROID_CORE.md), [OAgin 0.5.75 validation](VALIDATION_0.5.75.md) and [BUILD_STATUS.md](../BUILD_STATUS.md).


## Quake II Enhanced compatibility boundary

The device uses Quake II Enhanced / KEX rerelease and contains one base-game PAK. The user's current source path is `Quake II/baseq2/pak0.pak`; other releases may store it under `rerelease/baseq2/pak0.pak`. OAgin accepts either original source layout and stages the unchanged file at the private `game-incoming/baseq2/pak0.pak` path. Classic retail `pak1.pak` and `pak2.pak` are not required. The existing `yamagi` Core is the classic 8.70 / Quake II 3.21 engine and cannot load the rerelease asset/game-code layout; upstream Yamagi documents the missing classic `pics/conchars.pcx` resource when pointed at the rerelease PAK.

The experimental `yquake2remaster` fork is not selected because its own README still lists rerelease single-player support as unfinished. OAgin selected [Q2REPRO](https://github.com/Paril/q2repro), a Q2PRO fork targeting the KEX Quake II rerelease. Pinned sources: Q2REPRO `d9b759715e798cdba37200998607152480231850`, rerelease-game `e4e233a5f38bd0a7c2c143916723386051241091`, q2proto `17cdce41baa1032dee9e79cfe2f110a90f7b13e8`, SDL3 3.4.14 SHA-256 `30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb`. The branch `integrate/quake2-enhanced-q2repro` contains pinned Android source preparation, an upstream SDL3 Android CMake build plus Q2REPRO Meson client build, private Core SONAMEs, ARM64/16 KB verifier, strict USTAR packager, byte-verified SDL3 3.4.14 Java/JNI namespace, isolated `:q2repro` Activity/Core loader/adapter and single-PAK launch path. Workflow [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361) passed end to end: the isolated Android ARM64 Q2REPRO build completed all 367 Ninja tasks, the four-library ELF64/AArch64/16 KB verifier passed, and the strict USTAR archive plus SHA-256 sidecar were uploaded as Actions artifact `OAgin-ARM64-q2repro-50375427361` (artifact ID `17261751925`). The tarball SHA-256 is `01b009037a1aa9a8f1b1b652d72592e67ae6c576aa0e47143b722ca0a0a3954a`. The focused 14-test Python suite and Android Java compilation for `:q2repro-runtime` / `:app` also passed. **Device test status (2026-12-19): successful Quake II Enhanced launch on the target Android device was confirmed by the user.** This marks the runtime as launch-tested on device; it does not, by itself, certify the full single-player campaign, all rendering/audio/input paths, suspend/resume or save/load.

Track remaining feature checks in [QUAKE2_ENHANCED_ANDROID_RUNTIME.md](QUAKE2_ENHANCED_ANDROID_RUNTIME.md). Keep the existing classic `yamagi` Core intact. The catalogue separates `quake2` classic from `quake2-enhanced` (engine ID `q2repro`). Do not require classic `pak1.pak` / `pak2.pak`. The native build, Android compilation, APK verification and initial device launch gates have passed; full gameplay, control, audio, graphics and lifecycle coverage must be tracked separately.


## Quake II Enhanced / Q2REPRO Core Store publication

Quake II Enhanced uses engine ID `q2repro` and game ID `quake2-enhanced`; it is separate from the classic `yamagi` Core. The Q2REPRO integration branch contains its dedicated SDL3 Activity, runtime status verifier, launch adapter and game catalogue entry. The existing generic Core Store discovers prereleases from the public GitHub Releases feed and installs the archive plus SHA-256 sidecar.

The Q2REPRO publisher restores only the artifact from successful native build run `50375427361`; it does not call an NDK/native build. Before publishing, `scripts/verify_q2repro_core_release.py` validates the archive digest, strict USTAR member inventory, runtime manifest pins, all four library SHA-256 values, the single-file Enhanced data contract, and then invokes the ARM64/16 KB ELF verifier. The immutable prerelease tag is `oagin-engine-q2repro-50375427361`; Core Store discovery uses the public `Lacee5210/OAgin` repository and requires no GitHub credentials on the device.

The Quake II Enhanced Core uses the adapter already packaged in the Q2REPRO-enabled OAgin APK source. The native four-library payload remains outside the APK. Installing this Core does not enable classic Yamagi support for the Enhanced PAK and does not change any other engine.


## Shared launch-stage reuse

The base APK owns a generic, versioned game-data staging cache in `FileStager.stageEntriesCached()`. It does not belong to an individual Engine Core and therefore does not require Core rebuilds. The cache is scoped to the persistent engine/game/profile session and is invalidated when any selected source URI, source size, source modification timestamp, required staged path or staged file length changes. Content providers without reliable last-modified metadata are fail-closed to the normal copy path.

A cache hit only bypasses redundant file copying. Each engine adapter still validates its own Core, game files, Activity/JNI setup, renderer and lifecycle before native launch. Core hash/ELF checks are not skipped. The cache does not keep native Activities or game processes alive in the background.


## Common launch preparation UI

The Android launcher owns one full-screen loading surface shared by every launchable built-in adapter and every dynamic Core Host ABI v1 plugin. It appears before the asynchronous file preparation step, reports copied-file progress when staging occurs, and remains until the adapter's Java Activity hand-off succeeds or reports an error. This behavior belongs to the base APK and does not require each Core archive to bundle Java UI code.

The loading surface is a preparation indicator, not a native-game readiness signal. A Core can still spend additional time initializing its renderer, loading game resources or drawing its first frame after Android accepts the Activity hand-off. A CI package pass does not replace physical-device startup testing.


## ELF DT_NEEDED offset validation — Quake 4 Core installation fix (2026-12-21)

The Core installer derives native library load order from ELF64 `DT_NEEDED` entries. The old reader used a fixed 1 MiB maximum offset without reading `DT_STRSZ`, so a valid large dynamic string table could be rejected even when the dependency name was completely inside the table and file-backed `PT_LOAD` segment.

The reader now validates the full `DT_STRTAB`/`DT_STRSZ` mapping and bounds every dependency offset against the actual string-table size. It also requires a complete `PT_DYNAMIC` table with a `DT_NULL` terminator and a NUL-terminated dependency name no longer than 256 bytes. All existing ELF64/AArch64, library inventory, hash, 16 KB alignment, archive safety and atomic activation checks remain in force.

This is an APK-owned Java installer correction. The already verified Quake 4 Core from [oagin-engine-quake4-50600816569](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-50600816569) and all other native engine artifacts are reused; no native engine is rebuilt. See [Quake 4 Core installation validation](VALIDATION_QUAKE4_CORE_INSTALL.md).


## Core storage cleanup and manual removal

A verified Core update does not immediately delete the previous version: legacy engines can map native libraries in dedicated Android processes that are not visible in the launcher's in-process loader map. On a later cold application start, OAgin first checks Android's running-process list and defers cleanup while any secondary OAgin engine process is alive. Once no secondary engine process is running, startup cleanup removes every inactive version directory and abandoned `.installing-<build>` staging directory. A Core whose libraries are loaded in the current process is also preserved. A corrupt or missing active pointer, or unavailable process information, is treated conservatively: automatic cleanup skips the engine rather than guessing which files are safe to delete.

The Core Store also exposes **REMOVE CORE** for an installed package. Removal is blocked while any secondary OAgin engine process is running or that Core's native libraries are mapped in the current process; close the game completely and retry. The operation removes only `files/oagin/engine-cores/<engine-id>` and does not delete `OAgin/Games`, private game profiles, settings, mods, configuration or saved games. The user must confirm the operation.


## Return to Castle Wolfenstein Core (2026-12-22)

RTCW uses the existing legacy APK adapter contract: the APK provides the Java/SDL host and game-data adapter; the native engine payload is a separately installed Core identified by `engineId=rtcw` and Release tag `oagin-engine-rtcw-<build-number>`. The host module must not embed `jniLibs` or the runtime manifest asset. Its AAR is independently compiled and checked for the SDL/RTCW host classes and for the absence of native payloads.

The Core tarball is `OAgin-ARM64-rtcw-<build-number>.tar.gz` with a SHA-256 sidecar. It contains exactly seven ARM64 native libraries under `rtcw/arm64-v8a/`, one `oagin-rtcw-runtime.json` manifest and the five required upstream license notices. The package builder writes strict POSIX USTAR entries and rejects links, devices, duplicate or unsafe paths, unverified hashes and any PK3/PAK/EXE game-data content. The separate `OAgin-RTCW-Source-<build-number>.tar.gz` Release asset contains the pinned corresponding source, OAgin Android/Core patches, build scripts and license notices; it contains no binaries or commercial game data.

`RtcwCoreLoader` verifies the active installed build, exact upstream revisions, AArch64/16 KB attestations, native-library hashes and Core-package flags before loading libraries from absolute paths in OAgin-private storage. The C-side VM module loader is patched to resolve only the three known RTCW game modules from that same directory. The physical-device smoke-test flag remains false until the game has passed real launch, rendering, audio, input and lifecycle tests. See [RTCW_ANDROID_PORT_ANALYSIS.md](RTCW_ANDROID_PORT_ANALYSIS.md).

**Published ARM64 Core:** [`oagin-engine-rtcw-51065013897`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-rtcw-51065013897), produced by isolated workflow [#51065013897](https://github.com/Lacee5210/OAgin/actions/runs/51065013897). The Core archive is `OAgin-ARM64-rtcw-51065013897.tar.gz` (10,935,025 bytes; SHA-256 `6366a3aa4f74ac7928c1afc5b0481679f56acde7b215e88697fd2df5ceae1461`). The separate corresponding-source archive is `OAgin-RTCW-Source-51065013897.tar.gz` (83,567,871 bytes; SHA-256 `faceff536223ebd9bd7bb25d45b1cf64606fa367d0aa23f19744b8628b6ee577`). Both archives have published SHA-256 sidecars. The tag and archive names match the generic Core Store release-discovery convention; prerelease Releases are accepted, while drafts are ignored.

The isolated CI build passed 14 RTCW integration tests, 7 Android host JUnit tests, app-side Java compilation, the complete ARM64 native build, exact seven-library and SHA-256 inventory, dependency closure and 16 KB ELF alignment. The runtime host AAR contains the Android/SDL Java host but no native RTCW libraries; the seven native libraries remain in the independently installed Core. **Physical Android-device install and gameplay smoke tests remain pending**, and commercial single-player PK3 data must be imported by the user.

The complete OAgin APK is assembled separately by the verified-artifact package workflow after restoring all thirteen pinned engine Core payloads, including RTCW. Its sparse checkout includes `rtcw-runtime`; the APK verifier requires the RTCW Java launch/SDL Activities and their isolated inheritance, while rejecting all RTCW-specific engine libraries and Core provenance assets from the APK. RTCW participates in the common pinned-NDK `libc++_shared.so` ABI and SHA-256 attestation step. Its C++ runtime remains inside the separately installed RTCW Core; the base APK still contains no RTCW native libraries. The isolated RTCW job remains limited to one engine and never rebuilds another Core.
