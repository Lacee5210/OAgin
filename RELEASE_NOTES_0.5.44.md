# OAgin 0.5.44 — Public shared game folders and diagnostic log

- Automatically creates `/storage/emulated/0/OAgin/` and its `Games/` and `Logs/` directories after the user grants Android 11+ all-files access.
- Pre-creates title-specific folders for the catalogued game families, including distinct Jedi Outcast/Jedi Academy parents and separate Quake/Quake II mission-pack paths.
- Scans the shared `Games/` directory alongside existing SAF and manual file imports.
- Keeps the established app-private per-profile staging path before native game launch.
- Saves application-side diagnostics in `Logs/oagin.log`; buffers to a private fallback until public access is granted and migrates it afterward.
- Adds Settings status/action for the shared folder and preserves the SAF-only fallback when access is not available.
- Adds tests and documentation for the directory layout, permission flow and logging boundary.
- No native engine source or independently built engine artifact is rebuilt or modified.
- All-files access is a special permission. Google Play restricts its use to qualifying core app functionality; store eligibility must be assessed separately.
- Native process crash output is not guaranteed to appear in the app-side Java log and still requires logcat.

See [Shared Android storage](docs/SHARED_STORAGE_LAYOUT.md) and [validation record](docs/VALIDATION_0.5.44.md).

## Build and verification

- Published: [GitHub Release v0.5.44](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.44).
- APK: [OAgin-v0.5.44-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.44/OAgin-v0.5.44-Android-ARM64-debug.apk) (483,614,609 bytes).
- SHA-256: `bd919bf3c2a63637e69be016bac7ba8a9d9a791e7f69af17aa51f88c81f9467d`; [checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.44/OAgin-v0.5.44-Android-ARM64-debug.apk.sha256).
- GitHub Actions: [package and verify](https://github.com/Lacee5210/OAgin/actions/runs/49117374180) passed; [Python regression suite](https://github.com/Lacee5210/OAgin/actions/runs/49117374302) passed (304 tests, 2 skipped).
- The final APK includes all eleven verified Android ARM64 runtimes (48 native libraries) and passed native-manifest SHA-256 checks and 16 KB APK ZIP alignment.
- Previously built native engine artifacts were reused; no native engine was rebuilt for this app-only release.
- Physical-device folder-permission and gameplay checks remain pending.
