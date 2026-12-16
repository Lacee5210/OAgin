# OAgin 0.5.60 — DOOM 3 BFG VFS-key and GZDoom SDL reference correction

## DOOM 3 BFG Edition

- Corrected a false-positive launch failure caused by treating resource-table lookup keys as host filesystem paths.
- Mirrors the pinned BFG reader's in-memory key handling: byte-preserving key reads, backslash-to-slash conversion and lowercase normalization.
- Keeps resource header/table bounds, path-string byte-length, payload range and overlap checks.
- Retains private base-directory staging, canonical directory confinement and symbolic-link rejection.
- Adds metadata-only tests for traversal-looking, absolute-looking, empty, non-UTF-8, duplicate and case-fold-equivalent VFS keys.

## GZDoom / SDL Activity

- Extends the merged DEX verifier to scan every DEX string_id for stale `org.libsdl.app2012` and `org/libsdl/app2012` class-name references, including reflection-only names.
- Extends GZDoom native-library verification to reject stale upstream SDL Activity namespace literals in the existing ARM64 shared libraries.
- Retains the direct `Game -> com.oagin.gzdoom.sdl2012.SDLActivity` superclass check and the per-engine SDL/JNI namespace separation.

## Engine build policy

- The package failure exposed one stale source-to-binary namespace handoff. Only GZDoom is rebuilt, in its isolated per-engine workflow, because its compiler had been using the unrelocated upstream JNI tree. The first corrected retry then exposed the SDL2_OpenTouch `app2012` macro suffix case; that relocator defect is now covered by a focused regression fixture. No other engine is rebuilt.
- DOOM 3 BFG reuses immutable isolated ARM64 build #130: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653
- Quake 4 reuses immutable isolated ARM64 build #120: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681
- The package-only workflow restores and verifies all existing engine assets; it does not invoke native engine compilers.

## Validation boundary

- OAgin 0.5.60 is published as the latest stable GitHub Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.60.
- The combined ARM64 debug APK is 1,004,612,363 bytes; GitHub Release asset digest: `sha256:b8184f0f0dece1fad1cb33a54a7ea61efa04f490710b12bd2683902bb287c8a9`.
- Package CI passed the full 13-runtime ARM64 matrix, 57-library native inventory, SHA-256 provenance, DEX host namespaces and 16 KB ELF/APK alignment.
- The large APK includes the redistributable openQ4 `baseoq4` runtime overlay. Commercial Quake 4 retail PK4 game data remains user-provided and is not included.
- GZDoom is user-confirmed working on HONOR CRT-NX1 / Android 15 in 0.5.60. DOOM 3 BFG remains unverified after native thread creation; its 0.5.61 diagnostics will capture the next startup attempt.
