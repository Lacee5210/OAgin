# OAgin 0.5.88

- Corrects the FTEQW Android post-config manifest execution path. The launch manifest's `gl_screenangle 0` and `sys_orientation landscape` overrides now run after user configuration and queued startup commands even when FTE does not reload the config search paths.
- Rebuilds only the FTEQW ARM64 native runtime with Android NDK 28.2.13676358. Previously verified Core artifacts for all other engines are reused.
- Includes the FTEQW runtime in the versioned ARM64 APK so the installed package uses the corrected `libftedroid.so`.
- App versionCode: 96. App versionName: 0.5.88.
- FTEQW Core Release [oagin-engine-fteqw-50855475550](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50855475550) is published. Its 8,740,474-byte ARM64 archive has SHA-256 `b331c97b24a1de5f19f3329e28aae1e29ab487392e7efe438c62909bdfb85987`; the matching sidecar passed the publisher's integrity check. The combined 0.5.88 APK package-only verification is still pending.
- Physical-device acceptance remains pending until classic Quake and a Quake I mission pack both display the menu, HUD and in-game view upright in landscape. A successful CI build is not a substitute for this device test.

Technical root-cause and acceptance details: [FTEQW orientation validation](docs/VALIDATION_FTEQW_ORIENTATION.md).
