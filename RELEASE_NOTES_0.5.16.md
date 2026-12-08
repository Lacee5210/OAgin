# OAgin 0.5.16 — SDL namespace hardening and Xash3D ARM64 build preparation

## Changes

- Completed engine-specific SDL identities for the integrated SDL engines:
  - GZDoom: `libGZDM.so`, `System.loadLibrary("GZDM")`, Java/JNI namespace `com.oagin.gzdoom.sdl`.
  - Xash3D: `libXSH2.so`, `System.loadLibrary("XSH2")`, Java/JNI namespace `org.libsdl.app`.
  - OpenJK: `libOJK2.so`, `System.loadLibrary("OJK2")`, Java/JNI namespace `com.oagin.openjk.sdl`.
- Rewrote OpenJK's actual ARM64 ELF `DT_SONAME` and dependent `DT_NEEDED` references to `libOJK2.so`; updated its loader, runtime inventory and provenance hashes.
- Added GZDoom SDL Java/Kotlin package and JNI symbol relocation so that the shared `org.libsdl.app` source package does not collide with Xash3D.
- Added/strengthened the Xash3D ARM64 build and import flow, including exact upstream NDK/SDK checks, SDL SONAME rewriting, ELF/16 KB/dependency validation, SDL Java import and fail-closed provenance generation.
- Fixed the Xash3D native verifier to decode and compare `DT_SONAME` entries as well as `DT_NEEDED` dependencies.
- Bumped Android app version to `0.5.16` (`versionCode 24`).

## Validation boundary

- 55 Python regression tests pass.
- Shell syntax and Python bytecode compilation pass.
- OpenJK's 9/9 actual ARM64 shared libraries pass ELF64/AArch64, 16 KB alignment and dependency-closure checks.
- OpenJK CMake configure/generate validation passes for Jedi Academy SP and Jedi Outcast SP; this is not an Android native compile.
- Real synthetic AArch64 shared-library fixtures pass the Xash3D namespace rewrite and native verifier, including SONAME and `DT_NEEDED` checks.
- The runtime matrix confirms unique SDL SONAMEs, Java/JNI packages and current native basenames.

Xash3D's actual native engine was **not** compiled. The supplied ZIP is missing Git metadata and required recursive submodules; the workspace lacks Android SDK Platform 35 and NDK `29.0.14206865`, as well as `adb` and `zipalign`. The overall native runtime matrix remains 1/4 (OpenJK only). No playable four-engine APK or device-tested result is claimed.

See `docs/VALIDATION_0.5.16.md` and `BUILD_STATUS.md` for detailed evidence and remaining requirements.
