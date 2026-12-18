# OAgin 0.5.74

## New: in-app OAgin application updates

- Check the latest stable public OAgin GitHub Release automatically at startup, or manually from Settings.
- Download the version-matched ARM64 APK from within OAgin.
- Verify the release asset size and SHA-256 sidecar before making the APK installable.
- Verify the candidate package ID, versionName, higher versionCode and signing certificate against the installed OAgin package.
- Start Android PackageInstaller only after the user taps **INSTALL OAGIN**. Android retains the final install confirmation and unknown-source permission controls.

## Improved: dynamic Engine Core game catalogue

- Installed legacy Cores can register a catalogue entry from their verified runtime manifest even when they do not implement Core Host ABI v1.
- New and previously unknown Core engine IDs receive a readable catalogue entry and a game-data folder.
- Catalogue visibility is independent from launchability: a legacy Core still needs a compatible APK adapter or a supported ABI v1 plugin before it can launch.

## Distribution

- versionCode: 82
- versionName: 0.5.74
- Application-only update. Previously verified ARM64 Engine Core Releases are reused unchanged; no engine-native rebuild is required.
- The APK must be published as `OAgin-v0.5.74-Android-ARM64-debug.apk` with its `.sha256` sidecar.
