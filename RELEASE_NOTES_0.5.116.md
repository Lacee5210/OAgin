# OAgin 0.5.116

- Synchronizes the APK-owned Quake 4 ARM64 native libraries with installed Quake 4 Engine Core #364 (workflow run 52170104855).
- Fixes the `libquake4.so` SHA-256 readiness mismatch caused by pairing the earlier OAgin 0.5.115 APK / Core #355 with the newer installed Core #364.
- Preserves fail-closed SHA-256, AArch64 ELF, dependency and 16 KB alignment verification.
- Reuses the independently built Quake 4 Core #364 and all other twelve verified Engine Core Releases; this is a package-only APK rebuild and recompiles no engine.
- App version: 0.5.116 / versionCode 124.
- Physical-device confirmation of Runtime Info, title-menu/touch activation, single-player gameplay and audible audio is still required after installation.
