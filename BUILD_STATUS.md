## 2026-12-18 — Separate Outlast Windows recomp Core feasibility review

- Created a dedicated branch `feature/outlast-windows-recomp-core` from the reviewed Outlast mainline candidate. The existing Linux Outlast integration and its Core artifacts are untouched.
- Added [`docs/OUTLAST_WINDOWS_RECOMP.md`](docs/OUTLAST_WINDOWS_RECOMP.md) with the Windows target architecture, implementation plan, build gates and current status.
- Reviewed upstream [VinTeRuS/outlast-re](https://github.com/VinTeRuS/outlast-re), pinned snapshot commit `50f5b6a8cf59f3c1d5790497462cc8063f24e163`, release `v0.2.2`. Its configuration explicitly targets **GOG 1.0a**, with expected `Binaries/Win32/OLGame.exe` SHA-256 `fc06a9d562ea41757fa7c95abae67c89fb4f56a9c970122fdef2f15758f2bb0d`. The user's stated GOG 1.0 version is not yet verified against this fingerprint.
- **Licensing blocker:** GitHub reports no declared license for the upstream repository and the reviewed root tree has no `LICENSE` file. No upstream source was copied or vendored, and no derivative native runtime was built or published.
- **Build boundary:** the upstream build requires the user's actual game executable. That proprietary executable and the game-specific generated recompilation output must not enter the public repository, public Actions logs/artifacts or a public generic Core Release.
- **Status:** Windows recomp Core **NOT BUILT**; OAgin APK unchanged; Linux Outlast Core unchanged; no Windows recomp device launch is claimed. Next gates are explicit upstream reuse/redistribution terms and local SHA-256 verification of the user's GOG `OLGame.exe`.

## 2026-12-18 — Outlast Game Library / shared folder fix: OAgin 0.5.72 package verified

- **Code scope:** the Outlast feature branch displays a separate installed-Core card in Game Library even when no commercial game data has been imported. It keeps runtime installation, data detection and launch readiness as separate states.
- **Shared folder:** after a successful Outlast Core installation, the app creates/repairs `/storage/emulated/0/OAgin/Games/Outlast/` and its `Engine/`, `OLGame/`, `Binaries/Linux/` and optional `OLGame/CookedLinuxDLC/` folders when Android all-files access is granted. Without that user-granted permission, the app reports the exact requirement and retains the SAF `IMPORT GAME FOLDER` fallback.
- **Package-only build PASS:** workflow [#50170199065](https://github.com/Lacee5210/OAgin/actions/runs/50170199065) completed successfully from commit `671fff69d011fc8717329b1ba38fbe80ef95c4dd`. It restored the existing independently verified ARM64 artifacts, compiled the Android/Outlast Java host, passed the 13-runtime native inventory/hash and 16 KB checks, built and verified the OAgin 0.5.72 APK, and published a prerelease candidate. No engine-native compiler was invoked; the published Outlast Core from workflow #182 was not rebuilt.
- **Regression PASS:** workflow [#50170229587](https://github.com/Lacee5210/OAgin/actions/runs/50170229587) passed on the latest feature-branch documentation commit `d629d647fd354912a838e995197e7a5c4f25da11`. The only commit after the APK build changed this BUILD_STATUS.md file; the APK source is therefore identical to the package-verified code.
- **Candidate APK:** [OAgin 0.5.72 Outlast mainline candidate](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-outlast-mainline-50170199065), APK SHA-256 `33ba92f461277b856cbfe8bd85dffbe72e8bc0ea17a71a44adfa982e1d05706a`. This is a non-latest prerelease candidate, not the stable `v0.5.71` APK and does not change GitHub Latest.
- **Release boundary:** PR #22 remains a draft and is not merged into `main`. Physical-device Outlast launch/gameplay remains unverified and fail-closed pending the pointer-tagging and guest ELF-loader security reviews. A verified APK package is not evidence that Outlast can already be launched or played.

## 2026-12-17 — PR #22 Outlast Game Library regression correction and package-only APK validation

- **CI diagnosis:** Actions run [#866](https://github.com/Lacee5210/OAgin/actions/runs/50167911190) ran 471 Python regression tests; 470 passed and one newly added Outlast Game Library assertion failed. The implementation correctly displays `GAME DATA NOT IMPORTED` as the prefix of a longer actionable sentence, while the test incorrectly required that label to be the entire quoted Java string.
- **Test correction:** the assertion now checks the actual displayed missing-data prefix and the positive data-signature message, and explicitly guards the independent `dataFound` conditions (`detection.isDetected()` plus non-empty matched files). This keeps the important distinction between an installed Core and imported game data.
- **Package-only workflow:** PR #22 is enabled for a dedicated package-only push path. It must restore and verify the existing twelve immutable engine artifacts, compile the Android app/Outlast Java host and assemble OAgin 0.5.72 without selecting or invoking any engine-native compiler. The Outlast ARM64 Core from workflow #182 remains an independently published artifact and is not rebuilt by this APK job.
- **Sparse-checkout correction:** review of the package workflow found that the self-hosted sparse checkout omitted the `outlast-runtime/` Gradle module. Added it to both sparse-checkout root lists so the isolated package workspace contains the Outlast Java/JNI host and its source tests before Gradle and the regression suite run.
- **Distribution boundary:** the branch package is published only as a uniquely tagged GitHub prerelease candidate; it does not update the stable `v0.5.71` release or GitHub Latest. Physical-device Outlast launch remains blocked pending the pointer-tagging and guest ELF-loader security reviews and subsequent gameplay validation.
- **Verification state at this entry:** the corrected assertion has been committed; the new test/package workflow result and APK checksum are pending and must be recorded only after the Actions run completes.

## 2026-12-17 — Outlast ARM64 Engine Core #182 and Core Store migration

- **Native build PASS:** [isolated workflow #182](https://github.com/Lacee5210/OAgin/actions/runs/50148407137), source commit `2b7a68a8683c965abed3e11d0ff58598a08d5922`. The workflow selected only `outlast`; no other engine compiler was run.
- **Verified outputs:** `libSDL2.so` and `libmain.so`, ARM64 `arm64-v8a`, NDK `27.3.13750724`. The native verifier passed the two-library inventory, AArch64 identity, JNI namespace, offline HLE network policy, dependency closure and 16 KB ELF/RELRO checks.
- **Published public Core:** [`oagin-engine-outlast-50148407137`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50148407137). Archive: `OAgin-ARM64-outlast-50148407137.tar.gz`, with SHA-256 sidecar. No GitHub token is required by the app's public Core Store.
- **Core Store integration:** the APK retains the one-time SDLActivity/JNI host, touch controls and the private game-data inspector. The Outlast module excludes native `jniLibs` and the engine provenance asset; only the SDL zlib license notice is bundled with the Java host. The native libraries and provenance manifest are installed separately under `files/oagin/engine-cores/outlast/<build>/payload`.
- **Legacy-host boundary:** Outlast's upstream native entrypoint is SDL `SDL_main`, not `oagin_core_query_v1`. The SDL Activity/JNI host is a one-time APK dependency; subsequent Outlast native Core releases can update without recompiling the APK or another motor.
- **Launch remains fail-closed:** the upstream pointer-tagging compatibility requirement still needs a process-scoped security review. The guest ELF loader's fixed-address mappings, segment bounds and W^X transitions also require an independent security audit. OAgin does not set the upstream app-wide `android:allowNativeHeapPointerTagging=false` attribute.
- **Device testing pending:** no Outlast gameplay, GLES 3.2 rendering, Wwise audio, touch/controller, pause/resume, save/load, stability or Whistleblower campaign activation is claimed.
- **Planned APK host package:** `versionCode 80`, `versionName 0.5.72`; package-only build must use the existing twelve verified engine artifacts and must not invoke any engine compiler.
- **Java compile correction:** the first Android JVM check found missing `Set`/`HashSet` imports in the Outlast staging path; the imports are added for the next CI run. Whistleblower remains blocked until complete DLC and in-game activation tests pass.

## 2026-12-17 — OAgin 0.5.71 Stable Final Release published (Latest) — Core Host API v1

- User requirement: the OAgin APK must have one persistent connection layer so that future engines are discovered from the public Core repository, downloaded and launched without rebuilding the APK for every new motor.
- Architecture: ABI v1 C interface in `core-host-sdk/include/oagin/core_plugin_api_v1.h`; APK-owned `liboagin_core_host.so`; isolated `:oaginCoreHost` Android Activity; versioned `oaginCorePlugin` descriptor embedded in the existing runtime manifest.
- Automatic registration: the installed-Core scanner enumerates active Core installations, validates each plugin descriptor and entrypoint against the existing SHA-256-verified native inventory, and merges supported games/engine choices into `EngineRegistry` and `GameCatalog`.
- Generic launch: the APK reads the descriptor's required data files, stages only manifest-allowed game data and mods into app-private storage, and forwards Surface, touch, keyboard, controller and Activity lifecycle events through the stable ABI.
- Native libraries remain SHA-256/AArch64/16 KB validated. No downloaded DEX, JAR, Java Activity or remote class loader is used. Engine-specific rendering, audio and virtual-control mappings remain inside the Core plugin.
- Legacy compatibility: existing Cores without `oaginCorePlugin` continue to use their existing APK adapters; they are not falsely auto-promoted. Each legacy engine needs a one-time migration to ABI v1. Future compatible releases are Core-only.
- Release version: versionCode 79 / versionName 0.5.71. The stable `v0.5.71` tag points to the dedicated `release/oagin-0.5.71` branch; at publication time the application and Core Host source had not yet been merged into `main`.
- Follow-up hardening on this branch: the ABI input callback now returns whether keyboard/controller events were consumed, so unhandled Back/controller events can fall through to Android; failed plugin creation no longer calls `last_error()` with a null instance.
- The isolated Core Host process now tracks active host Activities and is terminated only after the final game host closes. Closing one of multiple host Activities can no longer terminate another active game; incompatible already-loaded native SONAMEs remain fail-closed.
- Added Android JVM tests for compatible/legacy descriptors, unsupported ABI ranges, missing entrypoint inventory, traversal/staging allow-list violations and duplicate game IDs.
- Added a standalone Android NDK CMake target for the minimal SDK plugin example and `scripts/verify_core_host_sdk_example.py`, which checks the AArch64 shared-object type, exported global `oagin_core_query_v1` symbol and all 16 KB `PT_LOAD` alignments.
- Updated the package workflow to run the descriptor tests and compile/verify the SDK example before APK verification. Invalid installed plugins are now recorded as bounded `CORE_PLUGIN_REGISTRATION_SKIPPED` log events instead of being silently discarded.
- Updated `docs/CORE_HOST_API_V1.md`, `docs/ENGINE_CORES.md` and the README so the implemented ABI and legacy migration boundary are accurately described.
- Checkout failure diagnosed from Actions run #728: the self-hosted runner's Git supports `git sparse-checkout add` without the newer `--cone` option. The cone mode is already established by the preceding `git sparse-checkout set --cone`; the redundant unsupported option is removed, with a regression assertion added.
- Follow-up diagnosis from Actions run #730: the later `Materialize required project sources` step reset the sparse-checkout roots without `core-host-sdk`, despite the initial checkout including it. The SDK root is now retained in both sparse-checkout sets, and the materialization step checks that the ABI header and manifest example exist before running tests. A dedicated regression test guards this second-stage checkout list.
- APK build diagnosis from Actions run #732: `:app:compileDebugJavaWithJavac` exposed two lambda-capture errors in `MainActivity.showGameDetails()` because the mutable local `engine` was referenced by dialog callbacks, plus a missing `java.nio.file.Files` import in `EngineCoreInstaller`. Fixed by capturing a final `diagnosticEngine` for the two callbacks and importing `java.nio.file.Files` (also removed a duplicate `Comparator` import). Added regression assertions for both compiler fixes. The 13-engine artifact restoration, native matrix and pre-Gradle checks passed; APK assembly stopped only at these Java compile errors.
- Regression-suite diagnosis from Actions run #735: all 441 Python tests executed; the only failure was the pre-existing `test_game_details_and_runtime_diagnostics_share_the_same_status_source`, which still expected the old `showRuntimeDiagnostics(engine)` lambda after the Java compiler fix changed it to the final `diagnosticEngine` capture. The Core Host API tests and all other Python tests passed. Updated the runtime-info test to assert both final-reference callbacks and reject the stale mutable-variable lambda.
- Stable publication: **SUCCESS** — [OAgin 0.5.71 Final Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.71), published as a non-draft, non-prerelease GitHub Latest release by [Actions run #739](https://github.com/Lacee5210/OAgin/actions/runs/50125122111). The workflow confirmed `PASS: published` after uploading the APK and SHA-256 sidecar.
- Published APK: [OAgin-v0.5.71-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.71/OAgin-v0.5.71-Android-ARM64-debug.apk), 216,281,677 bytes. SHA-256: `3e3ae958ff0911a27e2d764c91e231a9dddcf7c0810e38430c0fb64cbf52ceec`. [Checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.71/OAgin-v0.5.71-Android-ARM64-debug.apk.sha256).
- Actions #739 verification: all 441 Python regression tests passed; Gradle debug APK assembly passed; Core Host SDK ABI v1 example compiled for `arm64-v8a` and passed exported-symbol/AArch64/16 KB ELF checks; all 13 engine runtime manifests, native SHA-256 inventories, ARM64 dependencies and APK 16 KB alignment passed. All twelve independent engine Release artifacts were restored; no engine native build was rerun.
- Remaining validation: the release has passed CI/package verification, but an ABI v1 third-party engine still requires physical-device smoke testing for startup, rendering, audio, input, pause/resume, repeated launch and Core update/rollback. Existing legacy engines still need one-time migration to ABI v1 before they become plug-and-play external Cores.
- Successful package verification: GitHub Actions run #736 completed with all 441 Python regression tests passing, Gradle debug APK assembly successful, the Core Host SDK ARM64 example compiled and passed ELF/export/16 KB checks, and the complete 13-engine APK inventory/checksum/16 KB verification passed. The prepared APK was `OAgin-v0.5.71-Android-ARM64-debug.apk` (versionCode 79; SHA-256 `3e3ae958ff0911a27e2d764c91e231a9dddcf7c0810e38430c0fb64cbf52ceec`).
- Release branch workflow: the default-branch workflow allowlist permits only this dedicated version branch for the one-time `[publish-latest]` commit; a `[skip-package-run]` / `[skip-latest]` guard prevented the workflow-configuration-only `main` commit from republishing or changing the existing stable release.
- No existing native motor is selected for recompilation. This is a package-only launcher/host change; previously verified engine Release artefacts are reused.
- Main source synchronization: this integration brings the exact v0.5.71 application/Core Host implementation, SDK, tests and updated engine documentation into `main`. It reuses the already verified engine artefacts; it does not request or perform any native engine rebuild.
- Main merge verification: [PR #21](https://github.com/Lacee5210/OAgin/pull/21) was squash-merged as commit `3f84314898c026552b67110ea3e158dbc64a01fc`. The package workflow for this commit completed as **skipped** because `[skip-package-run]` and `[skip-latest]` were set; no new APK publication or engine-native rebuild was started.

## 2026-12-17 — OAgin 0.5.70 stable Final Release published; DOOM 3 BFG Core corrected

- **Status: SUCCESS — stable Final Release, published at that time; superseded as Latest by [v0.5.71](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.71).** The v0.5.70 release remains published with `draft=false` and `prerelease=false`.
- **APK:** [OAgin-v0.5.70-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.70/OAgin-v0.5.70-Android-ARM64-debug.apk), 215,217,744 bytes. SHA-256: `3978143074a4789c2a4a5535a21e83fa836f23376fd70b61fa15e46bda7c2538`. [Checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.70/OAgin-v0.5.70-Android-ARM64-debug.apk.sha256).
- **BFG-only native build PASS:** [workflow #50082097988](https://github.com/Lacee5210/OAgin/actions/runs/50082097988), source commit `9f0e1c00d2107c1b39063efaae803591ad89d686`. The selector built only `doom3bfg`; other engines were not recompiled.
- **New immutable BFG Core:** [oagin-engine-doom3bfg-50082097988](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50082097988). Archive `OAgin-ARM64-doom3bfg-50082097988.tar.gz`, 34,340,683 bytes; SHA-256 `dd6e1c638f44ba15ede40af0979ae946d7834a4ed23a91c08eb9081a9436693b`. [SHA-256 sidecar](https://github.com/Lacee5210/OAgin/releases/download/oagin-engine-doom3bfg-50082097988/OAgin-ARM64-doom3bfg-50082097988.tar.gz.sha256).
- All three BFG ARM64 ELF files passed AArch64/ELF64, dependency closure, required defined `.dynsym` exports and 16 KB `PT_LOAD` alignment checks.
- **Application-side Core detection fix:** after a verified Core activation, MainActivity invalidates the old runtime-status cache, forces a new background inspection and discards any older in-flight scan. Install/cache events are logged to `oagin.log`.
- **Validation PASS:** [Python regression workflow #50086487045](https://github.com/Lacee5210/OAgin/actions/runs/50086487045) and [package/ APK verification workflow #50086486993](https://github.com/Lacee5210/OAgin/actions/runs/50086486993). The package workflow restored twelve already-verified engine builds, verified the 13-engine native matrix, generated the APK and passed APK/native manifest/checksum/16 KB alignment checks.
- The package manifest changes only the DOOM 3 BFG engine artefact to run #50082097988. GZDoom #49753493713, Quake 4 #49219816681, OpenJK #49140667702, FTEQW #49090407738 and all other previously successful engine runs remain unchanged.
- **Device caveat:** CI and package validation pass, but this does not prove gameplay on the target phone. The new APK/Core still need a physical-device launch test through the BFG menu, GLES rendering, audio and input before declaring DOOM 3 BFG fully playable.


## 2026-12-17 — OAgin 0.5.69 stable Final Release published

- **Status: SUCCESS — stable Final Release, marked Latest.** GitHub's `/releases/latest` endpoint resolves to [v0.5.69](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.69). The release is published (`draft=false`, `prerelease=false`), not a candidate.
- Public repository: `Lacee5210/OAgin`. Core Store discovery, Core archive downloads and SHA-256 sidecar downloads require no user token or GitHub account. The application sends no `Authorization` header for public Core requests; no token field/storage is present in the app. The GitHub Actions publisher credential is CI-only and is not shipped in the APK.
- Main commit: `4a32b47f07763f6eced75c43e2c4310bd5f7e062`; successful package workflow [#50063428462](https://github.com/Lacee5210/OAgin/actions/runs/50063428462); successful regression workflow [#50063428334](https://github.com/Lacee5210/OAgin/actions/runs/50063428334).
- APK: [OAgin-v0.5.69-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk), 215,216,672 bytes. SHA-256: `9f54afed07a063783e0da1534e339c91f410593d24036bab8dcb7d12a483d9e2`. [Checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk.sha256).
- Python regression, Android JVM tests, Java compilation, shell checks, APK-content checks, engine-manifest checks and 16 KB native alignment all passed.
- The package restored twelve previously compiled ARM64 engine artifacts and the separately attested Xash3D runtime, verified the full 13-engine native matrix and SHA-256 inventory, and did not rebuild any engine. A failed package stage therefore cannot force successful individual engine builds to be repeated.
- This is a package/CI verification result, not a claim that every supported game has been smoke-tested on a physical device. In particular, keep the DOOM 3 BFG device-playability status separate until a new device log confirms startup and rendering.

# OAgin 0.5.66 — DOOM 3 BFG correction and NFS MW ARM64 build preparation

> **Candidate:** versionCode 74 / versionName 0.5.66 (package-only BFG launcher correction; target-device verification pending).
> **Latest published package:** [OAgin 0.5.65](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.65), package workflow [#624](https://github.com/Lacee5210/OAgin/actions/runs/49861268996).
> **Native engine inputs:** unchanged. Reuse GZDoom #49753493713, DOOM 3 BFG #130, Quake 4 #120 and all other independently verified engine artifacts.
> **0.5.66 finding:** Q3E's ParseCommandLine() copies the supplied command tokens directly into argv. RBDoom3BFG's Android main() then intentionally drops argv[0] before calling common->Init(). OAgin previously began the command with +set fs_basepath, so that first setting was discarded. Q3E changes CWD to gameRoot/base. The BFG Sys_DefaultBasePath() checks the executable directory for a base/ child, then checks the CWD for a base/ child; that second check would look for gameRoot/base/base. If neither exists, Android falls back to the hard-coded /sdcard/diii4a/doom3bfg path.
> **0.5.66 correction:** prepend the dummy argv[0] token "doom3bfg" before the first +set. This preserves the complete fs_basepath/fs_savepath/fs_cdpath/fs_game settings after the native main() drops argv[0]. No native source or .so is changed or rebuilt.

## 2026-12-16 — Need for Speed: Most Wanted independent ARM64 build targets

- Added two separate manual build choices to `.github/workflows/android-arm64-per-engine.yml`: `nfsmw-xbox` and `nfsmw-pc`. Both are intentionally excluded from `all-pending`; the normal combined APK pipeline does not require personal game files.
- Added independent scripts: `scripts/build_nfsmw_xbox_android_arm64.sh` (original Xbox Black Edition NTSC-U, not Xbox 360) and `scripts/build_nfsmw_pc_android_arm64.sh` (PC x86 `Speed.exe` static recompilation). The shared `scripts/verify_nfsmw_arm64_bundle.py` checks the expected native library inventory, ELF64/AArch64/ET_DYN and 16 KB PT_LOAD alignment, then writes a private SHA-256/provenance manifest.
- Xbox source pins: `aribrilliantsyah/NFSMW-Recompiled-Mobile` `783bedc1347ccf1f78525d5dba17644ad4ab123c`; `TGP482/XboxXBERecomp` `15a0c2b06ee0493737f2604bafb0c1b152c5aa92`. Required owner-supplied NTSC-U Black Edition `default.xbe` SHA-1: `f636a16af04171089f879a4bed646e185c734233`.
- PC source pins: `codepdbh/nfsmwpc-recompiled` `df00a1abce60b791db8209984b44007905cd6d2a`; shared NFSU2 Android/DXVK preparation `71d6c7f8ce08b7797ad09ab1071a3b6073756bc6`; pcrecomp base `35548b8d0fd8aa853da67edcf7cd6134f6b9cdc7`; DXVK native `c8dc91fabd00cac11d697ccf07426e798393cd40`. Supported PC `Speed.exe` SHA-256: `80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c`. Build also requires the owner's matching `server.dll`, `d3dx9_26.dll` and `SOUND/**/*.abk`.
- Private inputs default to `$RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-xbox/default.xbe` and `$RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-pc/`. Generated guest C, native libraries and manifests stay in separate `oagin-private-engine-cache/nfsmw-xbox/` and `.../nfsmw-pc/` directories on the self-hosted runner; no game-derived binary is sent to a public Actions artifact or Release.
- **Build state at this commit:** build scripts, dispatcher, manual workflow selection, input checks, provenance and documentation are prepared. Actual ARM64 compilation and target-device tests are still pending. These are native build targets only; neither edition is yet registered as a playable OAgin game because its OAgin Activity/JNI/NativeActivity, data staging and control adapters still need integration.
- See [`docs/NFSMW_ARM64_BUILD.md`](docs/NFSMW_ARM64_BUILD.md), [`docs/ENGINE_PORTING_MATRIX.md`](docs/ENGINE_PORTING_MATRIX.md) and [`docs/WINDOWS11_ARM64_ENGINE_MATRIX.md`](docs/WINDOWS11_ARM64_ENGINE_MATRIX.md).

## 2026-12-16 — NFS MW PC owner-input inspection

- Inspected the newly supplied `speed.exe`, `server.dll`, `d3d9.dll` and `server.cfg` without committing or publishing the commercial binaries.
- `speed.exe` is x86 PE32 and matches the exact supported SHA-256; `server.dll` is x86 PE32 and passes the builder's architecture requirement.
- `d3d9.dll` is x86 PE32 but is not the separately required `d3dx9_26.dll`. The current PC builder does not treat the two names as interchangeable.
- `server.cfg` is not consumed by the PC ARM64 build script. The correct `d3dx9_26.dll` and at least one `SOUND/**/*.abk` sound bank are still missing.
- Conversation uploads are not automatically transferred to the self-hosted runner; PC build inputs must be placed under its private `oagin-private-game-data/nfsmw-pc/` folder. No PC ARM64 compile or launcher/device integration is claimed from file inspection alone. Details and SHA-256 records: [docs/NFSMW_ARM64_BUILD.md](docs/NFSMW_ARM64_BUILD.md).

## 2026-12-16 — OAgin 0.5.66: BFG command-line argv[0] alignment

- Reviewed the pinned Q3E source at `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1`. `ParseCommandLine()` tokenizes the supplied string as-is and `Q3E_DumpArgs()` copies that exact argument list; it does not insert an executable name.
- The pinned RBDoom3BFG Android `main()` calls `common->Init(argc - 1, &argv[1], NULL)`, which treats `argv[0]` as the executable token and drops it.
- OAgin's previous command started with `+set fs_basepath ...`; therefore the first `+set fs_basepath` and its path were discarded before the engine processed startup variables. The Q3E launcher had already changed CWD to the staged `base/` directory. The pinned BFG `neo/sys/posix/posix_main.cpp` `Sys_DefaultBasePath()` first checks the executable directory for a `base/` child, then checks the CWD for a `base/` child. In OAgin's layout that second check would test `gameRoot/base/base`; when absent, `neo/framework/Licensee.h` supplies the Android hard-coded fallback `/sdcard/diii4a/doom3bfg`. `idFileSystemLocal::Init()` then tries to load `default.cfg`; if it cannot, it calls `common->FatalError("Couldn't load default.cfg")`. The lost `fs_basepath` therefore directs startup away from the staged data and can explain the observed early fatal exit.
- OAgin 0.5.66 prepends `doom3bfg` as a dummy program-name token. The remaining `+set` tokens now reach BFG intact. A source-contract regression test checks the token order and key filesystem settings.
- This is a package-only Java/Gradle change. It reuses immutable BFG #130, Quake 4 #120, GZDoom #49753493713 and the other verified per-engine artifacts. No engine builder is selected.
- **Validation boundary:** CI/package success does not equal physical-device success. The next HONOR CRT-NX1 run must reach native startup, GLES renderer creation and the BFG title/menu; capture the new `oagin.log` if it still exits. Keep `androidDeviceSmokeTested=false` and do not mark BFG playable until the device test passes.


## 2026-12-16 — OAgin 0.5.64 device result: Q3E signal-handler flag is enabled but SIGABRT persists

- The uploaded OAgin 0.5.64-debug log confirms 394 files staged (8,107,693,409 bytes), readable base/_common.resources (80,383,351 bytes), valid Surface, Q3EJNI.init(ready=true), and native thread creation.
- The BFG Activity explicitly logs signalHandler=2, confirming the new JNI argument is active in the package installed on HONOR CRT-NX1 / Android 15 (API 35).
- Android still reports the isolated process as reason=SIGNALED, reasonCode=2, status=6 (SIGABRT). There is no BFG_NATIVE_BACKTRACE, and Android again exposes no retained tombstone stream.
- The BFG-only output tailer ran inside the process that was killed. Its last buffered stdout.txt/stderr.txt records may therefore remain in private staging without being copied to the shared log.
- The 0.5.65 main-process reporter now locates the latest safe private BFG session, validates that the session and log paths are not symlinks, reads at most 96 KiB and 120 final lines per stream, then records bounded BFG_POST_EXIT_NATIVE_STDOUT and BFG_POST_EXIT_NATIVE_STDERR events after the process exit record.
- This remains a diagnostic recovery change, not a gameplay fix. It does not modify native .so files or rebuild BFG/GZDoom/Quake 4/any other engine.

## 2026-12-16 — OAgin 0.5.63 device result: native SIGABRT; Q3E backtrace handler was disabled

- The uploaded OAgin 0.5.63 log confirms BFG game-data staging, `_common.resources` validation, Surface creation, `Q3EJNI.init(ready=true)` and native thread creation all completed.
- The main-process `ApplicationExitInfo` reporter then recorded the isolated `:doom3bfg` process with `reason=SIGNALED`, `reasonCode=2` and `status=6`. Signal 6 is `SIGABRT`; Android did not provide a retained trace stream in this run.
- Review of the exact pinned Q3E source (`glKarin/com.n0n3m4.diii4a`, commit `413a7b318078286ce5c4f2c4c1923491586999c1`) confirms that JNI init only installs the Q3E backtrace signal handler when `signalsHandler == SIGNAL_HANDLER_BT` (value 2). OAgin supplied 0, so its existing Java `Backtrace` callback could not receive the native signal frames.
- OAgin 0.5.64 sets the named `SIGNAL_HANDLER_BACKTRACE=2` value and labels the native callback arguments according to Q3E's actual order: signal number, PID, TID, unwind-solution mask and frames.
- This is the best-supported next diagnostic step, not proof of the aborting function or a fix for the underlying startup failure. BFG stays device-unverified until a subsequent device run reaches renderer/menu/gameplay.

## 2026-12-16 — OAgin 0.5.64 first regression run: two stale release-version expectations corrected

- Python regression workflow [#756 / 49798881388](https://github.com/Lacee5210/OAgin/actions/runs/49798881388) executed 387 tests. The new BFG signal-handler source-contract test passed; the only two failures were older tests asserting the previous 0.5.63 / versionCode 71 package version.
- Updated the public-storage feature version gate to 0.5.64 / versionCode 72 and the Quake 4 integration's package-version assertion to the same current app version. These are test-fixture expectations only; no Quake 4 or other native engine source/binary changed.
- A fresh Python regression run and package-only workflow are required before calling the 0.5.64 candidate CI-validated or releasing its APK.

## 2026-12-16 — OAgin 0.5.62 stable APK published

- Package workflow [49771068919](https://github.com/Lacee5210/OAgin/actions/runs/49771068919) completed successfully, including restoration of all twelve previously verified engine bundles, the complete 13-runtime ARM64 matrix, BFG Java/JNI host verification, Gradle/APK assembly, DEX/native inventory verification, SHA-256 attestation and 16 KB APK ZIP alignment.
- Published Release: [v0.5.62](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.62).
- APK: `OAgin-v0.5.62-Android-ARM64-debug.apk`, 1,004,618,227 bytes; SHA-256 `4edbb81af90f059d6a52dc1118a0e2e929e077b19f7fa354389a869c2fe9f83a`.
- No native engine was rebuilt. The known-good GZDoom 49753493713, BFG #130 and Quake 4 #120 artifacts were reused unchanged.

## 2026-12-16 — OAgin 0.5.62 device result: BFG reaches native thread, then stops logging

- The uploaded 0.5.62-debug log from HONOR CRT-NX1 / Android 15 (API 35) confirms the second BFG Play request is rejected with `BFG_DUPLICATE_LAUNCH_IGNORED`; only one 394-file staging operation runs.
- `BFG_GAME_DATA_READY` confirms `base/_common.resources` exists/readable (80,383,351 bytes). The Activity, valid Surface and `libRBDoom3BFG.so` are present; the native initializer returns `ready=true` and `StartThread()` returns a non-zero handle.
- Native stdout reaches the Q3E callback listing and ends at `AudioTrack:`. The log contains no later BFG output, Activity/native-output heartbeat, GLES renderer, first frame/menu, audio initialization or game-state callback. The main OAgin process continues to scan the library.
- This is evidence that the earlier duplicate-staging defect is fixed and the current failure is later, inside or immediately after native-thread startup. It does **not** identify the actual termination mechanism. Do not infer SIGSEGV, ANR or a specific audio defect from the last text line alone.
- The 0.5.63 main-process reporter queries Android's historical exit records for the exact `:doom3bfg` process, logs reason/status/signal/PID/memory metadata and saves an available trace as `bfg-exit-trace-<timestamp>-<pid>.pb`. Android can return no trace if one was not captured or has been overwritten.
- The BFG catalogue status remains device-unverified. Do not mark BFG playable or rebuild its immutable native library until the exit data or a native trace identifies a reproducible engine-side problem.

## 0.5.63 validation boundary

- Package-only Java/app diagnostics. No BFG/GZDoom/Quake 4 or other native engine build is selected.
- New reporter is queried when the main OAgin Activity returns to the foreground; its worker runs off the UI thread.
- Target process: `<applicationId>:doom3bfg`; Android API 30+ process history is used, with trace capture where available. API 31+ can provide protobuf tombstone traces for native crashes.
- New on-device gate: verify `BFG_PROCESS_STATE_SNAPSHOT`, `BFG_PROCESS_EXIT_CAPTURED` and, when provided by Android, `BFG_NATIVE_TOMBSTONE_SAVED`. Then use reason/status and tombstone frames to select the next code change.
- No claim of BFG gameplay success is made by this diagnostic update.

> **Current source state:** GZDoom remains user-confirmed working in 0.5.60 on HONOR CRT-NX1 / Android 15 (API 35). The new 0.5.61 device log shows BFG fails before native startup because the staged base/_common.resources disappears before the Activity can use it. Two launch requests against one reusable game-incoming directory indicate a duplicate-launch staging race. OAgin 0.5.62 adds a main-process guard and regression coverage; BFG remains device-unverified.

## 2026-12-16 — OAgin 0.5.61 stable APK published

- Package workflow [49765062449](https://github.com/Lacee5210/OAgin/actions/runs/49765062449) completed successfully, including artifact selection, the complete 13-runtime ARM64 matrix, SHA-256 provenance, Gradle/DEX/APK checks and 16 KB alignment.
- Published stable Release: [v0.5.61](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.61).
- APK: `OAgin-v0.5.61-Android-ARM64-debug.apk`, 1,004,617,851 bytes; SHA-256 `3ba5d3c976a57db8fe1fcba562c8d010b733465f8ed830da8c1659889025a985`.
- The package restored all 12 immutable engine bundles and did not rebuild any native engine. GZDoom #49753493713, BFG #130 and Quake 4 #120 remained unchanged.
- The 0.5.61 device log subsequently exposed the BFG duplicate-launch staging race documented above; it does not invalidate the APK's package/ELF/DEX checks, but BFG is still not device-playable.

## 2026-12-16 — 0.5.62 candidate: prevent duplicate BFG staging

- An OAgin 0.5.61-debug device log from HONOR CRT-NX1 / Android 15 shows two BFG launch requests for one profile, the expected 394-file / 8,107,693,409-byte staging transfer, then BFG_GAME_DATA_INVALID because game-incoming/base/_common.resources is missing when the isolated Activity checks it.
- The second launch is queued on the single-thread executor while the first launch is still handing off to the BFG Activity. Each request unconditionally clears the same profile game-incoming directory before copying, so a second request can remove the first Activity's game data during startup. This is the best-supported explanation from the log sequence; the attempt did not reach JNI/native initialization.
- Added doom3BfgLaunchInProgress in MainActivity. The guard is checked before scheduling the worker, logs BFG_DUPLICATE_LAUNCH_IGNORED, and is reset from the main-thread completion callback. This prevents a second Play tap from queueing another clear/copy against the same profile while the first request is being staged and handed off.
- Added a regression test that checks the duplicate guard is applied before the executor call. The app package is bumped to versionCode 70 / versionName 0.5.62.
- This is a Java-side launch/staging correction only. The package workflow must restore existing per-engine Releases. Do not rebuild GZDoom, BFG, Quake 4 or any other engine.
- BFG remains **not device-validated**. The next test must show a successful Activity data check and then proceed to BFG_GAME_DATA_READY, Surface creation, Q3EJNI.init, renderer/menu, audio and game-state events before being considered playable.

## 2026-12-16 — 0.5.61 stable release: GZDoom tested working; BFG startup diagnostics

- GZDoom is now recorded as **device-tested working** on the user's HONOR CRT-NX1, Android 15/API 35, with the published OAgin 0.5.60 APK. The attached `oagin.log` confirms the relocated SDL Activity preflight and repeated engine hand-offs; the working-game result is user-confirmed. Its immutable native artifact remains run [49753493713](https://github.com/Lacee5210/OAgin/actions/runs/49753493713), Release [oagin-engine-gzdoom-49753493713](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-gzdoom-49753493713). No GZDoom rebuild is required.
- The 0.5.60 BFG log confirms the previous VFS validator failure is gone. BFG stages 394 files / 8,107,693,409 bytes, recognizes the 80,383,351-byte `_common.resources`, creates its isolated Activity, registers 37 callback methods, receives a valid Surface and reports `Q3EJNI.init(ready=true)` plus a non-zero native thread handle.
- BFG still has **no confirmed GLES renderer, first frame/menu, game-state or audio initialization** in the supplied log. Only four early stdout records appear. This is not sufficient to mark BFG working.
- Version 0.5.61 is a package-only diagnostic update: BFG native-output file heartbeat (size/mtime/read offsets), Activity/surface/focus/thread heartbeat, audio and Q3E state callbacks, plus native backtrace forwarding. It reuses BFG run #130, Quake 4 #120, GZDoom run 49753493713 and all other verified engine bundles unchanged.
- The BFG native runtime remains immutable #130: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653. **No native engine is rebuilt** for these diagnostic changes.
- The next on-device BFG test must remain in the Activity for at least 30 seconds before switching games. If no menu appears, collect the new shared log and Android logcat from the isolated BFG process.



- Stable/latest GitHub Release: [v0.5.60](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.60), published 2026-12-16 09:01 UTC (not draft, not prerelease).
- Package workflow [49756261208](https://github.com/Lacee5210/OAgin/actions/runs/49756261208) completed successfully. Artifact selection validated all 12 isolated engine build runs; all package steps passed.
- The package restored all 12 engine bundles without invoking any native engine compiler, unified the shared C++ runtime, verified the full 13-runtime ARM64 matrix and attested every native library.
- APK verifier: 57 declared ARM64 native libraries, exact inventories and SHA-256 provenance, no undeclared/non-ARM64 native payloads, DEX host namespace checks and GZDoom stale SDL-string checks all passed.
- 16 KB page compatibility: native ELF PT_LOAD/GNU_RELRO checks and final APK ZIP alignment passed.
- DOOM 3 BFG Java/JNI host and touch-control source contracts passed package-time validation. This is not a physical-device launch test.
- Published APK: `OAgin-v0.5.60-Android-ARM64-debug.apk`, 1,004,612,363 bytes; GitHub reports SHA-256 `b8184f0f0dece1fad1cb33a54a7ea61efa04f490710b12bd2683902bb287c8a9`.
- Checksum sidecar: `OAgin-v0.5.60-Android-ARM64-debug.apk.sha256`.
- The APK is unusually large because the Quake 4 runtime bundle includes the redistributable openQ4 `baseoq4` overlay and attribution/host assets. The commercial Quake 4 retail `q4base/*.pk4` files remain excluded and must be supplied by the user. The Quake 4 isolated archive is 769,058,152 bytes.
- GZDoom was the only native engine rebuilt for 0.5.60 (run [49753493713](https://github.com/Lacee5210/OAgin/actions/runs/49753493713)); all other previously verified engine artefacts were reused unchanged. The 0.5.61 candidate does not rebuild GZDoom or any other engine.
- Device status: GZDoom is user-confirmed working; DOOM 3 BFG is still pending because its latest log ends after successful native-thread creation, before confirmed renderer/menu startup.

## 2026-12-16 — GZDoom ARM64 runtime rebuilt and published

- Isolated native run `49753493713` selected GZDoom only. Its full source checkout, Git LFS materialization, pre-build regression suite, Android NDK setup, native compilation and runtime packaging all completed successfully.
- The runtime verifier confirmed the unique `libGZDM.so` filename/SONAME and engine-specific dependency names, and confirmed that no upstream `org.libsdl.app2012` class-name references remain in the native libraries.
- The verified tarball is 8,270,878 bytes. The separately run Release publisher validated the archive and SHA-256, published `oagin-engine-gzdoom-49753493713`, and removed the temporary runner-workspace copy.
- GitHub Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-gzdoom-49753493713
- Updated `.oagin-engine-artifact-runs.json` to GZDoom run `49753493713` (revision 31) and changed the build marker to `engine=package` (revision 28). The package workflow is therefore allowed to restore all twelve verified engine releases and assemble the 0.5.60 APK without invoking any native engine compiler.
- APK assembly/verification and the HONOR CRT-NX1 physical-device launch test are not yet confirmed.

## 2026-12-16 — Release hand-off regression and package-token alignment

- The first runner-workspace Release hand-off commit stopped before native compilation because the BFG project test still expected Release publishing inside the build job and incorrectly rejected any Actions artifact use across the whole workflow. The APK job's separate short-lived upload remains allowed; the no-quota requirement applies only to native runtime hand-off.
- Updated both the general packaging test and the older BFG build contract to scope the no-artifact quota rule to the engine build and native Release publisher jobs.
- Python regression run `49752806050` passed: 382 tests, 2 skipped.
- Updated the package workflow to use `OAGIN_RELEASE_TOKEN` (falling back to `GITHUB_TOKEN`) for artifact-manifest validation, engine Release downloads and APK Release publication. The token must have repository Contents: write and Actions: read permissions if the default workflow token is blocked by repository/organization policy.
- Bumped the isolated engine marker to revision 27 with `engine=gzdoom`; only GZDoom is selected for the next native build. No other engine is rebuilt.

## 2026-12-16 — GZDoom ARM64 build succeeded; Release publication denied

- GZDoom-only run `49748572415`: Android NDK setup succeeded, `Build exactly one native engine` succeeded in 6m13s, and `Pack verified native runtime for durable Release storage` succeeded.
- The only failed step was `Publish independently verifiable native engine Release asset`: GitHub Releases API returned HTTP 403 `Resource not accessible by integration` while creating tag `oagin-engine-gzdoom-49748572415`. The tag and Release were not created, so the APK workflow correctly did not consume this build.
- The build job had completed and produced the checksummed runtime archive, but the prior workflow did not upload that archive as an Actions artifact before the Release call.
- Reworked the pipeline: the native build job persists its tarball and SHA-256 in a run-specific directory under the self-hosted runner's durable `RUNNER_WORKSPACE`; a separate Release job on that same runner verifies and publishes it. Successful publishing removes the retained archive; failed publishing preserves it for a Release-job-only retry. No GitHub Actions artifact storage quota is used.
- The publisher accepts an optional `OAGIN_RELEASE_TOKEN` repository secret and falls back to `GITHUB_TOKEN`. If GitHub's repository/organization Actions policy denies write access to `GITHUB_TOKEN`, configure that secret with Contents: write. The build job only needs Contents: read; the separate publisher job needs Contents: write.

## 2026-12-16 — serialized engine-artifact to APK hand-off

- The package workflow now reads `.oagin-build-engine-matrix` from the exact event commit and refuses to start APK assembly while the marker selects an isolated native engine.
- After the selected engine publishes a checksummed Release asset and its run ID is added to `.oagin-engine-artifact-runs.json`, the hand-off commit changes the marker to `engine=package`.
- The isolated workflow recognizes `engine=package` as an empty build matrix; it does not compile any engine. The package workflow then validates all twelve successful per-engine jobs and assembles the APK.
- This prevents a stale prior GZDoom Release from being packaged while its replacement is still compiling, and preserves per-engine build isolation.

## 2026-12-16 — SDL2_OpenTouch app2012 JNI macro correction

- The isolated GZDoom retry reached the native-source preflight, then correctly failed before NDK compilation because two imported SDL2_OpenTouch files still contained the legacy `org_libsdl_app2012` macro branch.
- The upstream `SDL_android.c` and `hid.cpp` files use conditional `SDL_JAVA_PREFIX` definitions: `org_libsdl_app2012` under `OPENTOUCH_SDL_EXTRA`, and `org_libsdl_app` otherwise.
- The previous relocator required a word boundary immediately after `org_libsdl_app`, so it updated the default macro but skipped the `app2012` variant. The relocator now replaces the common macro prefix while preserving the package suffix (`2012`), and its leftover audit also checks underscore-form macro identifiers.
- Added a regression fixture with both conditional macro variants; the test asserts the two corresponding `com_oagin_gzdoom_sdl*` prefixes and rejects any old prefix.
- This is a source-relocation correction. No engine has been rebuilt in this attempt; the next workflow remains restricted to GZDoom.

## 2026-12-16 — GZDoom native source synchronization correction

- The 0.5.60 package workflow restored the immutable GZDoom run #49090849350 artefact and the native verifier found `org/libsdl/app2012` inside `libGZDM.so`; APK assembly was therefore correctly blocked.
- Root cause: `import_gzdoom_runtime.sh` relocated the copied JNI tree under `gzdoom-runtime/src/main/jni`, but `build_gzdoom_native.sh` invoked upstream `third_party/GZDoom-Android-2026/build_native.sh` without feeding that relocated tree into its `doom/src/main/jni` input.
- The native builder now uses the exact relocated JNI source tree for the compiler invocation, preserves the NDK r27 16 KB `Application.mk` setting and restores the original third-party source checkout on exit.
- Only GZDoom is selected for an isolated rebuild; all other engine releases are retained unchanged. The next package-only workflow will use the new GZDoom run ID after it succeeds.

## 2026-12-16 — BFG VFS-key and GZDoom SDL reference correction (0.5.60)

- The 0.5.59-debug device log shows 394 files / 8,107,693,409 bytes staged successfully, followed by `BFG resource path contains an unsafe component` before BFG Activity hand-off. The rejected values are internal `.resources` table keys, not output paths.
- The pinned BFG reader stores resource names as VFS keys, converts backslashes to slashes and lowercases them. OAgin does not extract these keys to disk; the BFG file-system entry point blocks unsafe file read requests, and OAgin separately confines physical `base/` files and rejects symlinks.
- Removed OS-path validation from internal BFG table keys while retaining index/table bounds, payload bounds and physical base-tree symlink/confinement checks. Added tests for traversal-looking, absolute-looking, empty, non-UTF-8, duplicate and case-fold-equivalent VFS keys.
- The 0.5.59 GZDoom device launch reaches `ENGINE_ACTIVITY_HANDOFF`, but Android displays `Didn't find class org.libsdl.app2012.SDLActivity`. The previous DEX verifier checked class/type descriptors but not reflective class-name strings. It now scans every DEX `string_id` and the existing GZDoom ARM64 shared libraries for stale dotted/slashed upstream SDL references.
- Bumped the app to versionCode 68 / versionName 0.5.60. The package-only workflow restores existing engine releases; no native engine is rebuilt. The new APK must pass the full Python, DEX, native-inventory, checksum and 16 KB gates before device retest.


## 2026-12-16 — BFG resource-table validation compatibility fix (0.5.59)

- Historical 0.5.58-debug device log: the successful 394-file / 8,107,693,409-byte import was followed by the now-fixed duplicate-key false positive before Activity hand-off.
- Reviewed the pinned RBDoom3BFG source at commit `413a7b318078286ce5c4f2c4c1923491586999c1`. Its `idResourceContainer::Init` lowercases resource names and leaves the duplicate-search loop commented out; duplicate canonical keys are therefore accepted by the engine's index loader.
- Updated the Java inspector and Python developer validator to preserve that behavior. They still reject unsafe path components and malformed or out-of-range resource records. Added metadata-only regression tests for exact duplicate names and case-fold-equivalent names, plus a source-contract check.
- Bumped the app to versionCode 67 / versionName 0.5.59. The push-triggered package workflow must restore and verify BFG #130 and Quake 4 #120 without rebuilding either engine; APK/DEX checks and device confirmation remain pending.

## 2026-12-15 — BFG launch and diagnostics integration (0.5.58 source)

- Added `doom3bfg` to `GameCatalog` and `EngineRegistry`, initialized its adapter in `MainActivity`, added the profile-card Play action and routed direct launches to `launchDoom3BfgProfile`.
- The launcher requires a single unambiguous `_common.resources` installation, rejects enabled external mods, and stages every regular file beneath that installation's `base/` into profile-private `game-incoming/base/`. Filesystem destination traversal and case-collision checks remain active; duplicate keys inside a BFG `.resources` table are not rejected by the resource inspector because the pinned engine accepts them. The staged resource containers are re-validated by `Doom3BfgLaunchPlan` before the isolated Activity is opened.
- `Doom3BfgActivity` explicitly selects `fs_game base`, records startup/surface/thread milestones, and monitors the `stdout.txt`/`stderr.txt` files created by the pinned Q3E JNI bridge. The monitor runs on a dedicated `HandlerThread` and appends native lines to the shared OAgin log or its private fallback.
- Corrected the `commercialGameDataBundled` gate: false is required; true is a blocker. This allows user-provided retail data while ensuring that no commercial game data is shipped in the APK.
- The package-only workflow restores BFG #130 and Quake 4 #120, checks the independent native hashes/ELF inventory, promotes the BFG host/source manifest, then compiles and verifies the combined APK/DEX and 16 KB ZIP alignment. It does not invoke either native engine builder.
- The uploaded 0.5.57 log proves import, Activity, JNI callback registration, `init(ready=true)` and native thread creation, but has no engine output after thread startup. This change closes that logging gap; actual GLES context creation and gameplay still require a new device run.
- Added regression checks for private full-data staging, native stdout/stderr capture, manifest-promotion order and the unchanged immutable native build IDs.

## 2026-12-15 package-only run #589 — BFG host attestation correction

- Package workflow [#589 / 49651494211](https://github.com/Lacee5210/OAgin/actions/runs/49651494211) passed source checkout, Python/shell syntax checks, the 377-test regression gate (2 skipped), Android SDK/NDK setup, restoration of Xash3D and all twelve independently built engine Releases, and package scratch cleanup.
- The complete 13/13 ARM64 runtime matrix passed, including DOOM 3 BFG's 3 native libraries. The workflow unified the shared C++ runtime, verified the BFG AArch64/ELF64/dependency/JNI-export/16 KB contract and attested all native SHA-256 inventories. No engine was rebuilt.
- The package stopped before Gradle because the BFG host attestation script expected `public void init(int bufferBytes)`, while the actual callback is `public synchronized void init(int bufferBytes)`. This was a false-negative source-contract check, not a Java compile or native-engine failure.
- Corrected the attestation marker and added a regression assertion for the synchronized callback signature. The package-only retry [#592 / 49653673251](https://github.com/Lacee5210/OAgin/actions/runs/49653673251) is queued; its APK/DEX/16 KB verification and publication remain pending.
- Quake 4 remains pinned to #120 / 49219816681 and BFG to #130 / 49367346653. Neither native engine builder is part of the package workflow.

## 2026-12-15 package-only run #593 — missing BFG status import

- Package workflow [#593 / 49653789481](https://github.com/Lacee5210/OAgin/actions/runs/49653789481) passed source checkout, regression tests, SDK/NDK preparation, restoration of all twelve independently built runtime Releases, complete 13/13 ARM64 native matrix verification, all native SHA-256 attestations, GZDoom support-asset verification and BFG host manifest promotion.
- Gradle then reached `:app:compileDebugJavaWithJavac` and failed with two `cannot find symbol` errors in `MainActivity.java` at the two `Doom3BfgRuntimeStatus` usages. The class existed in `app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeStatus.java`; the launcher had imported `Doom3BfgRuntimeAdapter` but omitted the adjacent status-class import.
- Added `import com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeStatus;` and regression assertions requiring that import alongside both launcher status references. This is a Java host compile correction only.
- Python regression run [#734 / 49657799163](https://github.com/Lacee5210/OAgin/actions/runs/49657799163) passed 377 tests (2 skipped) and shell syntax validation after the import fix.
- The APK verifier and all Release publication steps were skipped on #593. Corrected source and regression tests were included in package workflow [#597 / 49657944026](https://github.com/Lacee5210/OAgin/actions/runs/49657944026); its artifact-selection step is running. APK/DEX/16 KB verification and publication remain pending. BFG #130 and Quake 4 #120 remain immutable inputs; neither native engine is to be rebuilt.

## Verified isolated engine artefacts

- **Quake 4 — PASS:** isolated ARM64 build #120, workflow https://github.com/Lacee5210/OAgin/actions/runs/49219816681; immutable engine Release https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681. Seven native libraries are restored into the combined APK from that artefact. The SDL3 Android host, isolated process and launch adapter remain intact. The user has reported successful launch on the target device. The run ID and Quake 4 toolchain are unchanged by this integration; no new Quake 4 compilation is part of the BFG work.
- **DOOM 3 BFG — PASS:** isolated main-branch ARM64 build #130 (https://github.com/Lacee5210/OAgin/actions/runs/49367346653) completed native compilation, ELF/dependency/JNI-export/16 KB checks and license-complete archive packaging. Immutable engine Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653. Assets: `libRBDoom3BFG.so`, `libq3eloader.so`, `libc++_shared.so`, manifest, upstream legal notices and SHA-256 sidecar. The archive is approximately 34.3 MB; GitHub records SHA-256 `a1c36b44db0a73f4b708405bcf1c864d2edd16368baf2777efc8131ab3ec041e`.
- **BFG package input:** `.oagin-engine-artifact-runs.json` now pins `doom3bfg=49367346653` (#130). Quake 4 remains pinned to `quake4=49219816681` (#120); package assembly restores both immutable Releases and does not compile either engine.
- **BFG source integration — present on `main`:** `doom3bfg-runtime`, the OAgin-namespaced Q3E Activity/JNI host, launcher registry/catalog wiring, complete BFG `base/` staging, resource inspection, touch controls and native-output diagnostics are connected in source. The package-only workflow promotes host-readiness fields only after restoring and re-verifying the immutable native bundle; `androidDeviceSmokeTested` deliberately remains false.
- Package-time attestation is required before the source manifest can pass the launch gate. Source integration is not proof of a successful combined APK, GLES initialization or gameplay on the target device.

## Combined APK snapshot

- **Previously successful package workflow:** https://github.com/Lacee5210/OAgin/actions/runs/49295336755.
- **Previously published candidate:** https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.51-49295336755.
- That snapshot contained 57 declared ARM64 native libraries across 13 runtime bundles, passed native hash and 16 KB alignment checks, and recorded 357 Python regressions passed with 2 skipped. It predates the latest BFG Activity/JNI source integration and must not be treated as validation of the current branch head.
- Main package-selector run #445 (https://github.com/Lacee5210/OAgin/actions/runs/49367290809) ran before the BFG #130 run ID was added and skipped APK assembly.
- Package run #447 (https://github.com/Lacee5210/OAgin/actions/runs/49376352144) successfully validated the 12 artifact run IDs but then failed its clean-source Python regression gate: 367 tests passed, 1 failed, 2 skipped. The sole failure was a stale `assertIsNone(doom3bfg)` in `tests/test_doom3bfg_packaging.py`; the manifest correctly contained BFG #130. SDK/NDK setup, artifact downloads, Gradle/DEX and APK assembly were therefore skipped.
- Package run #448 (https://github.com/Lacee5210/OAgin/actions/runs/49377363052) cleared that regression gate, SDK/NDK setup, restoration of all 12 runtimes, the 13-engine native verification matrix, SHA-256 attestation and GZDoom asset checks. It then failed compiling `:doom3bfg-runtime:compileDebugJavaWithJavac` (26 compiler diagnostics from five root issues: wrong keycode package import, missing BFG Activity import, wrong InputMethodManager package, wrong audio-session constant owner, and missing mouse-button state in the input sink). APK verification and Release publication were skipped.
- Package run #449 (https://github.com/Lacee5210/OAgin/actions/runs/49379628231) passed the source regression suite, SDK/NDK setup, all 12 artifact restores, the 13-engine ARM64 matrix, SHA-256 attestation and GZDoom asset verification. Gradle then failed at `:app:compressDebugAssets` because the runner filesystem ran out of space: 9.9 GiB free at start, 70 MiB at end, 98% used. This is a packaging-host capacity issue, not an engine build failure.
- Corrected the #447 stale test assertion and the #448 BFG Java-host compile issues; the #449 regression gate and native restore/matrix stages passed. Added an allowlist-only package scratch cleanup with a 4 GiB floor and disabled Gradle task-output caching for asset compression. Only a package-only retry is required; neither engine needs rebuilding.
- Python regression run #475 (https://github.com/Lacee5210/OAgin/actions/runs/49367273616) passed all 368 tests, including the new check that isolated engine publication does not depend on Actions artifact storage. Shell syntax validation also passed.
- **The package workflow restores independently built per-engine Release assets. It does not invoke native engine compilers during packaging.**

## Latest regression-gate correction

Workflow https://github.com/Lacee5210/OAgin/actions/runs/49337057762 stopped during the clean-source Python regression gate, before SDK installation, artifact restore, Gradle assembly or APK publication. It reported five test failures, all in newly copied BFG checks: the NDK llvm-readelf resolver file was missing from the combined branch, the Gradle DSL assertion used the wrong escaping, and the test expected an obsolete --make-latest false CLI spelling. The executable helper and corrected tests have since been committed to the integration branch. A fresh workflow run is required before this status can be changed to PASS.

## BFG launch status

The `main` source now includes a BFG launcher entry and the full launch path: one unambiguous BFG installation is selected, the complete `base/` tree is staged into the profile-private `game-incoming/` directory, the resource-container inspector validates it, and `Doom3BfgActivity` starts the isolated ARM64 host with `fs_game base`. Runtime readiness remains fail-closed until package-time manifest promotion, final DEX verification and the package checks pass.

The uploaded 0.5.57 log confirms that the 394-file import, Activity creation, JNI callback registration, native initialization (`ready=true`) and native-thread creation completed. It did not capture later engine output in `oagin.log`. The Q3E bridge redirects native output into `stdout.txt` and `stderr.txt` under the BFG `base/` working directory. `BfgDiagnostics.NativeOutputMonitor` now tails those files from the isolated `:doom3bfg` process and appends their lines to `OAgin/Logs/oagin.log` (with the app-private fallback). This closes the missing-diagnostics gap; it does not yet prove the renderer or game loop starts.

A status-gate polarity error was also corrected: `commercialGameDataBundled=false` is the required safe state, while `true` is a blocker. The launch command now explicitly sets `fs_game base`. The next device log must confirm engine startup messages, GLES context creation and entry into the game loop before BFG can be called playable.

No commercial Quake 4 or DOOM 3 BFG game data is included. Users must supply data from installations they are legally entitled to use. The BFG source import retains the upstream LICENSE.md, LICENSE_EXCEPTIONS.md and README.md notices in the runtime assets and records their SHA-256 values; the full vendored-dependency license audit remains a separate release gate.

---

# OAgin 0.5.50 — Quake 4 renderer extraction correction

## Device failure diagnosis

- The OAgin 0.5.49 test candidate passed the combined package workflow [49231640207](https://github.com/Lacee5210/OAgin/actions/runs/49231640207), including all 55 native-library hashes and the Quake 4 DEX/ELF checks.
- The device log shows that game archives were staged and the Quake 4 file system initialized, but openQ4 could not `dlopen()` `librenderer-gles_arm64.so` from `/data/app/.../lib/arm64`.
- The Quake 4 host sets `OPENQ4_NATIVE_LIBS` to `ApplicationInfo.nativeLibraryDir`; openQ4 dynamically loads the renderer and SP/MP game modules from this directory.
- The candidate used `useLegacyPackaging = false`. APK inspection proved that the native libraries were present in the APK, but did not prove that Android had extracted ordinary files into the directory required by `dlopen()`. The previous runtime preflight also accepted an APK-ZIP fallback when extracted files were absent.

## 0.5.50 correction

- Set `useLegacyPackaging = true` in the app packaging configuration and the Quake 4 runtime module. This makes the Android installer extract native libraries to `nativeLibraryDir`.
- Changed the Quake 4 preflight to require each of the seven native libraries to exist in `nativeLibraryDir` and match its attested ELF/architecture/SHA-256 checks; an APK-only entry no longer passes the launch gate.
- Strengthened `scripts/verify_oagin_arm64_apk.py` to require all seven Quake 4 native libraries to use ZIP deflate compression, so a future packaging regression fails CI before publication.
- Bumped the application to versionCode 58 / versionName 0.5.50 and added targeted regression assertions.
- **Native build policy:** package-only correction. Reuse Quake 4 isolated ARM64 build run [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681) plus the eleven previously verified engine artifacts. Do not rebuild any engine.

## Validation status

- The combined 0.5.50 package workflow [49241306912](https://github.com/Lacee5210/OAgin/actions/runs/49241306912) completed successfully. It restored the eleven existing isolated engine artifacts, verified the twelve-runtime package matrix and assembled the test APK without rebuilding Quake 4 or any other engine.
- The Python regression workflow [49241313991](https://github.com/Lacee5210/OAgin/actions/runs/49241313991) passed 340 tests (338 passed, 2 skipped); the Quake 4 native-library extraction regression and shell syntax checks passed.
- The APK verifier confirmed 55 declared ARM64 native libraries, SHA-256 provenance, the compressed Quake 4 renderer entry and 16 KB APK ZIP alignment. The 0.5.50 test candidate and SHA-256 sidecar were published in [release oagin-apk-rc-0.5.49-49241306912](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.49-49241306912).
- The user subsequently reported that Quake 4 launches successfully on the target device. This is a user-reported smoke test; the CI pipeline itself does not emulate device gameplay.

---

## DOOM 3 BFG Edition — isolated ARM64 native bundle #125 — SUCCESS

- Successful isolated build: workflow [49277208672](https://github.com/Lacee5210/OAgin/actions/runs/49277208672), pinned upstream `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1` (RBDoom3BFG 1.4.0).
- The build selected only DOOM 3 BFG, NDK `28.2.13676358`, Android API 29 and ABI `arm64-v8a`. The two previous failures in source patching/OpenAL linking and the later verifier/export issues were corrected before #125.
- Exact native inventory: `libRBDoom3BFG.so`, `libq3eloader.so`, `libc++_shared.so`. The final verifier passed ELF64/AArch64, dependency closure, required defined `.dynsym` exports (`GetIDTechAPI`, `SDL_Android_GetAPI`, JNI loader entry points) and 16 KB PT_LOAD alignment.
- The immutable engine bundle and SHA-256 sidecar were published in [oagin-engine-doom3bfg-49277208672](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49277208672).
- Historical note for the earlier 0.5.51 snapshot: BFG was not yet registered or connected to the Play path at that point. This limitation is superseded by the 0.5.58 source integration recorded above; final package verification and physical-device gameplay validation are still separate gates.
- Combined package: the earlier 0.5.51 snapshot restored #120 and #125 artefacts and passed the 13-runtime ARM64 package verification. It predates the latest BFG Activity/JNI source changes; see the current validation gate above.




## Outlast shared game-data folder — 2026-12-17

- Added `Games/Outlast/` to the public shared-storage layout, with `Engine/`, `OLGame/`, `Binaries/Linux/` and optional `OLGame/CookedLinuxDLC/` directories.
- The Outlast Core Store success callback now repairs/creates the shared folder immediately if Android all-files access is granted and logs the exact destination. Without that permission it reports that Android Settings access or the existing SAF import flow is required; it does not attempt to bypass Android storage controls.
- The Game Library, Settings, shared-storage README and runtime guide now show the exact destination and Linux x86-64 folder layout.
- Updated shared-storage regression tests for the Outlast tree, Core-install hook and OAgin 0.5.72 APK source version.
- No native engine was rebuilt and no Core archive was modified.


## Outlast Game Library visibility — 2026-12-17

- Game Library renders a separate Outlast Engine Core card when the active Core installation is present, including build number and release tag.
- The card clearly distinguishes installed runtime from user-imported game data and does not fabricate a data match, mark the game ready, or bypass the existing runtime/security launch gate.
- The card links to the existing Outlast game-details view and uses the cached runtime-status inspection rather than hashing native libraries on the UI thread.
- Added regression coverage for Core visibility with missing game data.
- No native engine was rebuilt; this is an APK Java/UI-only change.


### Regression expectation update — 2026-12-17

The full Python regression run for the shared-folder and installed-Core visibility changes completed 470 tests; all Outlast and shared-storage tests passed. One pre-existing Quake 4 release test still asserted the former OAgin versionCode 79 / versionName 0.5.71. Updated that expectation to the current source versionCode 80 / versionName 0.5.72. No Quake 4 or Outlast native library was rebuilt by this test-only correction.
