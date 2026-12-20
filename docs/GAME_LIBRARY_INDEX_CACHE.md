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

## Installed-game catalog visibility

The static `GameCatalog` remains the source of supported game definitions and detection signatures; it is not itself the visible library. The visible library is now the intersection of:

1. a detected game-data signature in the scanned user library; and
2. at least one compatible engine whose Android runtime/Core status has completed verification and is ready.

Core-created empty folders are intentionally ignored by detection and do not produce game cards. Installing a Core creates its required destination folder(s), but the title remains hidden until actual game files are copied in and detected. Ambiguous signatures also remain hidden until their folder context identifies a supported title. The Mods tab uses the same installed-game list so it cannot create profiles for catalog-only or missing-data titles.

A Core install or source rescan invalidates the relevant runtime/library snapshots. The title appears after detection and engine readiness have both completed; it is not shown merely because a Core or folder exists.

## Persistent game-launch staging cache

The asynchronous index cache above avoids repeating the recursive source-folder scan. OAgin 0.5.85 adds a second, per-profile cache in the existing app-private FileStager session for standard engine launch paths:

- Cache identity includes each staged relative path, source URI, provider-reported source size and modification time, plus the timestamp/revision of the last explicit game-library scan.
- A cache hit checks that the full expected file list still matches and that each private staged target remains inside the profile directory with its recorded size and last-modified time. It returns the existing paths instead of copying multi-gigabyte WAD/PAK/PK3/PK4/RES/GRO files again.
- A miss stages into a private transaction directory. Only file paths owned by the previous cache manifest are backed up/replaced/removed. Unmanaged files written by an engine into the same game folder are preserved. The new manifest is committed last; on failure the previous cached files are restored.
- Legacy launch cleanup calls recognize cache-managed roots and do not delete them immediately after the Activity hand-off. Savegames, screenshots, writable user directories and engine configuration folders remain separate from the staged retail-data payload.
- An explicit **SCAN LIBRARY** refresh changes the scan revision and forces source revalidation. External changes within the same URI do not always change SAF/provider metadata, so users should scan after adding, replacing or deleting files externally.

The common staging cache is used by GZDoom, Chocolate Doom, uHexen2, Serious Sam, FTEQW, ioquake3, DOOM 3, DOOM 3 BFG, QuakeSpasm, Quake 4, Yamagi, Q2REPRO, Xash3D and compatible ABI v1 Core plugins. OpenJK retains its dedicated persistent `base/` profile reuse path; Outlast retains its separate validated Linux-installation handling while using the shared cache for first-time/private SAF staging. Native libraries are already loaded once per engine Core/process by the Core loader where applicable. Android can recreate an isolated engine process at any time, so OAgin does not claim that a native process remains resident between launches; the persistent cache avoids repeated data staging and Core re-verification within the same process, but still honours Android's process lifecycle.
