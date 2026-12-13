# OAgin 0.5.43 — Validation record

Date: 2026-12-13

## Scope

- Restore folder-based Jedi title identification (Outcast / Jedi Knight II / JK2 and Jedi Academy / JKA).
- Require base/assets0.pk3 directly beneath the recognized Jedi installation.
- Create persistent private game-incoming/base/ directories on first import.
- Reuse existing profile-private base/ files without clearing, overwriting or recopying them on later launches.
- Preserve the existing OpenJK SP/MP library selection and keep unsupported Jedi Outcast MP non-launchable.
- Reuse the previously verified native runtime artefacts. No individual engine rebuild is part of this app-side correction.

## Automated coverage

- Jedi folder-name recognition and title ambiguity cases.
- Required direct base/assets0.pk3 location.
- Complete base-subtree import selection and path safety.
- Automatic private directory creation.
- Existing base data remains byte-for-byte unchanged when the layout is resolved again.
- Failed-first-import cleanup is restricted to empty directories created by the current attempt.
- Launch source contract asserts that OpenJK does not clear game-incoming/.

## CI — passed

- Python regression suite: 290 tests passed, 2 skipped — [run 49108982728](https://github.com/Lacee5210/OAgin/actions/runs/49108982728).
- Combined Android ARM64 packaging: [run 49108982718](https://github.com/Lacee5210/OAgin/actions/runs/49108982718) completed successfully.
- Gradle `:app:testDebugUnitTest` passed, including JediGameDataInspectorTest, OpenJkGameDataStagerTest, OpenJkLaunchPlanTest and OpenJkProfileDataStoreTest.
- Gradle `:app:assembleDebug` passed.
- All eleven engine runtime manifests and native-library SHA-256 inventories passed.
- AArch64 ELF, SONAME, dependency closure and 16 KB PT_LOAD alignment checks passed for all engine libraries.
- APK 16 KB ZIP alignment and OpenJK/Xash3D/FTEQW/GZDoom inventory verification passed.

## Published artefact

- Release: [OAgin 0.5.43](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.43).
- APK: [OAgin-v0.5.43-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.43/OAgin-v0.5.43-Android-ARM64-debug.apk).
- Size: 483,598,193 bytes.
- SHA-256: `469c9ffef64c51f1dd706a51f7bf4bdef2ae2ee73a2667b8d78ba02e63ce9600`.
- Android versionCode: 51.

## Device validation

Pending. No physical-device smoke test is claimed. In particular, the CI workflow explicitly records manual Jedi Outcast SP and Jedi Academy SP/MP installation and gameplay checks as pending. The app can be built and packaged, but CI cannot confirm that either title reaches its menu or level on the target phone.
