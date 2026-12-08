# OAgin 0.5.17 — Chocolate Doom Android engine integration

## New integration

- Replaced the Chocolate Doom metadata descriptor with a concrete `ChocolateDoomRuntimeAdapter` and the `:chocolate-doom-runtime` Android module.
- Integrated Chocolate Doom 3.1.1 and SDL 2.32.10 from checksum-pinned source archives.
- Added four separate shared game frontends: Doom/Doom II/Final Doom/Freedoom, Heretic, Hexen and Strife.
- Added a namespaced SDL shared object (`libCDSL.so`) and relocated Java/JNI classes to `com.oagin.chocdoom.sdl`.
- Added an isolated, non-exported SDL Activity, Android touch controls, game-specific loader mapping and per-profile save/config directories. The Activity uses an ELF SONAME fallback for engines inside modern uncompressed APKs when no extracted `nativeLibraryDir` file exists.
- Added private IWAD/mod staging, path-containment checks, WAD header/directory validation, and bounded DEH/BEX patch loading.
- Added a fail-closed Android ARM64 provenance manifest, native build/import scripts, 16 KB ELF checks and a final APK SHA-256 verifier.
- Added Chocolate Doom to the global ARM64 runtime build matrix and CI. CI installs the SDL-compatible NDK, builds the Chocolate Doom native libraries, assembles the combined APK and verifies the exact packaged hash inventory.
- Updated version metadata to `0.5.17` / versionCode `25`.

## SDL SONAME validation fix

The first host Release link exposed a malformed empty-version SONAME (`libCDSL.so.`). The CMake integration now disables SDL's automatic SONAME generation and supplies the exact `libCDSL.so` SONAME explicitly. A subsequent Release rebuild confirmed that the four engine frontends each depend on exactly `libCDSL.so` and carry their own expected SONAME. The SDL Activity was also hardened to resolve the already-loaded engine frontend by SONAME when `useLegacyPackaging=false` leaves no extracted `.so` path.

## Verification boundary

The Chocolate Doom source tree and four shared frontends compile in host Release mode. The final Python regression suite passes 70/70 tests; shell syntax and Python compile checks pass for the repository build/verification tools. The workspace has no Android SDK/NDK or connected device, so no Android `arm64-v8a` `.so` files or final APK could be produced here. `nativeBuildCompleted`, `native16kAligned` and `androidApi29Verified` remain false; the runtime adapter correctly blocks launch until the Android NDK build, package verification and device checks have passed. No commercial game data is bundled.
