# OAgin 0.5.42 — Validation record

Date: 2026-12-13

## Scope

- Restored full-tree staging for Jedi data imports beneath the detected `assets0.pk3` parent.
- JVM regression tests cover standard `base/` and arbitrary folder layouts, nested file retention, case-insensitive root matching, path traversal, duplicate destinations and missing `assets0.pk3`.
- The OpenJK native source and verified ARM64 artefact are unchanged. The package workflow reuses the ten other independently verified engine artefacts and the previously verified OpenJK artefact; no native engine is rebuilt for this Java-side correction.

## CI results

### Passed

- Python regression suite: PR [49097398769](https://github.com/Lacee5210/OAgin/actions/runs/49097398769) and main [49097514195](https://github.com/Lacee5210/OAgin/actions/runs/49097514195).
- Standalone Java 21 compile and four focused runtime-staging smoke scenarios passed.

### Pending / blocked

- The Android Gradle JVM test and combined APK packaging did not start in the first attempts. Package runs [49097514096](https://github.com/Lacee5210/OAgin/actions/runs/49097514096) and [49098004552](https://github.com/Lacee5210/OAgin/actions/runs/49098004552) failed during Actions setup because the self-hosted runner could not download actions/checkout from codeload.github.com:443. The jobs did not reach Gradle.
- An action-free packaging correction is being prepared on [fix/actionless-apk-packaging-0.5.42](https://github.com/Lacee5210/OAgin/tree/fix/actionless-apk-packaging-0.5.42). It replaces external Action downloads with direct Git/LFS checkout, the runner-cached Temurin JDK 21, a checksum-verifying legacy Xash3D REST downloader, and a GitHub REST release publisher.
- The Xash3D REST extraction helper was tested against the actual retained legacy artifact: all 7 Xash3D ARM64 libraries and their provenance manifest were restored and SHA-256 verified. Automated helper tests also pass for clean extraction, hash mismatch rejection, ZIP traversal rejection and APK checksum-sidecar validation.
- The revised workflow reuses all ten independently built, checksummed engine Release assets plus the attested Xash3D bundle. It does not rebuild any native engine. The revised CI package run has not yet executed, so Gradle/JVM checks, the complete 11-engine APK audit and 16 KB APK verification remain pending.

## Device validation

Pending. Static staging tests and APK verification do not prove that the Jedi games reach gameplay on a physical Android device.
