# OAgin 0.5.84 validation record

## Intended source revision
- Branch: feature/universal-core-launch-progress
- App version: 0.5.84 / versionCode 92
- Native Core policy: restore previously successful ARM64 engine artifacts; do not rebuild any engine.

## Implemented contracts
- All sixteen launchable built-in and ABI v1 Core paths show the common full-screen progress surface before background file preparation.
- All fourteen common stageEntriesCached() routes pass a progress callback.
- OpenJK and Outlast retain their specific verified reuse policies and report file-copy progress on their first-import paths.
- UI updates report current relative file/cumulative copied bytes; no unsupported percentage or native-ready claim is made.
- A duplicate launch is rejected while a launch preparation is already active; the overlay is dismissed on both success and failure callbacks.

## Required validation gates
- Clean-source Python regression suite, including universal launch-progress coverage.
- Android JVM tests and Java/Kotlin compile.
- APK assembly with the existing thirteen-engine ARM64 artifacts restored independently.
- Core Host ABI v1 example build.
- Complete engine native-library provenance/SHA-256 and ELF64/AArch64 dependency checks.
- APK ZIP/native 16 KB alignment checks and SHA-256 sidecar.
- Candidate Release asset verification.

## Physical-device checks still required
- Confirm the full-screen preparation view appears for one cache-miss launch and reports changing file/copy details.
- Relaunch the same game and confirm the cache-hit path skips repeated staging.
- Exercise OpenJK and Outlast's special reuse paths.
- Exercise one dynamically installed ABI v1 Core and confirm the same loading surface appears.
- Confirm the UI dismisses on hand-off and on a deliberately failing launch. CI success alone does not establish native game readiness or gameplay.

## Completed package workflow 50633674306 — OAgin 0.5.84 (2026-12-20)

- Workflow: https://github.com/Lacee5210/OAgin/actions/runs/50633674306 — completed successfully (both jobs successful).
- Exact code revision compiled: `122179cb15733af2c68a728050e1814fa2fafbab`. The branch's later commits through the PR head only update documentation; no application or test source changed after this build.
- Clean-source regression suite: 528 tests, 2 skipped; all executed tests passed.
- Android `:app:testDebugUnitTest` completed successfully.
- Gradle package: `BUILD SUCCESSFUL in 58s`.
- Core Host SDK ABI v1 example compiled and passed validation.
- All thirteen ARM64 runtime manifests, native SHA-256 inventories, ELF64/AArch64 metadata, dependency closure and native 16 KB PT_LOAD checks passed.
- APK ZIP alignment and extracted native library checks passed for 16 KB page sizes.
- APK asset prepared: `OAgin-v0.5.84-Android-ARM64-debug.apk`, versionCode 92.
- APK SHA-256: `3b39893331fdb051d1fa3370484296c39776e88a1d51e241504919de4ee35206`.
- Native engine artifacts were restored from prior verified builds; no engine was rebuilt.
- Feature-branch release publication was skipped by design. The subsequent main-branch package workflow #50650996039 successfully published v0.5.84 as GitHub Latest, with the APK and SHA-256 sidecar attached (see the Stable Latest section below).
- CI success does not prove installation, loading-screen visibility, cache hit behavior, native first-frame startup or gameplay on a physical Android device.

## Stable Latest release — OAgin v0.5.84 (2026-12-20)

- Main-branch package workflow [#50650996039](https://github.com/Lacee5210/OAgin/actions/runs/50650996039) completed successfully (27 successful package job steps; no failed steps).
- Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.84 — published, not draft, not prerelease, GitHub Latest.
- APK asset: `OAgin-v0.5.84-Android-ARM64-debug.apk`, 211,965,784 bytes.
- APK SHA-256: `3b39893331fdb051d1fa3370484296c39776e88a1d51e241504919de4ee35206`. GitHub release API's uploaded asset digest matches this value.
- The APK, checksum sidecar, all thirteen ARM64 runtime manifests/native SHA-256 inventories, Core Host SDK ABI v1 example, AArch64 dependency checks and APK/native 16 KB alignment passed.
- CI confirms package integrity. It does not confirm actual installation, loading-screen visibility, cache hit behavior, native first-frame startup or gameplay on a physical Android device.
 
## Additional full-JVM regression cleanup

- PR #35's separate complete Android JVM run found two stale tests unrelated to the loading-screen implementation: the FTEQW manifest test expected a literal backslash+n, and the storage test wrote into a per-game folder without simulating Core-owned provisioning. Both test assumptions were corrected in PR #37.
- The release package workflow now runs the entire `:app:testDebugUnitTest` suite instead of a hand-selected subset, and the Python PR workflow path filter includes `app/src/**` and `app/build.gradle`.
- A subsequent Python source-contract check caught one further stale assertion requiring an explicit `--tests CoreGameDirectoryProvisionerTest` filter. PR #37 updated the contract to require the complete JVM task and forbid targeted filters. The complete PR run [#50653245006](https://github.com/Lacee5210/OAgin/actions/runs/50653245006) passed 528 Python tests (2 skipped), the entire Android JVM suite/Java compilation and shell syntax checks. PR #37 merged as `c72f7db14a7a050a5e0e04d51705e8465731f5fd`; main-branch post-merge package-only verification [#50653487138](https://github.com/Lacee5210/OAgin/actions/runs/50653487138) is currently re-running the full package workflow. The already published v0.5.84 APK is unchanged.
