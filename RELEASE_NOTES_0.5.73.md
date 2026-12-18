# OAgin 0.5.73

## New feature: automatic game-data folders for downloaded Cores

- After a Core is downloaded, SHA-256 verified and activated, OAgin creates the user-facing game-data directory or directories associated with that engine.
- ABI v1 Core manifests may specify a `libraryDirectory` for each game and staging subfolders. Legacy Cores may specify `gameDataDirectories`; otherwise OAgin applies known mappings, including `Outlast/` and `DOOM 3 BFG Edition/base/`.
- Already-installed Cores are also checked on first launch after this update, so the new folders do not require a second Core download.
- Creation is idempotent and does not remove or overwrite existing user files. Unsafe paths and symbolic links are rejected.
- The app uses the public `OAgin/Games` folder with user-approved all-files access, or a saved writable SAF game folder as a fallback. If neither is writable, the Core remains installed and the app reports that folder setup is pending.

## Packaging and engine separation

- versionCode: 81
- versionName: 0.5.73
- This is an application/storage-only release. Previously verified ARM64 Engine Core archives are reused; no engine-native rebuild is required.
- Original commercial game files are not included in the APK or Core downloads.
