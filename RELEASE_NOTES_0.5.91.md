# OAgin 0.5.91 — storage cleanup and Core management

- Automatically removes obsolete downloaded OAgin APK installers and abandoned partial downloads from the app-private update directory after startup. Other private files and all shared-storage content are left untouched.
- Automatically removes inactive Engine Core versions on a safe cold start after a verified update. The cleanup waits until Android reports that no secondary OAgin engine process is running and also preserves Core libraries mapped in the current process.
- Removes abandoned Core `.installing-<build>` staging directories during startup cleanup. Cleanup is fail-safe when an engine's active pointer or installation metadata is invalid.
- Adds a user-confirmed **REMOVE CORE** action to the Core Store. A Core cannot be removed while a secondary OAgin engine process is running or its native libraries are loaded in the current process.
- Core removal deletes only the selected engine package. Imported game data, profiles, mods, settings, configuration and saved games are preserved.
- Simplifies the app header to show only **OAgin** and the current version. The terminal/protocol tagline and ARM64 header label are removed.
- Bumps the app to versionCode 99 / versionName 0.5.91.
- This is an application-only package update. All previously verified ARM64 engine Core artifacts are reused; no native engine is rebuilt.
