# Quake 4 APK/Core native SHA-256 pairing — validation record

Date: 2026-12-26
Affected app: OAgin 0.5.108-debug / versionCode 116
New Quake 4 Core: run 51932001523
Planned paired app: OAgin 0.5.109 / versionCode 117

## Device report

The supplied Quake 4 dialog reports:

```text
Data: Signature found (Quake 4/q4base/pak001.pk4)
Runtime: Runtime not ready; Quake 4 library SHA-256 mismatch: libquake4.so
```

This shows that OAgin found the primary retail data signature. It does not show that the full retail 1.4.2 package set was validated or that the engine started.

## Source-level contract

`app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java` reads `nativeLibrarySha256` from the active installed Quake 4 Core runtime manifest. It then hashes each expected library from `context.getApplicationInfo().nativeLibraryDir`. This is the extracted JNI library directory of the installed APK.

Both `app/build.gradle` and `quake4-runtime/build.gradle` set `useLegacyPackaging = true` and retain native debug symbols. The standalone Quake 4 build writes its seven ARM64 libraries and their SHA-256 hashes into the Core provenance manifest. Consequently, the APK's extracted Quake 4 library files and the active Core manifest must be built from the same native artifact set.

## Build chronology and likely cause

- OAgin 0.5.108 (versionCode 116) was published before the new Quake 4-only run.
- Quake 4 run [#51932001523](https://github.com/Lacee5210/OAgin/actions/runs/51932001523) subsequently completed its native build, native verification and Core packaging successfully.
- The corresponding Core Release is [oagin-engine-quake4-51932001523](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-51932001523).
- Before synchronization, `.oagin-engine-artifact-runs.json` still selected Quake 4 run 51810279726 for APK assembly.

The screenshot does not expose the installed Core build number or actual/expected hash values. Therefore it cannot prove the exact two versions currently installed. The APK/Core version mismatch is nevertheless the primary source-supported explanation: the APK predates the newer Core while runtime status compares their binary hashes.

## Correction

The package-only request updates the engine artifact manifest to Quake 4 run 51932001523, sets `.oagin-build-engine-matrix` to `engine=package`, and advances the app to 0.5.109 / versionCode 117. The first package attempt exposed stale regression expectations for the old Quake 4 run ID and app version; these test assertions have been updated without changing any engine binaries. The verified packaging workflow restores the thirteen previously successful engine Releases and assembles a new APK. It does not run any native engine compiler.

## Device acceptance

1. Install OAgin 0.5.109.
2. In CORES, ensure Quake 4 Core run 51932001523 is the installed and active version.
3. Reopen Quake 4 Runtime Info and confirm the `libquake4.so` SHA-256 mismatch is gone.
4. Only then verify the menu, touch input, single-player launch and actual audio output.

A successful package workflow is not a substitute for this physical-device smoke test.

## Package and publication result

The package-only workflow [#51937029145](https://github.com/Lacee5210/OAgin/actions/runs/51937029145) completed successfully on 2026-12-26. Its clean-source regression suite passed 619 tests; Quake 4 Android host unit tests passed; the thirteen independently verified engine artifacts were restored; the complete ARM64 native matrix and SHA-256 attestation passed; the APK assembled; and the final APK manifest, DEX/runtime checks and 16 KB alignment verification passed.

The versioned stable release is published:

- APK: [OAgin-v0.5.109-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.109/OAgin-v0.5.109-Android-ARM64-debug.apk)
- SHA-256 sidecar: [OAgin-v0.5.109-Android-ARM64-debug.apk.sha256](https://github.com/Lacee5210/OAgin/releases/download/v0.5.109/OAgin-v0.5.109-Android-ARM64-debug.apk.sha256)
- APK SHA-256: `04299743b26280b32d0f23559681c333fbe023ff3673c6752cce6405e53f2960`
- Release page: [v0.5.109](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.109)

The matching Quake 4 Engine Core is [run 51932001523](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-51932001523). The package-only isolated workflow [#51937029226](https://github.com/Lacee5210/OAgin/actions/runs/51937029226) completed its package handoff successfully; its native build, engine publication and APK handoff steps were skipped. No engine was rebuilt during this APK correction.

Device acceptance remains outstanding: install OAgin 0.5.109 and make Quake 4 Core run 51932001523 the active installed Core, then confirm the SHA-256 mismatch is gone. Menu operation, touch input, single-player launch and actual audio playback still require physical-device smoke testing.
