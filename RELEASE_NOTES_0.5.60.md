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

- OAgin 0.5.59 passed package CI (13-engine ARM64 matrix, APK/DEX verification and 16 KB APK alignment) and was published as a stable release.
- The new 0.5.59-debug device screenshots/log expose two remaining runtime issues; 0.5.60 source-level regression coverage addresses both.
- DOOM 3 BFG, Quake 4 and all other engines reuse their existing verified ARM64 artefacts unchanged.
- GZDoom ARM64 compilation and native runtime verification succeeded in isolated run `49753493713`. The checksummed 8,270,878-byte ARM64 runtime bundle is published in [the immutable GZDoom Release](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-gzdoom-49753493713). Native archives are retained on the self-hosted runner workspace between build and publishing; no Actions artifact quota is used.
- If the workflow's `GITHUB_TOKEN` remains restricted by repository or organization policy, set the optional `OAGIN_RELEASE_TOKEN` Actions secret to a token with Contents: write and Actions: read.
- The GZDoom run ID is recorded in the twelve-engine manifest and the package-only workflow is triggered. The 0.5.60 APK, full APK verification and HONOR CRT-NX1 physical-device retest remain pending. The per-engine workflow retains native archives in the self-hosted runner workspace and separates Release publishing from compilation, without using the Actions artifact quota.
