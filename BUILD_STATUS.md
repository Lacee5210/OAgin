# OAgin 0.5.51 — Quake 4 + DOOM 3 BFG ARM64 integration

> **Version:** versionCode 59 / versionName 0.5.51.  
> **Integration branch:** integrate/doom3bfg-rbdoom-arm64-q4 (target: main).  
> **Release status:** 0.5.51 is a prerelease/test candidate, not the current stable release.  
> **Current validation:** isolated BFG ARM64 build #130 and its immutable native Release are successful. The package-only workflow has been triggered with BFG #130 and Quake 4 #120; combined APK/DEX and device validation are still pending.

## Verified isolated engine artefacts

- **Quake 4 — PASS:** isolated ARM64 build #120, workflow https://github.com/Lacee5210/OAgin/actions/runs/49219816681; immutable engine Release https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681. Seven native libraries are restored into the combined APK from that artefact. The SDL3 Android host, isolated process and launch adapter remain intact. The user has reported successful launch on the target device. The run ID and Quake 4 toolchain are unchanged by this integration; no new Quake 4 compilation is part of the BFG work.
- **DOOM 3 BFG — PASS:** isolated main-branch ARM64 build #130 (https://github.com/Lacee5210/OAgin/actions/runs/49367346653) completed native compilation, ELF/dependency/JNI-export/16 KB checks and license-complete archive packaging. Immutable engine Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653. Assets: `libRBDoom3BFG.so`, `libq3eloader.so`, `libc++_shared.so`, manifest, upstream legal notices and SHA-256 sidecar. The archive is approximately 34.3 MB; GitHub records SHA-256 `a1c36b44db0a73f4b708405bcf1c864d2edd16368baf2777efc8131ab3ec041e`.
- **BFG package input:** `.oagin-engine-artifact-runs.json` now pins `doom3bfg=49367346653` (#130). Quake 4 remains pinned to `quake4=49219816681` (#120); package assembly restores both immutable Releases and does not compile either engine.
- **BFG source integration — present:** `doom3bfg-runtime`, the OAgin-namespaced Q3E Java/JNI host source, `Doom3BfgActivity`, app-side adapter/installer/launch-plan/resource-inspector classes, the pinned source importer, CMake preparation and BFG-only ARM64 build/verifier scripts are on the integration branch. The dedicated workflow selects BFG alone and uses NDK `28.2.13676358`; it does not rebuild Quake 4 or any other engine.
- The BFG native manifest intentionally remains fail-closed for launch readiness. The host source being present does not prove that the Activity compiles, the final DEX contains the correct class/JNI contract, retail data staging is complete, or the game launches on a device.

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

## BFG launch limitation

**DOOM 3 BFG is not yet a playable OAgin launcher entry.** Its OAgin-owned Activity and JNI host source, app-side launch/data classes and touch-control connection now exist in source, but their final Gradle/DEX integration, complete BFG retail-data contract, device launch and gameplay tests remain unverified. The app deliberately keeps BFG out of EngineRegistry and does not expose a Play action until all runtime gates pass.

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
- BFG is not yet a playable launcher entry. The combined branch now contains the OAgin-owned Activity and relocated Q3E Java/JNI host source, but the latest version still needs a successful Gradle/DEX/APK check. Complete retail-data staging and target-device tests remain pending, and the app keeps BFG out of `EngineRegistry`.
- Combined package: the earlier 0.5.51 snapshot restored #120 and #125 artefacts and passed the 13-runtime ARM64 package verification. It predates the latest BFG Activity/JNI source changes; see the current validation gate above.
