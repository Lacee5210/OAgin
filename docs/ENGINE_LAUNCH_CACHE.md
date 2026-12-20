# OAgin shared engine/game launch-stage cache

## Scope

OAgin already maintains a compressed game-library index and a background engine-readiness snapshot. The launch-stage cache adds the missing shared layer: it avoids copying unchanged user-provided game archives and enabled mod files into private runtime storage on every Play action.

The cache is owned by the base APK, not by an individual Engine Core. It therefore applies across compatible legacy adapters and ABI v1 plugin adapters without rebuilding native engine artifacts.

## Cache identity and validation

The cache is private to a persistent session scoped by engine ID, game ID and profile ID. Its source fingerprint contains, in order, each selected file's source URI, destination relative path, source name, source byte size and source last-modified timestamp.

For `file://` sources the timestamp and size come from the filesystem. For `content://` sources the provider must expose `OpenableColumns.SIZE` and `DocumentsContract.Document.COLUMN_LAST_MODIFIED`. If metadata is unavailable, OAgin bypasses the cache and performs the normal validated staging operation. It does not treat an unchanged URI as proof that the document's contents are unchanged.

On a candidate cache hit OAgin also checks that every staged path stays within the private session, has no symbolic-link component, is a readable regular file and has the expected source/staged size. The cache manifest is versioned, bounded, and written to a temporary file before it is renamed into place.

## Cache miss and preservation boundaries

A cache miss removes only the explicitly managed staging roots `game`, `game-incoming` and `mods` in the current engine/game/profile session, then invokes the original `FileStager.stageEntries()` transaction. Persistent save/configuration directories such as GZDoom `user_files` are not removed. A failed stage or launch still follows the adapter's existing error path and cleans only the known transient staging roots.

The common cache is used by GZDoom, Chocolate Doom, uHexen2, Serious Sam, FTEQW, ioquake3, DOOM 3 BFG, dhewm3, QuakeSpasm, Quake 4, Yamagi, Q2REPRO, Xash3D and ABI v1 Core plugins. OpenJK keeps its existing verified base-directory reuse. Outlast keeps its existing complete-tree validation and reuse.

## Security and runtime boundary

A cache hit only avoids redundant document copying. It does not bypass engine/Core readiness checks, the final game-data checks in the engine adapter, SHA-256/ELF verification when loading a Core, or the transactional Core installer. Cache entries are invalidated by changed source metadata or missing/changed staged files.

OAgin does not keep native game processes alive in the background merely to simulate a warm launch. Android still creates the selected engine Activity/process as required. The optimization removes repeated source-file staging work and complements the existing in-process engine-readiness cache; native initialization and physical gameplay remain separate validation points.

## Diagnostics

The app log records `FILE_STAGING_CACHE_HIT`, `FILE_STAGING_CACHE_MISS`, `FILE_STAGING_CACHE_BYPASS`, `FILE_STAGING_CACHE_SAVED` and cache save/invalidation failures.
