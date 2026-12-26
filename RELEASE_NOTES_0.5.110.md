# OAgin 0.5.110

- Pairs the Quake 4 APK-owned ARM64 native libraries with the independently installed Quake 4 Engine Core from run #51957578002.
- Resolves the APK/Core provenance split that causes `Quake 4 library SHA-256 mismatch: libquake4.so` when a newer Core is installed with an older OAgin APK.
- Uses the existing verified Quake 4 Core Release; this is a package-only APK rebuild. No Quake 4, DOOM 3 BFG, RTCW or other engine is recompiled.
- Keeps fail-closed native SHA-256, AArch64 ELF, dependency and 16 KB alignment verification enabled.
- App version: 0.5.110 / versionCode 118.
- Device-side menu, touch, single-player and audio smoke testing remain required after installation.
