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


## Quake II Enhanced / Q2REPRO APK integration — 2026-12-18

- Integrated the dedicated Q2REPRO Android runtime into stable application source commit b0bf3b5f1ddc66839c29a45d8d9749228cd99fdd, with the APK-only Yamagi asset-boundary correction following in commit 0f4475461f23416f3597ff129c368ee6cc318070.
- App version remains 0.5.76 / versionCode 84, matching the next application release after stable v0.5.75.
- The APK contains the Q2REPRO SDL3 3.4.14 Java bridge, isolated :q2repro Activity/process, native Core loader, OAgin launch adapter, readiness checks and the quake2-enhanced game profile. The four native Q2REPRO libraries remain in the standalone Engine Core Release, not in the base APK.
- Public Core Release: [oagin-engine-q2repro-50375427361](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-50375427361). The app's Core Store can discover this prerelease from the public Releases API without a GitHub token. The Core requires only the user's original baseq2/pak0.pak.
- The package-only workflow reuses the existing twelve verified ARM64 engine releases. No native engine build is selected for this application update.
- The first post-integration package attempt [#50380754283](https://github.com/Lacee5210/OAgin/actions/runs/50380754283) was cancelled by the subsequent APK packaging correction. The next package run is [#50381033443](https://github.com/Lacee5210/OAgin/actions/runs/50381033443); Python regression run [#50381033403](https://github.com/Lacee5210/OAgin/actions/runs/50381033403) is queued. Update this section with the final APK SHA-256, byte size and stable Release URL only after those checks pass.
- Physical-device installation of the updated APK, Q2REPRO Core download/activation, game launch, GLES3, audio, touch/controller input, pause/resume and save/load have not yet been verified.


### Q2REPRO sparse-checkout packaging correction

The package workflow performs two sparse-checkout materialization passes: the initial exact-commit checkout and a later source-root materialization step. Both now include `q2repro-runtime`. The app's Gradle settings and dependency already register that module, so omitting the path would make a clean package workspace fail to resolve the project or omit the isolated SDL3 Java host. A regression test asserts that both sparse-checkout lists contain the module. This is Java/manifest source packaging only; no native Q2REPRO or other engine build is run.


### UI regression correction after package run #792

Package workflow [#50382613615](https://github.com/Lacee5210/OAgin/actions/runs/50382613615) did materialize q2repro-runtime in both sparse checkouts. The source regression stage then found two test failures: a synchronous Q2REPRO status scan in the Mods UI and a stale Yamagi assertion string. Q2REPRO now uses the same background readiness cache as the other engines; its launch button is shown only when the cached Core readiness check is successful. The Yamagi test now validates the current classic-vs-Enhanced catalogue contract. No native engine is rebuilt.
