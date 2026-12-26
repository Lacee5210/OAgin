# Quake 4 APK/Core SHA-256 pairing — OAgin 0.5.111

Date: 2026-12-26  
Device screenshot: OAgin 0.5.110-debug / versionCode 118  
New Quake 4 Core: run 52003219231 / isolated build #341  
Core Release: [oagin-engine-quake4-52003219231](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52003219231)  
Paired APK target: OAgin 0.5.111 / versionCode 119

## Device report

The supplied Runtime Info screen reports:

```text
Data: Signature found (Quake 4/q4base/pak001.pk4)
Runtime: Runtime not ready; Quake 4 library SHA-256 mismatch: libquake4.so
```

The game-data signature is detected. This blocker is the native-library provenance check; the screenshot does not indicate missing retail files and does not prove that the engine has started. The displayed app version is OAgin 0.5.110-debug / versionCode 118.

## Verified native Core

The isolated Quake 4 run #341 completed successfully. The build log records the pinned openQ4 source and Android patch worktree verification, the seven-library ARM64 inventory, ELF64/AArch64 architecture, SONAMEs, dependency closure and 16 KB PT_LOAD alignment. The standalone Release contains a 769,045,002-byte archive and its SHA-256 sidecar. The Core asset was published at the Release URL above.

Run #341 did not assemble a combined APK. A separate package-only build is required to pair the APK-owned JNI/SDL/native libraries with the exact native bytes from Core #341.

## Cause and correction

The repository's 0.5.110 app build and artifact manifest still paired the APK-owned Quake 4 native libraries with run 51957578002 (Core #329). Core #341 is a newer independent native build. When #341 is installed as the active Core alongside the older 0.5.110 APK, the byte-for-byte `nativeLibrarySha256` comparison is expected to reject at least the changed `libquake4.so`. The screenshot does not display the installed Core build ID or actual/expected hashes, so it does not independently prove that #341 is the active Core; the version split is the source-supported explanation for the reported state.

The correction keeps the runtime hash check fail-closed and updates only the package inputs:
- Quake 4 artifact run: 52003219231.
- All other twelve previously verified engine run IDs remain unchanged.
- App version: 0.5.111 / versionCode 119.
- Build matrix: `engine=package`; no engine-native builder is selected.

The package workflow must restore all thirteen verified Core Releases, verify the seven Quake 4 native library hashes against the #341 manifest, assemble the APK, then pass the APK-native and 16 KB alignment checks before publishing v0.5.111.

## CI acceptance

- Package workflow validates the thirteen engine run IDs; Quake 4 resolves to successful isolated run 52003219231.
- Quake 4 Release archive and SHA-256 sidecar are verified during restore.
- All seven Quake 4 libraries pass exact SHA-256, ELF, dependency and 16 KB checks.
- APK verification confirms byte-identical native libraries against the Core #341 manifest.
- Gradle app, Quake 4 runtime and native-package verification tests pass.
- Stable v0.5.111 APK and checksum are published only after those checks pass.
- No native engine build is run by the package-only workflow.

## Device acceptance

After publication, install OAgin 0.5.111 and confirm Quake 4 Core #341 / run 52003219231 is the active installed version. Reopen Quake 4 Runtime Info. The `libquake4.so` mismatch must be cleared before testing the menu, touch controls, single-player launch and actual audio playback. A successful package workflow is not evidence of physical-device gameplay acceptance. If the mismatch remains with this exact pair, collect the updated `oagin.log` and native `openq4.log` for the next diagnosis.

## Device result and audio-control follow-up — 2026-12-27

OAgin 0.5.111 on HONOR CRT-NX1 confirms that the #341 Core hash pair is valid and that the native touch path reaches `guis/menu/title.rui`, but no menu activation is recorded. The next controlled tap must target the center of a visible button; retain a screenshot because all seven logged down events have cursor X values from -57.8 to 190.4 in the 640-wide menu coordinate space. The same log shows `STREAM_MUSIC` volume 0/16 and does not include `openal-soft.log`. OAgin 0.5.112 therefore binds hardware volume keys to `STREAM_MUSIC` and warns when it remains muted; it does not force the system volume. The Quake 4 Core and all other engine artifacts remain unchanged, and the package matrix is package-only.
