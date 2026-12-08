# OAgin 0.5.16 validation report

## Scope

This validation covers source-level SDL namespace isolation, the available OpenJK ARM64 bundle, Xash3D build/import preparation and automated regressions. It does not claim four completed ARM64 runtimes, a complete combined APK or device playability.

## Automated validation results

| Check | Result | Notes |
|---|---|---|
| `python3 -m unittest discover -s tests -v` | PASS | 55 tests passed |
| `bash -n scripts/*.sh` | PASS | All shell scripts parsed |
| `python3 -m py_compile` (`scripts/`, `tools/`, `tests/`) | PASS | All Python sources compiled |
| `scripts/verify_openjk_native.sh` | PASS | 9/9 ARM64 ELF files, 16 KB segments and dependency closure |
| `scripts/verify_openjk_cmake_configure.sh` | PASS | Academy/Outcast SP graph and `libOJK2.so` link metadata; no native compile |
| `tools/namespace_sdl_elf.py --check-only` | PASS | OpenJK SDL filename/SONAME and dependent links normalized |
| `scripts/verify_arm64_runtime_matrix.py` | PASS (incomplete matrix) | SDL names/packages unique; 1/4 engines have verified native binaries |
| `scripts/verify_arm64_runtime_matrix.py --require-all` | EXPECTED FAIL | Exit 1 because GZDoom, FTEQW and Xash3D native builds are pending |
| Xash3D synthetic AArch64 ELF fixture | PASS | Compiler-generated AArch64 `libSDL2.so` and `libxash.so` were normalized to `libXSH2.so`; SONAME, `DT_NEEDED`, AArch64 format and 16 KB load-segment checks passed |
| `scripts/check_android_build_env.sh` | BLOCKED | Java/CMake/Ninja found; Android SDK, NDK r27+, `adb` and `zipalign` missing |

## Runtime matrix

| Engine | Native ARM64 output present and verified? | SDL identity | Current gate |
|---|---:|---|---|
| OpenJK | Yes, 9 libraries | `libOJK2.so`, package `com.oagin.openjk.sdl` | ELF64/AArch64/16 KB/dependency audit passed; device test pending |
| GZDoom | No | `libGZDM.so`, package `com.oagin.gzdoom.sdl` | Importer relocates Java/JNI package; native build pending |
| FTEQW | No | No SDL2 alias | NDK `ftedroid` build and native verification pending |
| Xash3D | No | `libXSH2.so`, package `org.libsdl.app` | Build/import normalizer prepared; recursive source checkout and NDK build pending |

The Android app and each engine Gradle module retain the `arm64-v8a` ABI filter. This is not proof of native output.

## SDL name-collision remediation

The old duplicate SDL name was replaced with distinct, same-width ELF SONAMEs: GZDoom `libGZDM.so`, Xash3D `libXSH2.so`, and OpenJK `libOJK2.so`. Each engine Java loader requests the matching token (`GZDM`, `XSH2`, `OJK2`). OpenJK's existing ELF files were patched in-place and reverified; its two SP engine libraries now depend on `libOJK2.so`.

The SDL Java/JNI packages are also isolated: GZDoom is relocated to `com.oagin.gzdoom.sdl`, Xash3D stays in upstream `org.libsdl.app`, and OpenJK uses `com.oagin.openjk.sdl`. The new package relocator updates Java/Kotlin source paths, package/import declarations, native `FindClass` paths and JNI exported-symbol prefixes. Synthetic regression fixtures cover `org.libsdl.app`, `org.libsdl.app2012` and their native references.

The matrix audit now passes the SDL SONAME and Java/JNI uniqueness checks and reports no current cross-runtime native basename collisions. The full strict matrix still correctly exits nonzero because three engine native builds are pending.

## OpenJK native audit

All nine files under `openjk-runtime/src/main/jniLibs/arm64-v8a/` pass ELF64, little-endian, AArch64, `ET_DYN`, 16 KB `PT_LOAD` alignment and non-system `DT_NEEDED` closure. The `libSDL2.so` input was renamed to `libOJK2.so` and its dependent ELF references rewritten. The provenance manifest SHA-256 inventory was regenerated and matches all nine files. The CMake configure/generate test confirms the unique output name in SDL target link metadata; it is not a native Android compile.

## Xash3D next-engine preparation

Xash3D is the next engine selected by the porting matrix. The OAgin-owned Activity wrapper requests `XSH2` and `xash`; the current `SDLActivity.java` is explicitly a compile-only placeholder and is not attested as a real SDL runtime. The build flow extracts the upstream ARM64 libraries, applies the `libXSH2.so` ELF SONAME/`DT_NEEDED` rewrite, verifies dependency closure and 16 KB alignment, imports SDL Java sources and writes provenance only after checks pass. The uploaded `xash3d-fwgs-master.zip` has no `.git` working tree and omits external Git submodules. The Xash3D upstream pins Android SDK Platform 35 and NDK `29.0.14206865`; neither is installed here, and the Android SDK root, `adb` and `zipalign` are absent. Therefore no Xash3D engine `.so` files were compiled or imported. A separate compiler-generated AArch64 ELF fixture did pass the Xash3D aliasing and native-verifier path; this verifies the tooling only, not the engine. No fake/stub binary was substituted.

## Remaining native build and device checks

The workspace is missing Android SDK Platform 35, the upstream Xash3D NDK `29.0.14206865`, the pinned GZDoom/FTEQW NDK toolchain and associated Android build tooling. As a result, a fresh native build of GZDoom, FTEQW or Xash3D, full APK assembly, `zipalign`, installation, renderer/audio/input/lifecycle testing and gameplay checks were not run.

## Conclusion

The cross-engine SDL filename and Java/JNI package collisions are resolved in the OAgin build design and the available OpenJK runtime. Xash3D's ARM64 build pipeline is integrated at source level but its native runtime is **not built**. Only OpenJK is currently a verified ARM64 native runtime; the overall matrix remains **1/4** and the release is not a playable four-engine APK.
