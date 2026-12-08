# OAgin 0.5.4 — FTEQW Android integration

## Added

- FTEQW / FTEDroid runtime adapter registered in the engine registry.
- Isolated `:fteqw-runtime` Android library with the upstream native Activity, GLES2 declaration, touch configuration and touch-control assets.
- Profile launch mapping for Quake I, Quake I Scourge of Armagon, Quake I Dissolution of Eternity, Quake II, Quake II The Reckoning, Quake II Ground Zero, Quake III Arena and Hexen II.
- Complete selected game-directory staging, Quake mission-pack base-game checks, profile-ordered PAK/PK3 mods and persistent private runtime data.
- Source archive / support-asset SHA-256 provenance, exact source-file inventory verification and native build, ELF, APK and Android 10 verification scripts.

## Hardened

- PAK parser checks directory entry bounds, caps entry count and rejects unsafe internal filenames (absolute paths, `..` traversal, drive prefixes and control characters).
- PK3 validation rejects path traversal, absolute and drive-prefixed entry paths.
- Mod inputs must remain inside the exact per-session `mods/` directory.
- Support-asset installation now verifies parent directories remain inside the individual FTEQW runtime root.
- Native verification invalidates success markers on every failure path, including failures in the Python ELF or provenance validators.
- The CMake module linker receives the 16 KB page-size linker flags; the build stops if usable zlib is missing.

## Delivery limitation

The FTEQW upstream source archive and license are included, but `libftedroid.so` was not built in this workspace. There is no assembled APK or real Android device result in this release. The adapter intentionally remains unavailable until the source build, ELF checks, APK checks and API-29 smoke test have actually passed. Commercial game data is not included.
