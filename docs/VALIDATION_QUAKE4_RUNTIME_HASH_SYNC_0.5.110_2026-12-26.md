# Quake 4 APK/Core SHA-256 pairing — OAgin 0.5.110

Date: 2026-12-26
Affected device APK: OAgin 0.5.109-debug / versionCode 117
New Quake 4 Engine Core: run 51957578002 / Release `oagin-engine-quake4-51957578002`
Paired APK target: OAgin 0.5.110 / versionCode 118

## Device report

The supplied OAgin 0.5.109-debug screenshot reports:

```text
Data: Signature found (Quake 4/q4base/pak001.pk4)
Runtime: Runtime not ready; Quake 4 library SHA-256 mismatch: libquake4.so
```

The retail data signature is detected. The failure is the native-library provenance gate, not evidence that the game-data signature is missing or that the Quake 4 engine has started.

## Cause

`Quake4RuntimeStatus.verifyNativeLibraries()` reads `nativeLibrarySha256` from the currently active installed Core's runtime manifest and compares every required library with the extracted APK files in `ApplicationInfo.nativeLibraryDir`. This is intentionally a byte-for-byte contract: the APK and the active Quake 4 Core must contain libraries from the same native build.

The screenshot shows APK version 0.5.109 / versionCode 117. That APK was packaged with Quake 4 Core run 51932001523. A newer Quake 4-only native build subsequently completed successfully as run 51957578002 (#329), and its standalone ARM64 Core Release contains both the 769,044,304-byte archive and its SHA-256 sidecar. Installing that newer Core alongside the older APK creates the exact APK/Core version split that this check is designed to reject. The screenshot does not expose the active Core build ID or the two hash values, so the exact installed Core cannot be inferred from the image alone; nevertheless, the source contract and build chronology make this version split the primary diagnosis.

## Correction

The package manifest is updated to Quake 4 run 51957578002, and the matrix selects `engine=package`. The app version advances to 0.5.110 / versionCode 118. The package workflow must restore and verify all thirteen existing Core Releases, including Quake 4 #51957578002, then build the APK with those exact libraries. No native engine build is selected. The native hash comparison remains enabled and unchanged.

## Required CI acceptance

- Full Python regression suite and Quake 4 Android host/JVM tests pass.
- The package workflow validates the thirteen run IDs and downloads the new Quake 4 archive plus checksum.
- The seven Q4 ARM64 libraries pass exact runtime-manifest SHA-256, ELF, dependency and 16 KB checks.
- The combined APK is assembled with the same seven library bytes and passes APK/native/DEX and 16 KB alignment verification.
- Stable APK v0.5.110 and its SHA-256 sidecar are published only after those checks pass.
- The isolated engine selector reports `engine=package`; no engine-native build job runs.

## Device acceptance after publication

Install OAgin 0.5.110, then make sure Quake 4 Core run 51957578002 is the active installed version in CORES. Reopen Quake 4 Runtime Info. The `libquake4.so` mismatch must be gone before checking the title/menu, touch input, single-player launch and actual audio playback. A successful package workflow is not a physical-device gameplay test.


## Device update — 2026-12-26

The supplied follow-up `oagin.log` confirms OAgin 0.5.110-debug / versionCode 118, active Quake 4 Core #51957578002, successful Core content verification and successful loading of the APK-owned `OQ4Cxx`, `SDL3` and `quake4` libraries. The launch is no longer blocked by the earlier `libquake4.so` mismatch. Full device details and remaining acceptance gates are recorded in [VALIDATION_QUAKE4_DEVICE_0.5.110_2026-12-26.md](VALIDATION_QUAKE4_DEVICE_0.5.110_2026-12-26.md).

## Superseding update — Quake 4 Core #341 and OAgin 0.5.111

After the 0.5.110/#329 pairing documented above, isolated native build #341 (run 52003219231) produced and published a newer Quake 4 Core. The newly supplied 0.5.110-debug screenshot again reports a `libquake4.so` mismatch. The 0.5.110 APK still embeds the #329 library bytes, so it must not be paired with Core #341. The repository has now selected Core #341 and requested a package-only OAgin 0.5.111 / versionCode 119 rebuild. See [the 0.5.111 synchronization record](VALIDATION_QUAKE4_RUNTIME_HASH_SYNC_0.5.111_2026-12-26.md). Package and device verification are pending; the native hash guard remains unchanged.
