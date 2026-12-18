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

## Automated validation

The clean mainline-based integration is tracked in [PR #25](https://github.com/Lacee5210/OAgin/pull/25).

- First PR regression run [50274583028](https://github.com/Lacee5210/OAgin/actions/runs/50274583028) executed 462 Python tests: 460 passed and two failed because earlier tests hard-coded the previous app release version (0.5.74 / versionCode 82). The application was intentionally bumped to 0.5.75 / versionCode 83, so these stale version assertions were updated in `tests/test_public_oagin_storage.py` and `tests/test_quake4_integration.py`.
- No Outlast-specific source-contract or platform-mismatch test failed in that run.
- Android JVM unit tests, Java/Kotlin source compilation and shell syntax checks were skipped by CI because the Python regression gate stopped on the two legacy version assertions.
- A fresh regression run is required against the updated PR head before package assembly.
- The package-only ARM64 APK workflow must then reuse the twelve previously verified engine artifacts. It must not compile any native engine.

The native Outlast workflow #188 and the earlier Outlast source validation run #50256613451 passed, but the latter predates the clean 0.5.74-based integration and the new bounded game-data tests.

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

Renaming `OLGame.exe` does not convert PE/Windows code to Linux ELF. The Windows recomp implementation remains a separate blocked development track and is not included in 0.5.75.
