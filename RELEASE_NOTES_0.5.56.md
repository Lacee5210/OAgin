# OAgin 0.5.56 — BFG resource-path compatibility correction

> VersionCode 64 / versionName 0.5.56. Development test candidate; do not publish as stable until CI, combined APK verification and target-device tests pass.

## DOOM 3 BFG resource-table validation

- The 0.5.55 device test successfully staged all 394 selected files (8,107,693,409 bytes), then stopped in the app-side .resources validator with the generic "BFG resource path contains an unsafe component" message.
- The pinned RBDoom3BFG 1.4.0 reader stores resource names as lookup keys after converting backslashes to slashes and lowercasing. It preserves . components and repeated separators; they are not extracted as filesystem paths by OAgin.
- Accept . components and repeated separators without canonicalizing or rewriting the resource key. This matches the upstream reader and avoids rejecting valid containers.
- Continue to reject parent traversal .., the engine-forbidden :: marker, absolute and drive-prefixed names, control characters, invalid UTF-8, invalid record lengths and out-of-range payloads.
- On a rejected record, report the .resources filename, table record index, offending component and normalized path in the Java error/log.
- Retain source-filesystem collision checks, symlink rejection, transactional staging/rollback and per-file/total import bounds.

## Native engine artifacts

- No native engine source or binary is rebuilt for this Java-side BFG path-validator correction.
- Reuse the independently verified GZDoom ARM64 Release #133, DOOM 3 BFG #130, Quake 4 #120 and the remaining immutable engine artifacts.
- Keep the engine artifact manifest IDs unchanged unless a separate native artifact fails verification.

## Required validation

- Python regression suite passes, including BFG packaging/path-safety tests.
- Gradle Doom3BfgLaunchPlanTest passes: accepts ./ and repeated separators; still rejects ../ and ::.
- Package workflow restores all 12 isolated engine artifacts and verifies the 13-engine ARM64 matrix without invoking native builders.
- Combined APK passes DEX/host/native hashes and 16 KB ZIP alignment checks.
- Install this exact APK on the HONOR CRT-NX1. Re-import the same 394-file BFG base selection and verify the import completes, Activity hand-off succeeds, and the game reaches its first menu. Capture the precise resource record if another path validator error occurs.
- Keep BFG device-smoke attestations false until the real phone test passes.
