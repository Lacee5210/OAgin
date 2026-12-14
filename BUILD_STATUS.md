# OAgin 0.5.51 — Quake 4 + DOOM 3 BFG ARM64 native preview

> **Version:** versionCode 59 / versionName 0.5.51.  
> **Branch:** `integrate/doom3bfg-rbdoom-arm64-q4`.  
> **Release type:** prerelease/test candidate; it does not replace stable OAgin 0.5.48.  
> **Package goal:** one ARM64 APK containing all 13 verified native runtime bundles, including Quake 4 and DOOM 3 BFG. No engine is recompiled in this packaging run.

## Existing isolated engine artifacts

- **Quake 4 — PASS:** isolated build #120, workflow [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681); independent Release [oagin-engine-quake4-49219816681](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681). The existing Q4 Activity, SDL3 namespace, data staging and `:quake4` process remain unchanged. The user has reported successful device launch.
- **DOOM 3 BFG — PASS (native only):** isolated build #125, workflow [49277208672](https://github.com/Lacee5210/OAgin/actions/runs/49277208672); independent Release [oagin-engine-doom3bfg-49277208672](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49277208672). Its three native libraries passed ELF64/AArch64, dependency closure, defined dynamic export and 16 KB PT_LOAD checks.

## APK packaging

- The verified package workflow restores the Quake 4 #120 and BFG #125 Release assets by run ID. It does not invoke either engine's native build script.
- The package matrix covers 13 native runtime bundles (the existing 11, Quake 4 and DOOM 3 BFG; Xash3D remains restored from its retained legacy bundle).
- The BFG module is packaged as a **native-only preview**. Its Q3E Android Activity/JNI host, touch controls, game-data installer and launcher adapter are not integrated; BFG is not shown as playable.
- The APK must pass native SHA-256 attestation, the 13-bundle ELF/dependency/16 KB matrix, Gradle tests, Q4 DEX checks, BFG native inventory checks and APK ZIP alignment before it can be published as a prerelease.

**Current package status:** package workflow has been configured; final APK build, checksum and Release publication are not yet confirmed.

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
- BFG is not yet a playable launcher entry. The Q3E Java Activity/JNI namespace relocation, OAgin-owned host, game-data staging and device testing remain pending. The app deliberately packages its native libraries only and keeps BFG out of `EngineRegistry`.
- Combined package: the 0.5.51 workflow restores #120 Quake 4 and #125 BFG artifacts without recompiling either; a 13-runtime matrix verifies all native payloads. APK publication remains pending until the workflow completes.
- Original DOOM 3 / Resurrection of Evil remains on `:dhewm3-runtime`; it is not rebuilt or replaced by BFG.

## Quake 4 isolated ARM64 build attempt #120 — SUCCESS

- Successful isolated build workflow: [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681), source commit `77ff1d3057cde397b3b79aa1f7daba263c2161c2` (revision 20).
- The selector chose only `Build quake4 (ARM64)`; all other engine jobs were excluded. The build job completed successfully on the self-hosted Linux x64 runner.
- Toolchain: Android NDK `30.0.16248370`, ABI `arm64-v8a`, upstream openQ4 v0.15.0 pinned at `0fc858e6e7ea771859c122249a255a402f9c6363`. The builder verified the complete, non-shallow upstream history (2,636 commits).
- Pre-build regression gate: 336 tests passed, 2 skipped. The source checkout, Git LFS materialization, host dependencies, JDK 21, CMake/Meson and NDK setup all completed successfully.
- Meson/Ninja completed the native build (1,295 build actions). The final independent verifier passed the exact seven-library inventory, ELF64/AArch64 architecture, SONAMEs, DT_NEEDED dependency closure, SDL_main and 16 KB PT_LOAD alignment:
  - `libOQ4Cxx.so`
  - `libSDL3.so`
  - `libquake4.so`
  - `librenderer-gles_arm64.so`
  - `libgame-sp_arm64.so`
  - `libgame-mp_arm64.so`
  - `libOQ4OpenAL.so`
- The builder reported: `PASS: Quake 4 openQ4 v0.15.0 built and verified independently; other OAgin engines were not modified.`
- Published engine Release: [oagin-engine-quake4-49219816681](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681). It contains `OAgin-ARM64-quake4-49219816681.tar.gz` (769,058,152 bytes) and its `.sha256` sidecar.
- The combined APK job was intentionally skipped because this workflow was requested for one engine only. OAgin 0.5.49 APK assembly, final 12-runtime package verification and physical-device Quake 4 startup/gameplay remain pending.
- The isolated engine run ID is recorded in `.oagin-engine-artifact-runs.json` for the separate verified-APK packaging workflow.

---

## Quake 4 isolated ARM64 build attempt #119 — stale source run and corrected retry

- The PR regression workflow [49219503081](https://github.com/Lacee5210/OAgin/actions/runs/49219503081) checked source commit `45452daab85b96d75e37937ade84d822ca97b50e` and failed the complete Python suite at `test_quake4_retail_data_contract_requires_all_22_packages_and_no_external_mods`. The failing assertion required the exact literal `pak023..pak025/q4cmp/zpak files are optional`; the previous edit had replaced that phrase. The suite reported 336 tests with one failure and two skips.
- The push workflow [49219497419](https://github.com/Lacee5210/OAgin/actions/runs/49219497419) also uses that pre-correction commit. Its selector chose only `Build quake4 (ARM64)`; it subsequently entered Git LFS materialization. It is a stale attempt and cannot validate the source correction or count as a successful native build.
- Corrected `app/src/main/java/com/oagin/app/MainActivity.java` in commit `215a432ce73d5befcbd676f8377c6189e44231bb`: the comment now retains the exact optional-package contract phrase and separately states that discovered localization zpak files are retained. The change is comment-only; game-data discovery and staging behavior did not change.
- Updated the build marker to revision 20 in commit `77ff1d3057cde397b3b79aa1f7daba263c2161c2`. Corrected push workflow [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681) and PR regression workflow [49219818965](https://github.com/Lacee5210/OAgin/actions/runs/49219818965) were created for that commit. At the latest check, the push run was pending behind the stale run and the PR check was queued.
- Current verified status: source correction committed; fresh full regression result pending; NDK/Meson native compilation has not started; seven-library verification, engine Release asset, combined APK and device validation remain pending.

---


## Quake 4 isolated ARM64 build attempt #118 — regression gate correction

- Previous run: [49175563890](https://github.com/Lacee5210/OAgin/actions/runs/49175563890), source commit `f13133694586d2165cfca37250d3054c78b38f5b`.
- The build matrix selected only `Build quake4 (ARM64)`, but native compilation did not start because the complete Python regression suite failed one source-contract assertion.
- Failing test: `test_quake4_retail_data_contract_requires_all_22_packages_and_no_external_mods`. It expected the MainActivity source comment to mention optional localization zpak files. The implementation already treated the optional `pak023..pak025/q4cmp/zpak` archives as non-mandatory, but the comment did not use the test's explicit wording.
- Correction: clarified the existing comment to state that `pak023..pak025`, `q4cmp` and localization `zpak` files are optional. No game-data acceptance or launch behavior changed.
- Next: rerun the complete regression gate and then the Quake 4 ARM64 build only. A passing test run is not a successful native build; Meson/Ninja compilation, library verification and Release publication remain separate gates.

---

# OAgin 0.5.49 — Quake 4 / openQ4 Android integration (validation pending)

## Quake 4 isolated ARM64 build attempt #117 — diagnosed

- Failed workflow: [49166633204](https://github.com/Lacee5210/OAgin/actions/runs/49166633204), source commit `ef008beb01d33c8ea50a353a40726702b962de40`.
- The isolated `Build quake4 (ARM64)` job passed checkout, Git LFS materialization, host/toolchain setup and all pre-build regression tests. Meson identified the target as `aarch64` with Android NDK `30.0.16248370`.
- The job stopped during Meson configuration, before any Quake 4 C/C++ target compilation. The pinned upstream `tools/build/openq4_version.py` stable-track generator requires complete Git history to generate savegame build numbers. The OAgin builder had fetched the pinned commit with `git fetch --depth 1`, leaving the upstream checkout shallow.
- Correction: `scripts/build_quake4_android_arm64.sh` now fetches complete upstream branch/tag history, expands an existing shallow cache with `git fetch --unshallow`, verifies the pinned commit, and rejects shallow/incomplete history before running Meson.
- Additional pre-build hardening: corrected the Quake 4 native verifier's OpenAL dependency error collector and extended regression coverage for full-history preparation and dependency error reporting. The retail-profile regression test now initializes its Activity source before assertions.
- Rerun: pending. Only the Quake 4 isolated motor job will be started; no other engine will be rebuilt. The combined APK and the 0.5.49 release remain blocked until the Q4 artifact, 12-engine matrix and package checks succeed.

---


> Development branch: integrate/quake4-openq4-0.15.0. The published release remains OAgin 0.5.48. This branch adds a dedicated Quake 4 Android runtime adapter, private retail-data staging, separate SP/MP launch actions, an isolated NDK r30 ARM64 build, and the SDL3 Java/JNI namespace relocation required to coexist with the existing SDL2 engine packages.

- App package target: 0.5.49 / versionCode 57.
- Upstream: themuffinator/openQ4 v0.15.0, pinned commit 0fc858e6e7ea771859c122249a255a402f9c6363.
- Native build: separate NDK 30.0.16248370 ARM64 job. The Quake 4 C++ runtime is renamed to libOQ4Cxx.so and isolated in the :quake4 Android process; the existing eleven verified engine artifacts are reused unchanged.
- Game data: upstream-required retail pak001.pk4 through pak022.pk4 are staged privately; optional q4base media PK4s (including q4cmp and zpak language packs) are retained, while obsolete game-code PK4s are ignored. Commercial retail data is not bundled.
- Runtime verification: seven-library inventory, SDL3 namespace/source hashes, complete redistributable overlay checksums, ELF dependency closure and 16 KB PT_LOAD alignment.
- External mods remain disabled. Multiplayer, renderer, audio, touch controls and gameplay require physical-device validation.
- Status: implementation and CI wiring are in progress. No Quake 4 native build, combined APK build or 0.5.49 release is claimed complete yet. The 0.5.48 APK remains the latest published package.
- Full plan and release gates: [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md) and [docs/VALIDATION_0.5.49.md](docs/VALIDATION_0.5.49.md).

---

# OAgin 0.5.48 — SDL 16:9 no-stretch viewport

> The user's 1536x695 landscape screenshots showed Jedi Outcast, Jedi Academy and OpenArena content filling a roughly 2.21:1 SurfaceView. OpenJK and ioquake3 inherited that full-width ratio from their SDL SurfaceView. The new shared OaginGameViewport keeps the Android window full-screen but constrains the SDL layout (SurfaceView + touch HUD) to a centered 16:9 contain rectangle, with black bars instead of image stretching.

- App package target: 0.5.48 / versionCode 56.
- Scope: Java/UI and clean-source integration only. No C/C++, native library, SONAME, engine manifest or native checksum changes.
- Affected launches: Jedi Outcast SP, Jedi Academy SP, Jedi Academy MP and OpenArena (ioquake3).
- Unaffected runtime profiles keep their current full-size SDL view.
- Clean-source coverage: OpenJK bootstrap reapplies the viewport patch after the pinned SDL import; ioquake3 preparation reapplies it after SDL Java relocation.
- Native build policy: reuse all eleven currently verified ARM64 engine artefacts; do not rebuild any engine for this task.
- Python regression workflow [49148484999](https://github.com/Lacee5210/OAgin/actions/runs/49148484999): **325 tests passed, 2 skipped**; Bash syntax checks passed.
- Combined package workflow [49148484969](https://github.com/Lacee5210/OAgin/actions/runs/49148484969): **success**. Gradle `:app:testDebugUnitTest` and `:app:assembleDebug` passed, the 11/11 runtime matrix and all native SHA-256 provenance checks passed, and both native ELF and APK ZIP 16 KB alignment checks passed.
- No native engine was rebuilt. The packaging workflow restored all eleven existing verified ARM64 runtime artefacts.
- OAgin 0.5.48 APK: [published GitHub Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.48), versionCode 56. APK size **483,630,997 bytes**; SHA-256 `589e4f538117f1164f972cd378876457312550ff2670e9a1b861bb286394aaaa`.
- Physical-device rendering: pending. CI verified geometry, compilation and APK packaging, but the new APK still needs screenshot confirmation on the target device.

---

# OAgin 0.5.47 — OpenJK HID JNI startup correction

> The user's 2026-12-13 device log identifies the first failing call: HIDDeviceManager.HIDDeviceRegisterCallback() throws UnsatisfiedLinkError in the isolated OpenJK process. Source comparison confirms that Java SDL classes are relocated to com.oagin.openjk.sdl, while the hidapi JNI export macro in SDL2/src/hidapi/android/hid.cpp retained org_libsdl_app. The 0.5.47 correction applies the package rewrite to both SDL JNI source files and adds regression tests for the core and HID callback namespaces.

- App package target: 0.5.47 / versionCode 55.
- Native build scope: rebuild OpenJK ARM64 only, because the failing JNI symbol is compiled into the OpenJK/SDL native library. Retain the other ten engines' verified ARM64 artifacts.
- Build sequence: run the isolated Build openjk (ARM64) job, validate the native library inventory and 16 KB alignment, then package the APK using the new OpenJK artifact plus the ten unchanged engine artifacts.
- OpenJK ARM64 isolated build: PASS in workflow [49140667702](https://github.com/Lacee5210/OAgin/actions/runs/49140667702). Both SDL2 JNI source patches were applied, CMake graph verification passed, all thirteen native libraries passed ELF64/AArch64 and 16 KB PT_LOAD checks, the DT_NEEDED closure and provenance manifest passed, and the engine archive was uploaded to [its dedicated Release](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-49140667702).
- Package manifest: OpenJK references run 49140667702; the ten other engine artifact run IDs are unchanged.
- OAgin 0.5.47 APK: [published GitHub Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.47), package versionCode 55. APK size 483,630,997 bytes; SHA-256 `026309a57c596c52b83eaa7d1539fabc576ab5d5860f77ed7afb7f941c4e8deb`.
- Combined package workflow [49141823570](https://github.com/Lacee5210/OAgin/actions/runs/49141823570) completed successfully. It restored the eleven independent native runtimes without recompiling the other ten engines, verified all 48 ARM64 libraries and their SHA-256 provenance, confirmed 16 KB alignment, and verified the two relocated HID JNI exports in packaged `libOJK2.so`.
- Physical-device test: pending. The native entry points are now present in the APK, but launch to the Jedi game menu/gameplay still needs on-device confirmation.
- First isolated attempt (workflow 49139581663) stopped before compilation due to six unrelated source-archive SHA-256 mismatches. The workflow now explicitly fetches, materializes and fsck-verifies Git LFS objects; the follow-up run confirmed LFS integrity.

---

## Historical build status (0.5.46 and earlier; superseded by the 0.5.47 diagnosis)


> The uploaded `oagin(1).log` confirms successful game scanning, private staging and app-side Activity hand-off for `jko`, `jka` and `jka-mp`. The main app logger did not capture the isolated `:openjk` process. Source review found that `OpenJkSdlActivity` continued to JNI environment setup after SDL had already reported `mBrokenLibraries=true`. The 0.5.46 Java-side hotfix stops safely on this path, preserves the first SDL load error and adds isolated-process events to `OAgin/Logs/oagin.log`. Physical-device gameplay remains to be verified.

- App package target: `0.5.46` / versionCode `54`.
- Native build policy: reuse previously verified ARM64 per-engine artifacts; do not rebuild successful native engines for this application-layer correction.
- Clean-source build correction: added an idempotent SDL diagnostics patch after the pinned SDL Java importer, because clean packaging reimports upstream SDL and replaces the checked-in `SDLActivity.java`.
- APK package verification passed on workflow [49134098515](https://github.com/Lacee5210/OAgin/actions/runs/49134098515), including the 11/11 native engine matrix and 16 KB alignment. The first large APK upload returned HTTP 408; the retry correction then successfully published the 0.5.46 APK and SHA-256 sidecar in workflow [49135622071](https://github.com/Lacee5210/OAgin/actions/runs/49135622071). The 0.5.47 HID JNI issue was discovered afterward from the device log.

---
# OAgin 0.5.45 — GZDoom SDL Activity launch fix

- The uploaded log shows successful shared-game-library scanning and file staging. The SDL crash is a Java/DEX Activity-superclass mismatch in the GZDoom launch path, not a game-data scan or native `.so` restore failure.
- The source importer now requires GZDoom `Game.kt` to directly extend `com.oagin.gzdoom.sdl2012.SDLActivity` after relocation and rejects old `org.libsdl.app2012` references before Gradle.
- The runtime gate and final APK verifier now check the direct superclass; the DEX verifier also rejects stale `app2012` type descriptors.
- Corrected GZDoom consumer rules and added an `oagin.log` preflight launch record.
- Added positive/negative DEX regression fixtures and bumped app version to 0.5.45 / versionCode 53.
- No native engine source or independently built engine artifact is modified; the APK workflow must reuse verified per-engine artifacts.
- CI/build/release status: pending until validation in `docs/VALIDATION_0.5.45.md` completes.
- Jedi Outcast Multiplayer remains catalogue-only because there is no JK2 multiplayer client in the Android OpenJK runtime; Jedi Academy Multiplayer (`jka-mp`) is a separate profile.

---

# OAgin 0.5.44 — Public shared game folders and persistent diagnostic log

## User request

Create an OAgin folder at the Android shared-storage root next to common folders such as DCIM and Download, pre-create a structured game-data library, automatically scan it, and save the application log inside it.

## Implemented app-side change

- On Android 11+, request the user-approved MANAGE_EXTERNAL_STORAGE special access only for the public shared-root workflow.
- On permission grant, idempotently create /storage/emulated/0/OAgin/, Games/, Logs/, a layout README, .nomedia markers and the game-specific directories for the current catalog.
- Scan OAgin/Games automatically alongside the saved SAF folder and manually selected files. Shared files are converted to local file URIs only inside the storage scanner; the existing FileStager still copies them into the app-private per-profile runtime directories before engine launch.
- Preserve the prior SAF folder picker when permission is declined and on Android 10, where the modern all-files-access flow is unavailable.
- Add OAgin/Logs/oagin.log. Until public access is available, buffer logs in app-private storage and migrate the fallback log after permission is granted. Rotate the public log at 5 MiB.
- Log application lifecycle, permission/setup, scan, staging, game launch, Java-side launch failure and uncaught Java exception events.
- Add unit and repository-level regression tests; increment app version to 0.5.44 / versionCode 52.

## Native engine build policy

This feature changes only the Android application Java layer, manifest, app tests and documentation. No engine-specific C/C++ source, native library, engine checksum manifest or independently built ARM64 engine artifact is modified. The package workflow is expected to reuse the existing verified runtime artifacts and assemble/test the application. Do not run any native engine rebuild for this change.

## Build-tool hardening and project-wide review

- The previous package run [49114816024](https://github.com/Lacee5210/OAgin/actions/runs/49114816024) passed source syntax checks, Python regressions, Android SDK/NDK provisioning and the first three engine artifact restores, then failed while retrieving the QuakeSpasm Actions artifact with `OSError: [Errno 113] No route to host`.
- `scripts/download_engine_release_artifact.py` now retries transient URL/network errors and HTTP 408/425/429/500/502/503/504 responses up to five attempts with bounded exponential backoff; permanent client errors such as 404 are not retried.
- New downloader regression tests cover recovery from `No route to host`, temporary HTTP 503 recovery and immediate failure for permanent HTTP 404 responses.
- Corrected the stale Jedi detection comment in `StorageRepository` and updated outdated engine-matrix/build-tool documentation so historical 0.5.23/0.5.26 reports are not presented as current 0.5.44 build state.
- Updated the readiness audit report's release identifier to 0.5.44.
- Reworked the self-hosted Python regression workflow to use direct Git/Git-LFS checkout and the cached JDK 21, avoiding external `actions/checkout` / `actions/setup-java` downloads that were blocking the runner; added workflow-resilience regression tests.
- Hardened the package workflow's engine-artifact selector: it now checks the exact `Build <engine> (ARM64)` job conclusion for every run ID, and caches job lists when several engines share one workflow run. A combined workflow may be marked failed by a later APK job while all individual engine builds are successful; selection now distinguishes those states correctly.
- Corrected the Library status card so it reports the automatically scanned `/storage/emulated/0/OAgin/Games` source even when the user has not selected a separate SAF tree; SAF-only errors are distinguished from failures to read the public game library.

## Validation status — complete

- Final source commit: [`7779e31544474cd752a8c1cba2259d37315f03d0`](https://github.com/Lacee5210/OAgin/commit/7779e31544474cd752a8c1cba2259d37315f03d0).
- Python regression workflow [49117374302](https://github.com/Lacee5210/OAgin/actions/runs/49117374302): **304 tests passed, 2 skipped**; Bash syntax checks passed.
- Android ARM64 package workflow [49117374180](https://github.com/Lacee5210/OAgin/actions/runs/49117374180): **success**. The combined package restored all ten separately built engine artifacts plus the retained Xash3D bundle, verified the eleven-engine matrix and assembled/published the APK.
- Runtime matrix: **11/11 verified**. All 48 declared ARM64 native libraries were present in the APK; runtime manifests, per-library SHA-256 inventories, SONAME/dependency checks, AArch64 ELF checks, GNU_RELRO/16 KB load-segment checks and APK ZIP 16 KB alignment passed. No non-ARM64 or undeclared native library was packaged.
- Gradle `:app:testDebugUnitTest` and `:app:assembleDebug` completed successfully. The APK-level checks also confirmed the Jedi Outcast SP, Jedi Academy SP/MP SDL host classes and native payloads, and confirmed that commercial Jedi PK3 game data was not bundled.
- Release: [OAgin 0.5.44](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.44).
- APK: [`OAgin-v0.5.44-Android-ARM64-debug.apk`](https://github.com/Lacee5210/OAgin/releases/download/v0.5.44/OAgin-v0.5.44-Android-ARM64-debug.apk), **483,614,609 bytes**.
- SHA-256: `bd919bf3c2a63637e69be016bac7ba8a9d9a791e7f69af17aa51f88c81f9467d`.
- Checksum sidecar: [`OAgin-v0.5.44-Android-ARM64-debug.apk.sha256`](https://github.com/Lacee5210/OAgin/releases/download/v0.5.44/OAgin-v0.5.44-Android-ARM64-debug.apk.sha256).
- No native engine source was rebuilt for this application-layer release. Every native payload was restored from a matching successful per-engine build artifact/release and re-verified in the final APK.
- Physical-device permission, shared-folder discovery, game launch and gameplay tests remain **pending**. CI verifies package structure and provenance, not actual gameplay on a phone.

## Known distribution and runtime limitations

- All-files access is a special, user-controlled Android permission. Its availability does not imply Google Play eligibility; Google Play restricts broad shared-storage access. A distribution-specific SAF-only fallback may be required.
- The app-side file logger cannot guarantee capture of native signal crashes or SDL/native engine process output. Use Android logcat for those failures.
- A successful APK/package verification is not a physical-device launch attestation. Complete the device checklist in [`docs/VALIDATION_0.5.44.md`](docs/VALIDATION_0.5.44.md).

---
# OAgin 0.5.43 — Restore Jedi folder detection and persistent base data

## User-reported launch regression

The 0.5.40–0.5.42 importer identified Jedi titles from Product ID data inside PK3 files and staged into a newly cleared private directory on every Play attempt. This did not preserve the earlier 0.5.39 folder-based detection contract and also needlessly re-copied the complete game data at launch.

## Restored Jedi title-folder contract

- Jedi Outcast is identified from a recognized Outcast / Jedi Knight II / JK2 parent folder.
- Jedi Academy is identified from a recognized Jedi Academy / JKA parent folder.
- Both titles require the primary archive at base/assets0.pk3, directly beneath the game's base/ directory.
- PK3 contents are no longer opened to identify the title. The native OpenJK launch plan still validates the archive structure and required package before SDL/native startup.
- If the title folder is not visible in the selected SAF tree (for example, only base/ or the individual PK3 was selected), the game remains AMBIGUOUS and the UI asks for the complete Jedi title folder.
- Jedi Outcast Multiplayer remains catalogue-only because the packaged OpenJK Android runtime has no JK2 multiplayer client.

## Persistent profile data layout

The private directory for each OpenJK game/profile is:

    files/oagin/runtime-staging/openjk_<gameId>/<profileId>/game-incoming/base/

- The app creates game-incoming/ and base/ when they do not exist.
- On the first import for that profile, the full source base/ subtree (including nested folders) is copied into the private base/ directory.
- On later Play attempts, an existing private base/ directory is reused. The app does not clear it, overwrite files, or copy the SAF source again.
- An existing but incomplete base/ is not silently replaced. The launch validator reports missing or invalid required packages instead of destroying user data.
- A failed first import may remove only the empty directories it created. It never removes a previously existing game-data directory.

## Engine build policy

This is an app-side Java/storage correction. The OpenJK C/C++ source, its prebuilt ARM64 libraries and the other ten runtime artefacts are unchanged. The package workflow restores the existing checksum-verified engine artefacts; it does not rebuild any native engine.

## Validation status

- Python regression suite: **290 passed, 2 skipped** on main workflow [49108982728](https://github.com/Lacee5210/OAgin/actions/runs/49108982728).
- Android package workflow [49108982718](https://github.com/Lacee5210/OAgin/actions/runs/49108982718): **passed**. Gradle `:app:testDebugUnitTest` and `:app:assembleDebug` completed successfully, including the Jedi folder/staging/profile-store/launch-plan JVM tests.
- All eleven independently built ARM64 engine artefacts passed the runtime manifest, ELF/dependency, SHA-256 and 16 KB alignment audit. The workflow reuses these verified artefacts; it does not rebuild the native game engines.
- APK native-library verification, 16 KB ZIP alignment and publication passed.
- Published release: [OAgin 0.5.43](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.43).
- APK: [OAgin-v0.5.43-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.43/OAgin-v0.5.43-Android-ARM64-debug.apk), 483,598,193 bytes; SHA-256: `469c9ffef64c51f1dd706a51f7bf4bdef2ae2ee73a2667b8d78ba02e63ce9600`.
- Physical-device launch/gameplay validation is still pending. A successful Gradle build, APK audit or release publication does not prove that Outcast or Academy reaches gameplay on the target Android device.

---

# OAgin 0.5.42 — Restore complete Jedi game-data staging

- Published successfully: [OAgin 0.5.42 GitHub Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.42).
- Package workflow [49102976959](https://github.com/Lacee5210/OAgin/actions/runs/49102976959) completed successfully.
- The full Python regression workflow passed 289 tests; Gradle assembly, native provenance, all eleven runtime manifests, APK content checks and 16 KB alignment checks passed.
- APK: [OAgin-v0.5.42-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.42/OAgin-v0.5.42-Android-ARM64-debug.apk), 483,598,193 bytes.
- SHA-256: 52bdf75855a9feb9604b5dab3c072a8d9007d6b7962a40ece0ada7f92dfb0f74.
- Device gameplay still required separate physical Android testing; the APK checks do not prove that native OpenJK reaches gameplay.

---

