# OAgin 0.5.111

- Updates the APK-owned Quake 4 ARM64 native-library set to match the independently published Quake 4 Engine Core from run #52003219231 (Core #341).
- Addresses the `Quake 4 library SHA-256 mismatch: libquake4.so` shown when the earlier OAgin 0.5.110 APK is paired with the newer Quake 4 Core.
- This is a package-only APK rebuild. The Quake 4 Core #341 was already independently compiled and published; no Quake 4, DOOM 3 BFG, RTCW or other engine is recompiled during APK assembly.
- Preserves fail-closed native SHA-256, AArch64 ELF, dependency and 16 KB alignment verification.
- App version: 0.5.111 / versionCode 119.
- Device-side menu, touch, single-player and audio smoke testing remain required after installation.
