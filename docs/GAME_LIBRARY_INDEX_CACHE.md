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
