# OAgin shared Android storage

## Purpose

OAgin creates a user-visible game library at the root of Android shared storage, beside folders such as `DCIM`, `Download` and `Documents`. On a typical primary-storage device this path is `/storage/emulated/0/OAgin/`.

The implementation uses Android's all-files-access special permission on Android 11 and later. The user must explicitly approve it in Android Settings. OAgin does not try to silently bypass this system gate.

## Directory structure

```text
OAgin/
├── .nomedia
├── README.txt
├── Games/       # empty until an Engine Core provisions its game folders
└── Logs/
    ├── oagin.log
    └── oagin.previous.log   # present after log rotation
```

OAgin does not pre-create folders for every supported game. After a Core is successfully installed and verified, its runtime manifest (or the known legacy engine mapping) determines which game-data directory or directories are created. These are empty placeholders only; the Core download never includes or extracts commercial game files.

A provisioned folder does not mean that a game is installed. The Library tab remains empty until the scanner detects the required game-data signature for a title. Incomplete or ambiguous data is not displayed as an installed game. Copy game files that you are legally entitled to use into the provisioned folder, then use **SCAN LIBRARY** if the external copy occurred after the cached index was created.

## Automatic discovery and engine staging

When all-files access is available, the app recursively scans `OAgin/Games` with a maximum depth of 16 and up to 50,000 entries. Symbolic links are ignored and canonical paths are checked to remain inside the OAgin game library. This scan runs alongside the previously selected Storage Access Framework (SAF) folder and manually selected files.

The scan is performed on a worker thread. OAgin persists a compressed metadata index in its app-private cache and reuses it on later launches and foreground resumes. It does not recursively re-read the same directories every time the app resumes. The index is invalidated when shared-storage access changes, the SAF tree or its read grant changes, or the manually selected file list changes.

Files copied or deleted externally inside the same folder do not change the source URI or permission fingerprint. After changing files with a file manager, use **SCAN LIBRARY** to refresh the index. The manual scan also updates the persistent cache. The library scan does not decompress or inspect commercial archives; it uses path and filename metadata only.

The shared folders are the user-facing source library, not the native engine working directory. Before starting an engine, OAgin stages selected game data into its app-private per-game/profile staging folder. This preserves existing native adapter path assumptions and profile separation.

## Permission behavior

- Android 11/API 30 and newer: the app shows a one-time explanation and opens the app-specific **Allow access to manage all files** system setting. OAgin creates/scans the public folder only after `Environment.isExternalStorageManager()` returns true.
- Android 10/API 29: the modern all-files access flow is unavailable to this app target. The original SAF folder picker and manual file picker remain available.
- Permission declined or later revoked: existing SAF imports and manual file references remain available. Automatic `/storage/emulated/0/OAgin` scanning pauses until permission is granted again.

All-files access is high-risk and Google Play restricts it to qualifying core use cases. This permission request may require a SAF-only build or a different distribution route when publishing through Google Play.

## Diagnostic log

The primary log is `/storage/emulated/0/OAgin/Logs/oagin.log`. Before shared access is granted, the logger writes to an app-private fallback and migrates it after access is granted. Native process crashes/signals are not guaranteed to appear in this Java-side log; use Android logcat for native crash diagnostics.

## Implementation boundary

The feature touches the Android Java layer, tests and documentation. It does not rebuild or replace native engine artifacts. All engines continue to receive app-private filesystem paths via their current adapters.
