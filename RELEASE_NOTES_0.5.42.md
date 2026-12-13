# OAgin 0.5.42

## Jedi game-data staging correction

- Restored complete recursive staging beneath the detected `assets0.pk3` parent. Nested files are no longer discarded by the folder-independent Jedi importer.
- The original source directory may have any name; OAgin preserves its relative contents under the private OpenJK `base/` directory.
- Added regression checks for standard and arbitrary source-folder names, nested paths, path traversal, case collisions and the required primary PK3.
- Preserved the existing per-game OpenJK native library sets and all previously verified engine artefacts. This update changes the app-side data staging code; it does not rebuild unrelated native engines.

## Validation boundary

APK, JVM and native-package CI results are recorded in `docs/VALIDATION_0.5.42.md`. A successful APK build is not a physical-device gameplay test. Jedi Outcast SP and Jedi Academy SP/MP still require on-device launch confirmation.
