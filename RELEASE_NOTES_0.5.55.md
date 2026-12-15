# OAgin 0.5.55 — BFG resource and GZDoom SDL JNI fixes

> VersionCode 63 / versionName 0.5.55. Development test candidate; do not publish until the isolated GZDoom build, package verification and regression workflows pass.

## DOOM 3 BFG

- Match the pinned RBDoom3BFG 1.4.0 resource-table behavior: duplicate and case-only-colliding keys inside a valid `.resources` table are accepted by the engine and must not be rejected by the OAgin inspector.
- Keep path-safety checks, UTF-8 validation, file/table bounds, payload range checks, symlink rejection and import size/count limits.
- Add JVM and Python regressions for duplicate keys, case-only collisions and unsafe traversal paths.
- Keep source-filesystem collisions during import distinct from duplicate records within a binary resource table.

## GZDoom

- Relocate SDL Java/JNI namespace references in both the copied OAgin source tree and the actual upstream JNI tree used by `build_native.sh`.
- Fail the import if the active upstream `SDL_android.c` still registers `org.libsdl.app2012.SDLActivity`.
- Verify that `libGZDM.so` contains the relocated `com/oagin/gzdoom/sdl2012/SDLActivity` registration and rejects stale legacy lookups.
- Repeat the same native ELF verification against the library extracted from the final APK, alongside the existing DEX hierarchy and AndroidManifest checks.

## Build isolation

- Build only GZDoom with its pinned Android NDK r27 toolchain. A GZDoom failure must not rebuild BFG, Quake 4 or any other successful engine.
- After GZDoom's isolated Release is verified, update only its run ID in `.oagin-engine-artifact-runs.json`.
- Package the APK using the existing immutable BFG #130, Quake 4 #120 and other verified engine releases. The package workflow must not invoke native engine compilers.

## Required validation

- Python regression suite and Gradle `Doom3BfgLaunchPlanTest` pass.
- GZDoom `libGZDM.so` JNI/ELF namespace verification passes.
- Combined APK includes the correct GZDoom JNI string, correct DEX superclass, expected BFG resources/host, exact ARM64 native hashes and 16 KB alignment.
- Install this exact APK on the target device. Test BFG full-base import and launch plus the previously failing GZDoom profile. Static checks do not replace device testing.
- Keep device-smoke attestations false until the real phone tests pass.
