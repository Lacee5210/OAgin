# OAgin 0.5.51 — Quake 4 + DOOM 3 BFG ARM64 preview

This prerelease candidate packages the existing verified ARM64 native engine bundles, including the working Quake 4 runtime and the newly completed DOOM 3 BFG native bundle.

## Included engines

- **Quake 4 / openQ4 v0.15.0** — the previously built ARM64 engine from isolated run [#120](https://github.com/Lacee5210/OAgin/actions/runs/49219816681). Its existing SDL3 Android host, isolated process and launch adapter are preserved. The user has reported successful device launch.
- **DOOM 3 BFG / RBDoom3BFG 1.4.0** — the independently built ARM64 native bundle from isolated run [#125](https://github.com/Lacee5210/OAgin/actions/runs/49277208672), including `libRBDoom3BFG.so`, `libq3eloader.so` and the shared C++ runtime.

## Important BFG limitation

**DOOM 3 BFG is bundled but is not yet launchable from OAgin.** Its Q3E Android Activity/JNI host has not been relocated and integrated, and the OAgin BFG launch adapter, touch controls and complete game-data staging contract remain pending. The BFG native libraries are included for integration/testing only and BFG is not exposed as a playable launcher entry.

No commercial Quake 4 or DOOM 3 BFG game data is included. Users must provide data from installations they are legally entitled to use.

## Build and verification

The APK packaging workflow restores both engine artefacts from their independent GitHub Releases; it does not rebuild Quake 4, DOOM 3 BFG or the other previously successful engines. The combined package must pass the 13-runtime ARM64 ELF/dependency/16 KB matrix, native SHA-256 attestation, Quake 4 DEX/host checks, BFG native inventory checks, APK ZIP alignment and checksum validation.

This is a prerelease preview, not the latest stable OAgin release.
