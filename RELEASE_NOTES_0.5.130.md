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
- APK packaging and the explicit JUnit run remain pending until the self-hosted package job is assigned and completes.
- Physical-device acceptance remains pending until the new APK refreshes the old profile and Outcast Multiplayer reaches the menu, server browser and a real server.
