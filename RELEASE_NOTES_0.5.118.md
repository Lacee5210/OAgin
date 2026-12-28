# OAgin 0.5.118

- Pairs the APK-owned Quake 4 ARM64 native-library set with the newly built and independently published Quake 4 Engine Core #391 (workflow run 52384125038).
- Updates the package artifact manifest to the exact seven-library Core from openQ4 v0.15.0; the native SHA-256, ELF64/AArch64, SONAME, dependency-closure and 16 KiB alignment checks remain fail-closed.
- Fixes the stale 0.5.117/#369 Core pairing at the source manifest level. The Core Store's newest numeric Quake 4 Core and the APK's embedded Quake 4 libraries now target the same run.
- Reuses the other twelve independently verified Engine Core Releases. This is a package-only APK build; it does not compile Quake 4 or any other engine.
- Keeps the Android Activity as owner of physical Surface size/fullscreen. Desktop-only resolution/window-mode controls are hidden on Android; the in-game Resolution Scale continues to adjust the 3D scene render target.
- App version: 0.5.118 / versionCode 126.
- CI success proves packaging and binary pairing, not visual acceptance on the target handset. Runtime Info, main-menu/touch activation, Balanced/MSAA changes, texture proportions, aspect ratio, gameplay and audio still require physical-device validation.
