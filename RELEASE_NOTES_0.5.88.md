# OAgin 0.5.88

- Corrects the FTEQW Android post-config manifest execution path. The launch manifest's `gl_screenangle 0` and `sys_orientation landscape` overrides now run after user configuration and queued startup commands even when FTE does not reload the config search paths.
- Rebuilds only the FTEQW ARM64 native runtime with Android NDK 28.2.13676358. Previously verified Core artifacts for all other engines are reused.
- Includes the FTEQW runtime in the versioned ARM64 APK so the installed package uses the corrected `libftedroid.so`.
- App versionCode: 96. App versionName: 0.5.88.
- CI, ELF/AArch64, Android dependency, 16 KB alignment, provenance and APK verification are required before publication.
- Physical-device acceptance remains pending until classic Quake and a Quake I mission pack both display the menu, HUD and in-game view upright in landscape. A successful CI build is not a substitute for this device test.

Technical root-cause and acceptance details: [FTEQW orientation validation](docs/VALIDATION_FTEQW_ORIENTATION.md).
