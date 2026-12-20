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
- Feature-branch release publication was skipped by the workflow's branch conditions. No 0.5.84 downloadable Release exists yet; merge to main and successful main-branch packaging/publication are still required.
- CI success does not prove installation, loading-screen visibility, cache hit behavior, native first-frame startup or gameplay on a physical Android device.

## Full Android JVM suite follow-up — PR #35 (2026-12-20)

- A separate pull-request run [#50650874254](https://github.com/Lacee5210/OAgin/actions/runs/50650874254) ran the complete 173-test Android JVM suite and exposed two stale test assumptions (171 passed, 2 failed).
- `FteqwLaunchPlanTest.mapsQuakeEnhancedToRereleaseBasedirAndRequiresQuakeExKpf`: the assertion expected the literal backslash+n characters (`\\n`) rather than the newline written by the FTEQW manifest. Corrected the expected Java string to use a real newline escape (`\n`).
- `OAginStorageLayoutTest.ensureStructureIsIdempotentAndPreservesExistingUserFiles`: the test wrote into `Games/DOOM II` without creating it, even though per-game folders are intentionally provisioned only when the matching Core is installed. Updated the test to assert startup does not create that folder and to create it explicitly before testing user-file preservation.
- Updated the main package workflow to run the complete `:app:testDebugUnitTest` suite instead of a hand-selected subset, so the final release build cannot hide unrelated JVM regressions.
- Fix branch: `fix/oagin-0.5.84-jvm-regressions`. Full Python/JVM regression rerun and final main-branch package/publication are pending.
