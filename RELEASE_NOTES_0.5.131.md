# OAgin 0.5.131 — Jedi Outcast Multiplayer native startup diagnostics

- Added native JK2MV console logging into OAgin Logs/oagin.log and Android logcat.
- Added JK2MV startup milestones and Android fatal-signal/fault-address records.
- Added SDL Surface lifecycle and dimensions diagnostics.
- Rebuilt only the OpenJK/JK2MV ARM64 Core; all other Engine Core Releases were preserved.
- Reused all thirteen verified Engine Core archives in the package-only APK build.
- Clean source suite: 675 passed, 2 skipped.
- Android host/JUnit task: successful.
- Fourteen-runtime SHA-256 inventory, ELF/dependency closure, APK provenance and 16 KB ELF/ZIP alignment checks: successful.

Native Core: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53203225980 (SHA-256 a59953dc1572bec879c00340b2f2238c8a3055c9143ba1a396461342d1441b8e).

APK Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-53204641225
APK: https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53204641225/OAgin-v0.5.131-Android-ARM64-debug.apk
Size: 220,293,551 bytes
SHA-256: 06649dd734aab01de17a1d299730598a7fb4fa81682c464e9909fd20398c3456
Checksum sidecar: https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53204641225/OAgin-v0.5.131-Android-ARM64-debug.apk.sha256

The APK is an integration prerelease, not a physical-device-verified fix. Install over the affected profile and inspect the new JK2MV native markers in oagin.log before confirming menu, server browser and server-join operation. Stable/latest release was not modified.
