# OAgin 0.5.76 — Yamagi Quake II Core integration validation

Date: 2026-12-18

## Scope

This is an application-only update to deliver the Yamagi Core-only loader into the OAgin APK. It does not rebuild any native engine. The four ARM64 Yamagi shared libraries are distributed in a separate Engine Core Release, never embedded in the base APK.

## Yamagi native Core

- Engine: Yamagi Quake II 8.70.
- SDL: 2.32.10, uniquely namespaced as `libYQ2S.so` / `com.oagin.yamagi.sdl`.
- ABI: Android `arm64-v8a`, API 29, NDK `28.2.13676358`.
- Renderer: GLES3.
- Native libraries: `libYQ2S.so`, `libyquake2.so`, `libref_gles3.so`, `libgame.so`.
- Original isolated native build run: [48358104203](https://github.com/Lacee5210/OAgin/actions/runs/48358104203), successful. It passed ELF64/AArch64, SONAME/export, dependency allowlist and 16 KB PT_LOAD verification.
- Standalone Core Release: [oagin-engine-yamagi-48358104203](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-yamagi-48358104203).
- Core archive: `OAgin-ARM64-yamagi-48358104203.tar.gz`, 4,255,898 bytes.
- Core archive SHA-256: `5c70b2be7450cabc75376605ab8767f6515aa3602601dea6ba73f1dc9c94f4d0`.
- SHA-256 sidecar: `OAgin-ARM64-yamagi-48358104203.tar.gz.sha256`.
- Package publication workflow [#4](https://github.com/Lacee5210/OAgin/actions/runs/50315180637) passed. It restored and re-verified the previously successful ARM64 artifact and packaged the Core without native compilation.

The Core archive contains the native runtime, its provenance manifest and the Yamagi / SDL license notices only. It does not contain commercial Quake II game files.

## Application integration

- The APK retains the OAgin Yamagi adapter, namespaced SDL2 Java Activity, touch controls and the non-exported `:yamagi` process.
- The APK excludes all four Yamagi native libraries and the Yamagi native provenance asset.
- `YamagiCoreLoader` validates the active installed Core pointer, source and NDK provenance, exact library inventory, AArch64 ELF and 16 KB alignment, app-private canonical paths and SHA-256 hashes before mapping the libraries.
- The adapter continues to support Quake II `baseq2`, The Reckoning `xatrix`, and Ground Zero `rogue` profiles. User game data remains separate from the native Core; external mods remain disabled.

## Automated validation

The Core-only loader source passed the complete earlier regression workflow [#998](https://github.com/Lacee5210/OAgin/actions/runs/50315113754): **467 tests passed, 2 skipped**; Android JVM tests passed, Java/Kotlin compilation succeeded, shell syntax checks passed, and the APK verifier confirmed that the Yamagi Activity remains in the APK while the four native libraries are Core-only. This run preceded the 0.5.76 versionCode/versionName bump.

The first 0.5.76 regression run found two stale tests expecting app version 0.5.75 / versionCode 83. Both expectations have been updated to 0.5.76 / versionCode 84. The current rerun [#1001](https://github.com/Lacee5210/OAgin/actions/runs/50317418016) is in progress; the application packaging workflow [#773](https://github.com/Lacee5210/OAgin/actions/runs/50317418002) is queued. Treat the 0.5.76 APK and stable app release as unverified until these latest runs pass.

The dedicated Yamagi Core package workflow [#4](https://github.com/Lacee5210/OAgin/actions/runs/50315180637) did pass and published both the tarball and SHA-256 sidecar.

## Combined APK

The versioned OAgin 0.5.76 APK package-only workflow is running separately. It restores existing independently verified engine artifacts, checks the combined ARM64 matrix and assembles the application; it does not compile native engines. The final APK hash, size and release state must be recorded here only after that workflow has completed successfully.

## Physical-device validation

**Not yet verified.** No physical Android run has been recorded for Yamagi Core installation, process launch, GLES3 rendering, audio, touchscreen/controller input, pause/resume, repeated launches or save/load. The manifest's `androidDeviceSmokeTested` remains false. Do not mark the engine fully playable until those tests pass on the target device.

## Version

- versionCode: 84
- versionName: 0.5.76
- App update only; no native engine rebuild.
