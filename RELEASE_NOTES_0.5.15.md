# OAgin 0.5.15 — SDL namespace isolation and Xash3D ARM64 preparation

## Changes

- Resolved the duplicate SDL2 native-library naming design across GZDoom, Xash3D and OpenJK with unique ELF names: `libGZDM.so`, `libXSH2.so` and `libOJK2.so`.
- Added an ELF dynamic-string-table patcher that updates the SDL `DT_SONAME`, dependent `DT_NEEDED` strings and filename without relocating ELF content; the aliases are constrained to the original string length.
- Rewrote and verified the supplied OpenJK ARM64 native bundle: all nine libraries are ELF64/AArch64 and 16 KB aligned, with the OpenJK SP binaries depending on `libOJK2.so`.
- Updated OpenJK's Java loader and CMake output to `OJK2` / `libOJK2.so`.
- Prepared the Xash3D Android build/import flow to normalize upstream ARM64 SDL output to `libXSH2.so`; updated its Activity loader, provenance writer, native verifier and APK verifier.
- Added a GZDoom SDL Java/JNI package relocator to isolate its Java glue at `com.oagin.gzdoom.sdl`, including JNI symbol and class-path rewriting. Xash3D keeps `org.libsdl.app`; OpenJK uses `com.oagin.openjk.sdl`.
- Extended the runtime matrix audit to check unique ELF aliases, unique Java/JNI packages, stale `libSDL2.so` dynamic references, dependency closure and actual output basename collisions.
- Added package-relocation regression tests and updated OpenJK/Xash3D integration tests and documentation.
- Bumped Android app version to 0.5.15 (versionCode 23).

## Validation status

See `docs/VALIDATION_0.5.15.md` for the exact test results. The strict all-engine matrix intentionally remains incomplete at 1/4.

Xash3D is the next engine selected by the porting matrix, and its source/build/import path is prepared. Its actual native ARM64 runtime could not be compiled here: the uploaded source ZIP lacks Git metadata and recursive submodules, the workspace has no Android SDK/NDK, and external Git checkout is unavailable. GZDoom and FTEQW native builds also remain pending. No Android APK build or device test is claimed.
