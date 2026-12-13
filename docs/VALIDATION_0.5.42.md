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

- The Android Gradle JVM test and combined APK packaging did not start. Package run [49097514096](https://github.com/Lacee5210/OAgin/actions/runs/49097514096) failed in Actions setup because the runner had `No route to host` for `codeload.github.com:443`; it did not reach checkout or Gradle. Retry [49098004552](https://github.com/Lacee5210/OAgin/actions/runs/49098004552) is queued.
- APK native-library checksum/provenance and 16 KB alignment verification are pending.

## Device validation

Pending. Static staging tests and APK verification do not prove that the Jedi games reach gameplay on a physical Android device.
