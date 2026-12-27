# Quake 4 APK/Core SHA-256 pairing — OAgin 0.5.116

Date: 2026-12-27  
Device screenshot: OAgin 0.5.115-debug / versionCode 123  
Installed Quake 4 Core: run 52170104855 / isolated build #364  
Core Release: [oagin-engine-quake4-52170104855](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52170104855)  
Paired APK target: OAgin 0.5.116 / versionCode 124

## Device evidence

The supplied CORES screenshot identifies the installed Quake 4 build as **52170104855**. The app header identifies OAgin as **0.5.115-debug**. The earlier 0.5.115 package workflow #1259 assembled the APK with Quake 4 Core #355 / run 52116028234. The source manifest therefore paired the APK's Quake 4 libraries with #355 even though the device had the later #364 Core installed.

## Confirmed cause

`Quake4RuntimeStatus.verifyNativeLibraries()` reads the seven expected digests from the active installed Core's `nativeLibrarySha256` manifest. It hashes the corresponding files in the installed APK's `ApplicationInfo.nativeLibraryDir`. The two sides must contain byte-identical artifacts.

The screenshot's #364 Core and the repository's 0.5.115/#355 package inputs are different immutable builds. The reported `Quake 4 library SHA-256 mismatch: libquake4.so` is therefore explained by an APK/Core provenance mismatch, not by missing retail game data. The hash guard is functioning correctly and must not be weakened or bypassed.

## Verified Core #364

Isolated workflow [#364](https://github.com/Lacee5210/OAgin/actions/runs/52170104855) completed successfully. Its Quake 4-only build applied the Android SDL Activity-focus policy v9 patch and passed the exact seven-library ARM64 inventory, ELF64/AArch64 identity, SONAME/dependency closure, SDL_main and 16 KB PT_LOAD alignment checks.

The immutable Core Release contains:
- Archive: `OAgin-ARM64-quake4-52170104855.tar.gz`
- Archive size: 769,045,275 bytes
- SHA-256: `81ef302e6142125e2c5e732e2d4b58f9b62cb3882382eacfdf5eb263e08475be`

No other Engine Core was rebuilt.

## Package-only correction

The repository package inputs now:
- Select Quake 4 Core run `52170104855` (#364).
- Preserve all other twelve previously verified Engine Core run IDs unchanged.
- Advance the application to OAgin `0.5.116` / versionCode `124`.
- Set `.oagin-build-engine-matrix` to `engine=package`, ensuring no native engine compiler is selected.

The package-only workflow must restore and verify the thirteen immutable Core Releases, check the seven Quake 4 hashes against Core #364, build the combined APK, and pass the full native provenance and 16 KB alignment checks before publication.

## Acceptance

CI acceptance: **passed**. Package-only workflow [#1264](https://github.com/Lacee5210/OAgin/actions/runs/52182609285) published [OAgin v0.5.116](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.116) with versionCode 124. All 630 regression tests passed (2 skipped); the thirteen immutable Core releases were restored, the Quake 4 seven-library native hashes matched provenance, and APK/native 16 KB alignment checks passed.

Device acceptance: **user-confirmed working state and visible cursor**. On 2026-12-28 the user reported that the current Quake 4 version works and the in-game cursor is visible. The current repository release pair is OAgin 0.5.116 / Quake 4 Core #364 (run 52170104855). This supersedes the earlier pending status for basic launch and cursor visibility.

The report does not include an individual touchscreen-event trace or a separate audio test result. Cursor visibility must not be treated as proof that every menu hit-test or touch-to-click action was validated; retain those as separate checks only if a remaining device problem is observed.


## Package workflow #1263 regression result and correction

Package run [#1263](https://github.com/Lacee5210/OAgin/actions/runs/52181118103) stopped at the clean-source regression suite, before Android SDK setup, Core artifact restoration or APK assembly. The suite ran 630 tests: 627 passed, 2 skipped and 3 failed. The failures were stale assertions only: the DOOM 3 BFG packaging contract still expected Quake 4 Core #341 / run 52116028234, and two version tests still expected versionCode 123. The active package manifest correctly selects Quake 4 Core #364 / run 52170104855 and OAgin 0.5.116 / versionCode 124.

The expected Core ID and versionCode assertions have been corrected in the regression suite. Production runtime code, APK inputs, all thirteen Core run IDs, and the `engine=package` selector remain unchanged. The next package run must pass the full source gate before restoring immutable artifacts and assembling the APK. No native engine build is required.
