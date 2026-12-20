# OAgin 0.5.85

## Installed-game library

- The Game Library no longer displays every title in the static support catalog.
- A title appears only after OAgin detects its actual game-data files and at least one compatible Android engine/Core is verified and ready.
- Installing an Engine Core creates only that engine's required data folder(s). Empty placeholder directories remain hidden and are not treated as installed games.
- The Mods tab now uses the same installed-game list.

## Launch and data cache

- Added a persistent per-profile cache for game data staged by supported engine launch paths.
- Unchanged game packages are reused instead of copied into private storage on every launch.
- Cache identity uses source URI, size, last-modified metadata and the most recent explicit library scan revision.
- Cache updates use a private transaction directory and roll back to the previous staged payload if an update fails.
- Existing user saves, screenshots and writable engine configuration directories remain outside the game-data cache.
- The existing verified Core loader continues to reuse already loaded native libraries within a running process.

## Visual refresh

- Updated the interface to a minimal sci-fi/cyberpunk style with deep navy surfaces, ion-cyan actions, restrained violet accents and cleaner outlined panels.
- Kept the Library, Cores, Mods and Settings workflows intact.

## Compatibility and validation

- Application target: versionCode 93 / versionName 0.5.85.
- No native engine source or binary is rebuilt for this app-only update.
- Android CI, final APK verification and physical-device validation are required before publication.
