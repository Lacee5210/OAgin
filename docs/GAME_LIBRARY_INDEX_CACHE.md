# Game library asynchronous indexing and persistent cache

## Catalogue visibility contract

The Library tab shows only game profiles whose required data signatures were positively detected in the latest library index. A supported title, a registered engine, an installed Core, or an empty directory is not sufficient to make a game visible.

- The shared `OAgin/Games` root is created with no built-in per-game placeholders.
- A successfully installed Engine Core provisions only the game-data directories declared by its verified runtime manifest or the existing legacy engine mapping.
- Provisioning a directory does not create a game catalogue entry.
- A game appears only when the scanner finds its required game-data signature and records a positive `GameDetectionResult`.
- Ambiguous or incomplete data remains hidden from the installed-game list until the user supplies a complete, unambiguous installation.
- Removing required files and running **SCAN LIBRARY** removes the corresponding game from the visible list.

This visibility filter is applied at the Library rendering boundary. Canonical supported-game metadata remains available to engine adapters, import validation and profile migration; it is not treated as proof of installation.

## Persistent index

OAgin loads a compressed persistent index from its app-private cache during startup. If the cache matches the current source fingerprint, cached file entries and detected game profiles are restored without walking the disk or SAF tree.

- If there is no usable cache, the index is rebuilt on the existing background executor.
- `onResume()` checks a small source fingerprint and reuses the saved index. It does not recursively scan the game folders on every resume.
- **SCAN LIBRARY** explicitly forces a new walk and updates the saved index. Use it after copying or deleting files externally.
- A source fingerprint change invalidates the cache automatically.
- The scanner stores file metadata and URIs only. It does not decompress commercial PK3/WAD/PAK files during catalogue detection.
- The cache is private to OAgin and does not replace per-game/profile staging directories.

## Runtime readiness and UI responsiveness

Runtime package inspection is performed once per registered engine on a background executor. The result is cached by engine ID and reused by Library, Mods and game-details views. Launch adapters still perform their own final validation before native startup; a UI cache never bypasses launch safety checks.

## Validation

Regression coverage must verify that a provisioned-but-empty directory does not create a visible game, a complete required-file signature does, and a forced scan removes a game after its required data is removed.


## Shared engine/game launch-stage cache

The library index cache and launch-stage cache are separate layers. The first avoids rescanning unchanged directory trees; the second avoids copying the same user-provided archives into app-private runtime storage on every Play action.

- Persistent stage sessions are scoped by engine ID, game ID and profile ID.
- The common `FileStager.stageEntriesCached()` path is used by GZDoom, Chocolate Doom, uHexen2, Serious Sam, FTEQW, ioquake3, DOOM 3 BFG, dhewm3, QuakeSpasm, Quake 4, Yamagi, Q2REPRO, Xash3D and ABI v1 Core plugins.
- Cache identity includes each source URI, destination relative path, source byte size and source last-modified timestamp. File URIs use filesystem metadata; content URIs must expose size and `DocumentsContract.Document.COLUMN_LAST_MODIFIED`.
- On every launch OAgin recomputes source metadata and confirms each cached private file exists, is readable and has the expected size. A source change, missing staged file, invalid manifest or metadata change forces a fresh copy.
- If a provider does not expose a trustworthy size and modification time, OAgin deliberately bypasses the cache rather than risk stale data.
- Cache misses replace only the known staging roots (`game`, `game-incoming`, and `mods`) in that per-profile session. Save/configuration areas such as `user_files` are not cleared.
- Engine adapters keep their final per-engine readiness and launch validation. This cache does not skip SHA/ELF Core verification or claim that a native engine process remains resident after Android closes its Activity.
- OpenJK's existing validated base-directory reuse and Outlast's existing whole-tree validation/reuse paths remain intact.

The app log records `FILE_STAGING_CACHE_HIT`, `FILE_STAGING_CACHE_MISS`, `FILE_STAGING_CACHE_BYPASS` and cache persistence failures. This makes cache behavior auditable from `OAgin/Logs/oagin.log`.
