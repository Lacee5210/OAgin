# OAgin 0.5.26 — ARM64 runtime readiness and source retention

## Changes

- Added eight independently uploaded engine/dependency source archives to the complete three-part release set, alongside SHA-256 hashes and source-purpose notes in `third_party/SOURCE_ARCHIVE_MANIFEST.json`.
- Added `tools/audit_android_arm64_readiness.py` to compare each runtime's provenance against actual packaged ELF files, AArch64 architecture, 16 KB load-segment alignment and file hashes.
- Added an SDK/NDK readiness audit, ARM64 runtime matrix, JSON report and reproducible validation documentation.
- Corrected source/runtime distinctions for OpenArena, Quake 4/OpenQ4, iortcw, The Dark Mod and Wolfenstein 3D.
- Excluded the restrictive Wolfenstein 3D source archive and the unfiltered Serious Sam upload (commercial data/private key); retained the curated Serious Sam source subset.
- The complete handoff is split into the main source archive and two companion engine-source archives; see `docs/ENGINE_SOURCE_BUNDLE_INSTALL.md`.
- Version increased to 0.5.26 / versionCode 34.

## Validation

- Python regression suite: **154 passed, 22 subtests passed**.
- Source archive SHA-256 audit: **17/17 passed**.
- Android ARM64 runtime audit: **1/11 verified** (OpenJK only).
- Existing Android SDK pieces: Command-line Tools, Platform-Tools, Platform 36 and Build-Tools 36.0.0.
- Missing: Platform 35, SDK CMake 3.22.1, NDK r27c, NDK r28c and NDK r29.
- All project shell scripts pass Bash syntax validation; Python tools/tests pass bytecode compilation; all Android XML manifests parse.

## Runtime completion boundary

This release prepares and audits the source/build work; it does **not** complete the ten pending Android ARM64 native builds. The NDK packages are absent from the active workspace and the Google SDK package host was unreachable. Full upstream Git checkouts are still required for the selected GZDoom Android port, Xash3D recursive submodules and GL4ES. The Quake 4 upload contains Android dependencies but no Quake 4 engine source. No placeholder `.so` files, merged APK or physical-device playability result are claimed.
