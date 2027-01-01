# OAgin 0.5.130

## Fix legacy JK2MV multiplayer add-on rejection

- Fix false rejection of an earlier installed OAgin-generated `base/assetsmv.pk3` when only ZIP-container metadata (timestamp, compression or entry order) differs from the currently authenticated OAgin menu package.
- Compare exact internal entry paths and per-file SHA-256 of uncompressed contents, with traversal/duplicate-path checks and 8,192-entry / 64 MiB limits.
- Atomically refresh the old add-on only when every path and uncompressed file payload is identical.
- Preserve the existing package and report a conflict if it is malformed or contains any different file/path. User/mod PK3 content is never silently overwritten.
- Commercial Jedi Outcast game-data files (`assets0.pk3`, `assets1.pk3`, etc.) are not modified.
- Reuse the previously verified OpenJK/JK2MV ARM64 Core. Package-only matrix; no native engine rebuild.
- Add five JUnit cases and require `:app:testDebugUnitTest` in the package workflow before APK assembly.

## Validation status

- App target: **0.5.130 / versionCode 138**.
- Core reference: [oagin-engine-openjk-53008205206](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53008205206).
- Current package workflow: [#1434](https://github.com/Lacee5210/OAgin/actions/runs/53024732177).
- The first source-regression attempt found only two stale versionCode 137 test expectations; both were updated to 138 in commit `eb088e7`.
- **Build succeeded:** package workflow [#1434](https://github.com/Lacee5210/OAgin/actions/runs/53024732177) completed successfully. The clean source suite passed 674 tests (2 skipped), and `:app:testDebugUnitTest` completed with `BUILD SUCCESSFUL`.
- Published APK: [`OAgin-v0.5.130-Android-ARM64-debug.apk`](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53024732177/OAgin-v0.5.130-Android-ARM64-debug.apk), 220,290,327 bytes. SHA-256: `a97a92dd6512e37f2f7e6235e024e3dae34aacfa05249bcd8cb48a09be607709`. [Checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53024732177/OAgin-v0.5.130-Android-ARM64-debug.apk.sha256).
- All 13 verified Engine Core archives were reused; 0 Core rebuilds. Runtime inventory, APK manifest and 16 KB alignment checks passed. Stable/latest release was not modified.
- **Physical-device validation remains pending:** install over the existing profile and confirm the `OPENJK_JK2MV_ASSETS_REFRESHED` log, multiplayer menu, server browser and a real server join, then controls, audio, pause/resume and relaunch.
