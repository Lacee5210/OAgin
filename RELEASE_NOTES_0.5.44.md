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
