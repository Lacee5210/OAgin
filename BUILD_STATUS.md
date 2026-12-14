# OAgin 0.5.51 — Quake 4 + DOOM 3 BFG ARM64 preview

> **Version:** versionCode 59 / versionName 0.5.51.  
> **Branch:** `integrate/doom3bfg-rbdoom-arm64-q4`.  
> **Release type:** published prerelease/test candidate; it does not replace stable OAgin 0.5.48.  
> **Package result:** successful combined ARM64 APK containing 13 verified native runtime bundles, including Quake 4 and the DOOM 3 BFG native-only preview.

## Verified isolated engine artefacts

- **Quake 4 — PASS:** isolated ARM64 build #120, workflow [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681); immutable engine Release [oagin-engine-quake4-49219816681](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681). Seven native libraries are restored into the APK from that artefact. The existing SDL3 Android host, isolated process and launch adapter are preserved. The user has previously reported successful device launch.
- **DOOM 3 BFG — PASS (native bundle only):** isolated ARM64 build #125, workflow [49277208672](https://github.com/Lacee5210/OAgin/actions/runs/49277208672); immutable engine Release [oagin-engine-doom3bfg-49277208672](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49277208672). Its three native libraries (`libRBDoom3BFG.so`, `libq3eloader.so`, `libc++_shared.so`) are restored into the APK. They passed ELF64/AArch64, dependency closure, required dynamic exports and 16 KB PT_LOAD checks.

## Combined APK result

- **Package workflow:** [49295336755](https://github.com/Lacee5210/OAgin/actions/runs/49295336755) — completed successfully.
- **Published APK prerelease:** [OAgin 0.5.51 — Quake 4 + DOOM 3 BFG native preview](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.51-49295336755).
- **APK:** [OAgin-v0.5.51-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-0.5.51-49295336755/OAgin-v0.5.51-Android-ARM64-debug.apk) — 1,004,476,051 bytes.
- **SHA-256 sidecar:** [OAgin-v0.5.51-Android-ARM64-debug.apk.sha256](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-0.5.51-49295336755/OAgin-v0.5.51-Android-ARM64-debug.apk.sha256).
- **APK SHA-256:** `3fa94937fbc56b4ea6ae7d4289d4388f7970fcb18594904a483879e8db43a0e8`.
- **Native inventory:** 57 declared ARM64 native libraries across 13 runtime bundles. The Quake 4 and BFG module manifests, native-library hashes and APK contents were checked against their independent build artefacts.
- **Alignment:** native ELF PT_LOAD and APK ZIP alignment checks passed for 16 KB page sizes.
- **Regression suite:** 357 tests passed; 2 tests were skipped.
- **Build policy:** the package workflow restored all twelve independently built engine artefacts (and the retained Xash3D runtime). It did not rebuild Quake 4, DOOM 3 BFG or the other previously successful native engines.

## BFG launch limitation

**DOOM 3 BFG is included in this APK as a verified native-only preview; it is not yet a playable OAgin launcher entry.** Its OAgin-owned Android Activity/JNI host, launch adapter, touch controls, game-data staging and target-device launch validation remain pending. The app deliberately keeps BFG out of the playable engine registry until those requirements are complete. This package result proves native-library inclusion and verification, not BFG gameplay.

No commercial Quake 4 or DOOM 3 BFG game data is included. Users must provide data from installations they are legally entitled to use.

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
- Combined package: the 0.5.51 workflow restores #120 and #125 artefacts and has now passed the complete 13-runtime ARM64 package verification. See the release and checks above.
