# OAgin 0.5.42 — Validation record

Date: 2026-12-13

## Scope

- Restored full-tree staging for Jedi data imports beneath the detected `assets0.pk3` parent.
- JVM regression tests cover standard `base/` and arbitrary folder layouts, nested file retention, case-insensitive root matching, path traversal, duplicate destinations and missing `assets0.pk3`.
- The OpenJK native source and verified ARM64 artefact are unchanged. The package workflow reuses the ten other independently verified engine artefacts and the previously verified OpenJK artefact; no native engine is rebuilt for this Java-side correction.

## CI results

Pending.

## Device validation

Pending. Static staging tests and APK verification do not prove that the Jedi games reach gameplay on a physical Android device.
