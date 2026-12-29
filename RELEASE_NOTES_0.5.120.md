# OAgin 0.5.120

## Quake 1 Android landscape orientation fix

- Fixes the FTEQW renderer platform guard: `#ifdef ANDROID` is replaced by `#if defined(__ANDROID__)`, matching the Android NDK platform macro.
- Forces the effective FTEQW screen angle to 0 degrees on Android across the OpenGL and software renderer's 2D and 3D paths, even when a saved `gl_screenangle` value is non-zero.
- Preserves the original desktop behavior by continuing to read the user CVar outside Android builds.
- Adds a compile-and-run regression test for Android and desktop macro configurations.
- Rebuilds only FTEQW ARM64 Core #52574593677. Quake 4, GZDoom, DOOM 3 BFG and the other previously verified Engine Cores are reused unchanged.
- The package-only workflow restores all fourteen verified ARM64 engine runtimes; all native-library provenance, dependency, ELF and 16 KB alignment checks pass.
- Source regression suite: 658 passed, 2 skipped. Quake 4 Android host unit tests passed.
- App version: **0.5.120** / versionCode **128**.

## Downloads and verification

- Stable release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.120
- APK: [OAgin-v0.5.120-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.120/OAgin-v0.5.120-Android-ARM64-debug.apk)
- APK SHA-256: `f34540a8591cf7a5e3d47982676645c8255058f2287af7d17c05ce9ef1125fe1`
- FTEQW Core: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52574593677
- FTEQW Core SHA-256: `1e36f508f99babd703a8d696ebdce07214ceb75036bab2d528656f342ee79722`
- FTEQW-only build: https://github.com/Lacee5210/OAgin/actions/runs/52574593677
- Package-only APK verification: https://github.com/Lacee5210/OAgin/actions/runs/52575304329

## Device validation

CI and APK verification establish that the corrected Android native branch was built and packaged; they do not prove physical-device rendering. Install 0.5.120, force-stop OAgin, cold-launch classic Quake and verify that the menu, HUD and 3D world are upright in landscape. The physical-device acceptance status remains **pending** until this test is confirmed with a new screenshot and `oagin.log`.
