# OAgin 0.5.49 — DOOM 3 BFG ARM64 native bundle preview

This is an installable OAgin Android ARM64 debug APK. It preserves the previously verified game runtimes and adds the independently built DOOM 3 BFG native libraries.

## Included

- DOOM 3 BFG 1.4.0 native bundle for `arm64-v8a`.
- Android API 29+ native build, OpenGL ES 3 path, NDK r28c.
- Native libraries restored from the independently published and SHA-256-verified engine Release:
  [oagin-engine-doom3bfg-49277208672](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49277208672).
- The package workflow re-verifies the native ELF inventory, dependency closure, 16 KB load alignment and SHA-256 provenance.

## BFG launch limitation

**DOOM 3 BFG is bundled but is not yet launchable from OAgin.** The upstream Q3E Android Activity/Java host has not been imported and relocated into the OAgin namespace. Its JNI entry points, Activity lifecycle and touch-control integration remain pending. BFG is therefore not exposed in the game launcher catalogue. This preview is not a claim of device-tested gameplay support.

No commercial DOOM 3 BFG game data is included. Import of legally owned game data will be implemented with the Android host integration.

All previously working engines retain their existing native artifacts. No other engine is rebuilt for this package.
