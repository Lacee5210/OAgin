# OAgin 0.5.14 — ARM64 runtime matrix and build verification

## Added

- Added a single ARM64 runtime matrix audit for GZDoom, FTEQW, Xash3D and OpenJK.
- Added a combined native APK verifier that checks runtime manifests, native inventories and packaged library provenance.
- Added `scripts/build_all_arm64_runtimes.sh` to orchestrate the four engine build paths and prevent APK assembly until all runtime and SONAME checks pass.
- Added explicit fail-closed runtime provenance manifests for GZDoom and Xash3D.
- Added the missing GZDoom `arm64-v8a` Gradle ABI filter.
- Added regression tests covering ABI restrictions, runtime manifest states, verified native inventory, strict failure gates and SDL2 collisions.
- Updated OpenJK's native bootstrap to preserve its pinned GL4ES source identity, verify the imported revision and isolate its SDL JNI package.

## Verified in this source update

- Imported and re-verified the nine-library OpenJK ARM64 runtime bundle: ELF64/AArch64/ET_DYN, 16 KB `PT_LOAD` alignment and complete non-system dynamic dependency closure.
- Verified CMake configure/generate for both Jedi Outcast SP and Jedi Academy SP target graphs. This was a source/configuration check with stub SDL2/GL4ES dependency targets, not an Android NDK compile.
- Passed all 47 Python regression tests, all shell syntax checks and Python bytecode compilation.
- Updated app version metadata to 0.5.14 / versionCode 22.

## Not complete

- GZDoom, FTEQW and Xash3D do not yet have verified ARM64 `.so` inventories in this workspace.
- The current GZDoom, Xash3D and OpenJK builds declare the same `libSDL2.so` basename despite using different Android JNI Java packages. The new strict matrix blocks combined APK packaging until each SDL port has a unique, consistently linked SONAME.
- Android SDK/NDK, `adb` and `zipalign` are unavailable in the current workspace. No full Android Gradle build or device smoke test was run.
- The OpenJK Android SDL host still requires physical-device verification; Jedi Outcast and Jedi Academy are not marked playable.

Commercial game data is not included. The current technical readiness and exact build gates are documented in [`BUILD_STATUS.md`](BUILD_STATUS.md) and [`docs/VALIDATION_0.5.14.md`](docs/VALIDATION_0.5.14.md).
