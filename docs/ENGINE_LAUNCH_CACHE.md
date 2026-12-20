# OAgin engine launch and game-data cache

## Scope

OAgin has two different storage optimizations:

- The game-library index cache remembers directory/file metadata so the app does not recursively scan the public library on every foreground resume.
- The engine launch cache remembers the game-data files already staged into a particular app-private engine/game/profile session so Play does not copy the same large archives on every launch.

These caches are separate. The first is a catalog/index cache; the second is a runtime input cache.

## Cache identity

The per-profile manifest `.oagin-launch-cache.json` is stored beside the staged game-data roots in OAgin's private runtime-staging session. Its source key includes:

- the explicit `libraryScannedAt` revision;
- each staged relative path;
- the source document/file URI;
- provider/file size where available;
- source last-modified metadata where available.

When a provider omits metadata, the source scan revision still provides an explicit user-controlled invalidation point: use **SCAN LIBRARY** after adding, replacing or deleting game files externally.

## Cache hit

On a cache hit, FileStager checks that the manifest describes the same complete source list and that every private staged target:

- resolves inside the current profile session;
- is a regular non-symlink file;
- still exists with the recorded size and last-modified timestamp;
- has a valid recorded SHA-256 value from the copy operation that created the entry.

If all checks pass, the adapters receive the same app-private file paths as before, and the large game archives are not copied again. The cache hit does not reopen or decompress the commercial archive contents.

## Transactional cache miss

A changed source list, scan revision, missing target or altered target metadata produces a cache miss. The new data is copied into a private transaction directory. Only files owned by the previous cache manifest are backed up/replaced/removed; unrelated files in the same game directory (including engine-written user data) remain untouched. The new cache manifest is written atomically after all file replacements. If copying, activation or manifest creation fails, FileStager rolls back the file swaps and restores the previous cached files.

The legacy `clearStagingSubdirectory()` calls are cache-aware: they do not erase roots listed by a valid launch-cache manifest. This preserves reuse across the existing engine hand-off logic.

## Engine coverage

The common cache is used for standard FileStager launch paths including GZDoom, Chocolate Doom, uHexen2, Serious Sam, FTEQW, ioquake3, Outlast private SAF staging, DOOM 3, DOOM 3 BFG, QuakeSpasm, Quake 4, Yamagi, Q2REPRO, Xash3D and compatible Core plugins.

OpenJK has a separate persistent base-directory importer and keeps that specialized behavior. Direct Outlast shared-folder access is read-only and does not create an app-private duplicate. It still avoids restaging when it reuses an existing validated private SAF copy.

## What is not cached

- Commercial game files are never copied into the APK or Core Release.
- Savegames, screenshots, engine user configuration and writable user-data paths are not part of the retail game-data staging cache.
- An Engine Core update does not overwrite staged game data or user saves.
- Native engine processes are not forced to remain alive between launches. Core native libraries are hash-verified and loaded once within their owning Android process where the Core loader is used; Android retains control of process lifetime.


The transactional operation is file-scoped rather than directory-scoped. This is deliberate: engines may create files within a game directory after import. A refresh replaces only paths explicitly owned by the launch-cache manifest and does not replace the entire `game-incoming/`, `base/`, or `mods/` directory tree.