# OAgin 0.5.85 — installed-game discovery, launch cache and UI refresh

Date: 2026-12-20

## Functional contract

1. An empty shared `OAgin/Games` root shows no games.
2. Installing and verifying an Engine Core provisions only its manifest-declared/legacy game-data directory or directories.
3. An empty Core-created folder does not appear in Library or Mods.
4. A game appears only when a game-data signature is detected and at least one compatible Engine Core/runtime reports ready.
5. The same visibility filter applies to the Mods profile selector.
6. A manual library scan changes the source revision and invalidates launch-data cache entries derived from the previous source inventory.
7. Unchanged source data reuses existing app-private staged files. Cache updates are file-scoped transactions: they replace only cache-owned game files, preserve unmanaged engine-written files in the same directories, and restore previous cached files if staging fails.
8. Savegames, screenshots, writable user-data roots and engine configuration are not removed by game-data cache refresh.

## Engine staging coverage

- Shared FileStager cache: GZDoom, Chocolate Doom, uHexen2, Serious Sam, FTEQW, ioquake3, Outlast private SAF import, DOOM 3, DOOM 3 BFG, QuakeSpasm, Quake 4, Yamagi, Q2REPRO, Xash3D and ABI v1 Core plugins.
- OpenJK retains its dedicated persistent `base/` installation/reuse flow.
- User-selected direct Outlast folder access remains read-only and does not copy the full installation.
- Native Core libraries are verified and loaded once per engine Core/library in the owning process. Android is still free to terminate/recreate isolated engine processes.

## Required automated validation

- [ ] Python repository regression suite passes, including `tests/test_engine_launch_cache.py`.
- [ ] Android JVM suite passes, including GameCatalog visibility, FileStager cache-key invalidation and storage-layout provisioning tests.
- [ ] `:app:assembleDebug` completes for ARM64.
- [ ] DEX, native inventory, SHA-256 provenance, dependency and 16 KB APK alignment checks pass.
- [ ] Confirm the build workflow restores existing engine Core releases and does not select native engine build jobs.

## Required device validation

- [ ] Fresh install with no Cores/data: Library remains empty.
- [ ] Install one Core: matching folder is created but no title appears while it is empty.
- [ ] Copy valid game files and scan: only that title appears; unsupported/empty catalog titles remain hidden.
- [ ] Launch the same profile twice: first launch logs a cache miss/population; second launch logs a cache hit and does not recopy multi-gigabyte game data.
- [ ] Change or replace a game file and run SCAN LIBRARY: cache invalidates and restages the profile.
- [ ] Simulate a failed staging attempt: previous cached files and unmanaged files in the same game directory remain intact.
- [ ] Verify savegames/configuration survive cache refresh.
- [ ] Review the new cyberpunk UI on the target display for legibility, density and navigation.

A successful CI run proves source/build contracts; it does not replace these physical-device checks.
