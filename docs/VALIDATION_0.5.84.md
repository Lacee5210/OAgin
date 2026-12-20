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
