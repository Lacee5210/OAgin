# OAgin 0.5.117

- Synchronizes the APK-owned Quake 4 ARM64 native-library set with the independently published Quake 4 Engine Core #369 (workflow run 52303574005).
- Fixes the libquake4.so SHA-256 readiness mismatch that occurs when the 0.5.116 APK, paired with Core #364, is used with the newer Core #369.
- Keeps native-library SHA-256, ELF64/AArch64, dependency-closure and 16 KB alignment verification fail-closed.
- Reuses Core #369 and the other twelve independently verified Engine Core Releases. This is a package-only APK rebuild; it does not compile Quake 4 or any other engine.
- App version: 0.5.117 / versionCode 125.
- The screenshot that prompted this update shows the 0.5.116-debug APK. The screenshot does not display the installed Core build number; Runtime Info must be checked after installing this APK to confirm the active Core is #369.
- The screenshot also shows only the primary pak001.pk4 signature. Complete Quake 4 retail 1.4.2 data validation still requires the full pak001.pk4 through pak022.pk4 set.
- Physical-device confirmation of Runtime Info, title-menu/touch activation, gameplay, audio and graphics remains required after installation.
