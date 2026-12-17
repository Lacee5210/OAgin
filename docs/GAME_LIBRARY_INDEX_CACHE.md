# Game library asynchronous indexing and persistent cache

## Previous behavior

The recursive OAgin/Games and SAF folder walks already ran on a background executor, but MainActivity.onResume() started a new full scan every time OAgin returned to the foreground. This meant returning from a game, switching away and back, or revisiting Android settings could repeat the same walk and reclassify the same file list.

A full scan can visit up to 50,000 entries at a maximum depth of 16. Although it does not decompress game archives, repeated directory/provider access and rebuilding a large in-memory list can create substantial storage I/O, allocation and garbage-collection pressure.

## Current behavior

- OAgin loads a compressed persistent index from its app-private cache during startup.
- If the cache matches the current source fingerprint, the cached file entries and detected game profiles are restored without walking the disk or SAF tree.
- If there is no usable cache, the index is rebuilt on the existing background executor. The UI remains interactive, and the Library tab displays a background scan status.
- onResume() now checks a small source fingerprint and reuses the saved index. It does not automatically recurse through the game folders on every resume.
- The **SCAN LIBRARY** action explicitly forces a new walk and updates the saved index. Use it after copying or deleting files with an external file manager.
- A source fingerprint change invalidates the cache automatically. It includes all-files permission state, the selected SAF tree URI and read-grant state, plus the saved manual-file URI list.
- The index is stored as a bounded GZIP JSON file under files/oagin/cache/. Corrupt, oversized or incompatible cache data is ignored and rebuilt on a worker thread.
- The scanner continues to store only file metadata and URIs. It does not open/decompress commercial PK3/WAD/PAK files during catalog detection.
- The cache is private to OAgin and does not replace the per-game/profile FileStager staging directory.

## Freshness and permissions

External changes to the contents of the same public folder or SAF tree do not change the source URI/permission fingerprint. This is intentional: it avoids an expensive directory walk each time OAgin resumes. Press **SCAN LIBRARY** after changing the game library outside OAgin.

Changing or revoking the SAF grant, selecting another SAF tree, changing the manual-file selection, or granting/revoking all-files access changes the source fingerprint and triggers a new scan. A scan already in progress compares the fingerprint again when it completes and schedules one follow-up only if the source state changed during that scan.

## Runtime readiness checks and UI responsiveness

The library view also displays runtime package status. A single status inspection can hash multiple native libraries and inspect APK assets, so it must not run while Android is building the game list. OAgin now collects the status of each registered engine once on a separate background executor, stores the result by engine ID and reuses it when the Library, Mods and game-details views render.

The Library, Mods and game-details views reuse this per-engine background status snapshot; the Mods profile controls no longer invoke each adapter's native status inspector while constructing a view. A single status refresh updates both Library and Mods when either tab is visible.

The launch path still has a strict runtime gate. It uses the cached readiness result before starting the game; the engine's own adapter performs its final validation at launch. Detailed diagnostics are collected on a worker before the dialog is shown. Thus moving the status checks off the UI thread does not relax engine readiness requirements.
