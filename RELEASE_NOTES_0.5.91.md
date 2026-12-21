# OAgin 0.5.91 — storage cleanup and Core management

- Automatically removes obsolete downloaded OAgin APK installers and abandoned partial downloads from the app-private update directory after startup. Other private files and all shared-storage content are left untouched.
- Automatically removes every inactive Engine Core version after a verified update, except for a native Core still loaded in the current process. The remaining old build is removed on the next cold start after its native libraries have been released.
- Removes abandoned Core `.installing-<build>` staging directories during startup cleanup. Cleanup is fail-safe when an engine's active pointer or installation metadata is invalid.
- Adds a user-confirmed **REMOVE CORE** action to the Core Store. A loaded Core cannot be removed until OAgin is restarted.
- Core removal deletes only the selected engine package. Imported game data, profiles, mods, settings, configuration and saved games are preserved.
- Simplifies the app header to show only **OAgin** and the current version. The terminal/protocol tagline and ARM64 header label are removed.
- Bumps the app to versionCode 99 / versionName 0.5.91.
- This is an application-only package update. All previously verified ARM64 engine Core artifacts are reused; no native engine is rebuilt.
