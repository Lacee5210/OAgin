# OAgin 0.5.5 — GoldSrc and engine porting preparation

## Summary

This release adds an isolated Xash3D FWGS adapter preparation for the GoldSrc family and adds source-only metadata for additional supplied engine candidates. The release deliberately does not claim that any new engine is playable.

## Xash3D FWGS

- Added the `:xash3d-runtime` Android library module.
- Added a fail-closed `Xash3dRuntimeAdapter` and runtime readiness checker.
- Added launch planning for Half-Life and Blue Shift, matching the upstream `gamedir=valve` plus `-game bshift` convention. Opposing Force is detected/staged but deliberately blocked until its separate ARM64 game-library flow is implemented.
- Added GoldSrc PAK signature and directory-bound checks.
- Added private staging of `valve`, `gearbox` and `bshift` game directory contents.
- Disabled archive-only mods until the GoldSrc mod-directory/native game-library flow is implemented.
- Added recursive-submodule source verification, upstream Android build/extraction and ARM64/16 KB ELF verification scripts.

## Additional engine source preparation

- Added Chocolate Doom as metadata-only for Doom, Heretic, Hexen and Strife.
- Added uHexen2 as metadata-only for Hexen II.
- Retained Serious Sam Android as metadata-only pending an ARM64 port; the supplied Android project targets `armeabi-v7a` only.
- Documented why vendored Android sample projects in dhewm3/UZDoom archives are not engine Android ports.
- Explicitly excluded the supplied original Wolfenstein 3D DOS source from runtime registration after reviewing its restrictive included `LICENCE.DOC`; it is not treated as a permissive redistributable engine.

## Compatibility and release boundary

- App version: 0.5.5 (version code 13).
- OAgin Android minSdk: 29; compile/target SDK: 36.
- OAgin native ABI: `arm64-v8a`.
- The HONOR 90 Lite supplied for testing runs Android 15 / API 35, has a MediaTek MT6833, Mali-G57 MC2, OpenGL ES 3.2 and Vulkan 1.3.
- No Xash3D native library, imported Activity/resources, provenance manifest or APK device test is included. Xash3D launch remains blocked.
- No Android Gradle build or NDK build was performed in this workspace. Static Java launch/catalog tests and synthetic ELF verifier fixtures are recorded in `BUILD_STATUS.md`.

## Licensing

The project sources and components have separate licenses. Review full upstream and third-party notices before distributing any merged or binary package. Commercial game data is not bundled.
