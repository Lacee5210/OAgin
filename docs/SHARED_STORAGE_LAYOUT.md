# OAgin shared Android storage

## Purpose

OAgin creates a user-visible game library at the root of Android shared storage, beside folders such as `DCIM`, `Download` and `Documents`. On a typical primary-storage device this path is:

```text
/storage/emulated/0/OAgin/
```

The implementation uses Android's all-files-access special permission on Android 11 and later. The user must explicitly approve it in Android Settings. OAgin does not try to silently bypass this system gate.

## Directory structure

Immediately after shared storage setup, OAgin creates only the library and diagnostics roots:

```text
OAgin/
├── .nomedia
├── README.txt
├── Games/
│   └── .nomedia
└── Logs/
    ├── oagin.log
    └── oagin.previous.log   # present after log rotation
```

Per-game directories are **not** pre-created from the full catalog. After a matching Engine Core has been downloaded, verified and activated, `CoreGameDirectoryProvisioner` creates only that Core's declared game-data directory or directories under `Games/`. Examples:

```text
OAgin/Games/
├── Quake 4/q4base/             # after the Quake 4 Core is installed
├── DOOM 3 BFG Edition/base/     # after the BFG Core is installed
└── Outlast/                    # after the Outlast Core is installed
```

These directories are empty placeholders until the user copies in game files they are entitled to use. A folder's existence never means that a game is installed, and it does not create a catalog entry. OAgin shows a title only when its required game-data signature is detected and at least one compatible Android engine/Core is verified and ready. OAgin does not download, ship, unpack or populate commercial game content.

## Automatic discovery and engine staging

When all-files access is available, the app recursively scans `OAgin/Games` with a maximum depth of 16 and up to 50,000 entries. Symbolic links are ignored and canonical paths are checked to remain inside the OAgin game library. This scan runs alongside the previously selected Storage Access Framework (SAF) folder and manually selected files.

The scan is performed on a worker thread. OAgin persists a compressed metadata index in its app-private cache and reuses it on later launches and foreground resumes. It does not recursively re-read the same directories every time the app resumes. The index is invalidated when shared-storage access changes, the SAF tree or its read grant changes, or the manually selected file list changes.

Files copied or deleted externally inside the same folder do not change the source URI or permission fingerprint. After changing files with a file manager, use **SCAN LIBRARY** to refresh the index. The manual scan also updates the persistent cache. The library scan does not decompress or inspect commercial archives; it uses path and filename metadata only.

The shared folders are the user-facing source library, not the native engine working directory. Before starting an engine, FileStager copies selected game data into OAgin's app-private per-game/profile staging folder. The persistent launch cache reuses that staged payload on later launches for the same profile when the source URI list, source metadata and explicit library-scan revision still match. When a source changes, replacement files are built in a private transaction directory and only the paths owned by the previous cache manifest are swapped after the copy completes. Unmanaged files written by the engine into the same game directory are preserved; on failure, previous cached files are restored. This keeps native adapter path assumptions and profile separation intact.

The directory names preserve important detection context:
- `Jedi Knight II` and `Jedi Academy` remain separate title-parent folders. Their `GameData/base/assets0.pk3` data is therefore distinguishable by the current folder-based Jedi inspector.
- `Quake/rogue` and `Quake II/rogue` distinguish the two similarly named mission-pack folders.
- Other folders mirror the current GameCatalog's primary relative paths.

## Permission behavior

- Android 11/API 30 and newer: the app shows a one-time explanation and opens the app-specific **Allow access to manage all files** system setting. OAgin creates/scans the public folder only after `Environment.isExternalStorageManager()` returns true.
- Android 10/API 29: the modern all-files access flow is unavailable to this app target. The original SAF folder picker and manual file picker remain available.
- Permission declined or later revoked: existing SAF imports and manual file references remain available. Automatic `/storage/emulated/0/OAgin` scanning pauses until permission is granted again. The Settings page provides a way to reopen system settings or re-check/create the layout.

All-files access is high-risk and Google Play restricts it to qualifying core use cases. This permission request may require a SAF-only build or a different distribution route when publishing through Google Play. A successful APK build does not itself establish Play policy eligibility.

## Diagnostic log

The primary log is:

```text
/storage/emulated/0/OAgin/Logs/oagin.log
```

Each event is appended with a local timestamp, level and event identifier. The app records lifecycle start/exit, permission and folder setup, library scan counts/errors, staging start/success/failure, engine/game/profile launch requests, Java-side launch errors and uncaught Java exceptions. A 5 MiB rotation renames the current file to `oagin.previous.log` before a new log is started.

Before shared access is granted, the logger writes to the app-private fallback `files/oagin/Logs/oagin.log`. When access becomes available, it appends the fallback contents to the public log and removes the fallback after a successful copy.

This is an application-side Java diagnostic log. It cannot guarantee capture of a native crash signal, native process termination or output emitted only by SDL/C/C++ code. Android logcat remains necessary for native engine crash investigation.

## Implementation boundary

The feature touches only the application Java layer, Android manifest, tests and documentation. It does not rebuild or replace any of the eleven native engine artifacts. All engines continue to receive app-private filesystem paths via their current adapters.

See [Game library asynchronous indexing and persistent cache](GAME_LIBRARY_INDEX_CACHE.md) for the cache format, source invalidation and scan lifecycle.

## Folders added by Engine Core downloads

The initial folder tree above contains no per-game placeholders. After a Core is successfully installed, OAgin creates only its game-specific folder(s) from the verified Core manifest. These folders remain invisible in the game library until actual game files are detected. Examples include:

```text
OAgin/Games/
├── Outlast/
├── DOOM 3 BFG Edition/
│   └── base/
└── Need for Speed Most Wanted/
```

These are folder-only placeholders: the Core download never includes or extracts commercial game files. Copy the complete game-data layout you legally own into the created folder. ABI v1 Cores can provide an exact `libraryDirectory` and staging subfolders; legacy Cores use their manifest declaration or OAgin's known engine folder mapping.

On Android 11+, public-root creation requires the existing user-approved all-files access. Where that permission is not available, OAgin can create the same relative folder paths in a previously selected SAF tree with a persisted write grant. Without either writable destination, the Core remains installed and the folder status is shown as pending; OAgin retries when access becomes available.
