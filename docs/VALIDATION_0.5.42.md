# OAgin 0.5.42 — Validation record

Date: 2026-12-13

## Scope

- Restored full-tree staging for Jedi data imports beneath the detected assets0.pk3 parent while mapping data into the private OpenJK base/ directory.
- JVM regression tests covered ordinary and arbitrarily named source folders, nested files, case-insensitive paths, path traversal, duplicate destinations and a missing primary package.
- The OpenJK native source and verified ARM64 artefact were unchanged. The package workflow reused the ten independently verified engine artefacts and the previously verified OpenJK and Xash3D artefacts; no native engine was rebuilt.

## CI results — passed

- Python regression suite: 289 tests passed in the successful main package workflow.
- Package workflow [49102976959](https://github.com/Lacee5210/OAgin/actions/runs/49102976959) completed successfully.
- Gradle app/JVM verification and combined ARM64 debug APK assembly passed.
- All eleven runtime manifests and native-library SHA-256 inventories passed.
- APK native-library ELF/SONAME/dependency checks and 16 KB ZIP alignment passed.
- Jedi Outcast SP, Jedi Academy SP/MP host classes are present in the APK. This is a package-content check, not a physical game launch test.

## Published artefact

- Release: [OAgin 0.5.42](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.42).
- APK: [OAgin-v0.5.42-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.42/OAgin-v0.5.42-Android-ARM64-debug.apk).
- Size: 483,598,193 bytes.
- SHA-256: 52bdf75855a9feb9604b5dab3c072a8d9007d6b7962a40ece0ada7f92dfb0f74.

## Device validation

Pending. Static staging tests and APK verification do not prove that Jedi Outcast SP or Jedi Academy SP/MP reach gameplay on a physical Android device.
