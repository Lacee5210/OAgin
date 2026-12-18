# OAgin 0.5.75 — Outlast Linux Core validation

Date: 2026-12-18

## Scope

This application update integrates the existing, separately published Outlast Linux ARM64 Core into the current OAgin 0.5.74 codebase. It does not rebuild or embed the Outlast native libraries in the base APK, and it does not rebuild any other engine.

## Native Outlast Core

- Upstream Android port: `zwaetschge/outlast-android`, pinned commit `92f2795cac9b265b83dd58441b2623380ec7436d`.
- SDL2: official `libsdl-org/SDL` commit `5d249570393f7a37e037abf22cd6012a4cc56a71`, version 2.32.10.
- Native build: Android NDK 27.3.13750724, `arm64-v8a`, Cranelift Lazy JIT.
- Native output: `libOLSL.so` and `liboutlast.so`.
- Outlast-only workflow [#188 / 50256201977](https://github.com/Lacee5210/OAgin/actions/runs/50256201977) completed successfully and published [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977).
- The public Core contains open-source runtime code and license notices only; proprietary game data is not included.

## Application integration

- App-owned non-exported Outlast SDL Activity runs in the isolated `:outlast` process.
- The adapter loads the installed Core through the existing transactional Core installer/loader.
- The APK packages the Outlast Android port MIT notice and SDL2 zlib notice under `app/src/main/assets/licenses/`; the standalone Core archive retains the same notices.
- The game catalogue requires `Binaries/Linux/OLGame.x86_64`; Windows PE executables are not accepted.
- The full data inspector requires ELF64 little-endian x86-64, non-empty `Engine/` and `OLGame/`, safe canonical paths, no symbolic links, at most 50,000 regular files and at most 8 GiB total data.
- Previously staged SAF data is reused only after the same complete-tree inspection passes; otherwise OAgin re-imports from the selected source.
- Windows Win32/Win64 Outlast installations are identified as a platform mismatch in the game details and launch flow.

## Automated validation — passed

- Integration PR [#25](https://github.com/Lacee5210/OAgin/pull/25) was merged to `main`; its final regression workflow [50275600823](https://github.com/Lacee5210/OAgin/actions/runs/50275600823) completed successfully.
- Post-merge mainline regression [50276126146](https://github.com/Lacee5210/OAgin/actions/runs/50276126146) completed successfully: full Python suite, Android JVM tests, Java/Kotlin source compilation and shell syntax checks.
- The package workflow [50277143510](https://github.com/Lacee5210/OAgin/actions/runs/50277143510) completed successfully on main commit `eeb18699d0501f50d56cf75fe9061483eb527248`.
- The package workflow's clean-source suite ran **463 Python tests** successfully, including Outlast platform discrimination, full game-data tree validation, Core Activity isolation, license-asset equality and independent per-engine selection tests.
- All twelve prior engine artefacts were restored and reused; the complete thirteen-engine native matrix passed. Native library SHA-256 inventories, SONAME/dependency checks, AArch64 ELF64 identity and 16 KB `PT_LOAD`/APK ZIP alignment all passed.
- Core Host SDK ABI v1 example compiled and passed its verifier. The combined ARM64 APK assembled successfully.
- Package mode was used. No native engine was rebuilt for this application integration; the Outlast native Core is still supplied by its independent Core Store release.

## Stable APK release — published

- GitHub Release: [OAgin 0.5.75](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.75), published 2026-12-18 10:49:18 UTC, non-draft and non-prerelease; verified as the repository's latest stable release.
- Asset: `OAgin-v0.5.75-Android-ARM64-debug.apk`, 216,480,233 bytes.
- SHA-256: `bf877367b115d74349fad136dee446ce34f0250e6f041dedcdafbdab0e58effe`.
- Sidecar: `OAgin-v0.5.75-Android-ARM64-debug.apk.sha256` (104 bytes); both assets are reported as uploaded by GitHub.
- Version: `versionCode 83`, `versionName 0.5.75`.

## Physical-device validation

**Not yet verified.** No claim is made for Outlast process startup, title screen, GLES rendering, audio, touchscreen/controller input, pause/resume, saves, load or sustained gameplay on a physical Android device. The native Core manifest's `androidDeviceSmokeTested` value remains false.

The game is considered playable only after a complete user-owned Linux GOG installation is imported and the target-device smoke tests succeed.

## User game-data compatibility

The Windows folder shown during development contains `Binaries/Win32`, `Binaries/Win64` and `CookedPCConsole`. That is not the package expected by this Linux Core. Required:

```text
Outlast/
├── Binaries/Linux/OLGame.x86_64
├── Engine/
└── OLGame/
```

Renaming `OLGame.exe` does not convert PE/Windows code to Linux ELF. A Windows-data Android alternative was subsequently identified as the external `VinTeRuS/outlast-re` Win32 x86 static recompilation project. It is not integrated into OAgin 0.5.75; see [OUTLAST_WINDOWS_RECOMP_CORE.md](OUTLAST_WINDOWS_RECOMP_CORE.md) for its PE32 target hash, required user files, source-license and reproducible-build blockers.
