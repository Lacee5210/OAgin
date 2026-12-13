# OAgin 0.5.14 validation report

## Scope

This validation checks source consistency and the available OpenJK ARM64 native bundle. It does not claim that all integrated engines have completed ARM64 builds or that the app is playable on an Android device.

## Automated test results

| Check | Result | Notes |
|---|---|---|
| `python3 -m unittest discover -s tests -v` | PASS | 47 tests passed |
| `bash -n scripts/*.sh` | PASS | Every shell script passed syntax parsing |
| `python3 -m py_compile scripts/*.py tests/*.py` | PASS | Python scripts and tests compile |
| `bash scripts/verify_openjk_native.sh` | PASS | 9 OpenJK libraries passed ELF/AArch64/16 KB and dependency-closure checks |
| `bash scripts/verify_openjk_cmake_configure.sh` | PASS | Jedi Outcast SP and Jedi Academy SP CMake graph configured/generated; no native compile |
| `python3 scripts/verify_arm64_runtime_matrix.py` | EXPECTED INCOMPLETE | 1/4 native runtimes verified; GZDoom/FTEQW/Xash3D pending; SDL2 duplicate declared |
| `python3 scripts/verify_arm64_runtime_matrix.py --require-all` | EXPECTED FAIL | Exit 1 because 3 runtimes are pending and SDL2 SONAME conflict is unresolved |
| `bash scripts/check_android_build_env.sh` | BLOCKED | Android SDK/NDK, `adb` and `zipalign` are missing |

## OpenJK binary audit

All nine bundled files under `openjk-runtime/src/main/jniLibs/arm64-v8a/` passed:

- ELF class: ELF64
- Byte order: little-endian
- Machine: AArch64
- ELF type: `ET_DYN`
- Every `PT_LOAD` segment: alignment at least 16 KB and divisible by 16 KB
- Non-system `DT_NEEDED` closure: complete within the runtime bundle
- SHA-256 inventory: recorded in `openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json`

The archive's native libraries are imported prebuilt outputs. They were structurally inspected; they were not freshly compiled by this workspace session.

## CMake source/configuration check

The OpenJK Android CMake verification configured and generated the Jedi Outcast single-player and Jedi Academy single-player target graph. It confirmed the expected engine/game/renderer target relationships, output directory and 16 KB linker option. The test used stub SDL2/GL4ES imported targets to validate the CMake graph. Host x86_64 CMake ran, so this is not evidence of a real Android AArch64 compile.

## Runtime matrix

| Engine | Native output present and verified? | Current gate |
|---|---:|---|
| OpenJK | Yes, 9 libraries | Device/SDL host smoke test pending |
| GZDoom | No | Android source import/build and native verification pending |
| FTEQW | No | NDK `ftedroid` build and native verification pending |
| Xash3D | No | Full recursive Git/submodule checkout, Android build and native verification pending |

All four runtime modules have an `arm64-v8a` Gradle ABI filter. This is a build restriction only; it does not create native libraries.

## Combined APK safety gate

GZDoom, Xash3D and OpenJK declare `libSDL2.so`, but their Android SDL Java/JNI packages differ. The matrix tool reports this declared collision and the strict build orchestrator refuses to assemble a combined APK until the SDL ports are renamed at build/SONAME level, dependent `DT_NEEDED` entries are correct, and the matching Java loader names are updated. A Gradle `pickFirst` workaround is intentionally not used.

## Unperformed checks

The environment inspection found no `ANDROID_SDK_ROOT` / `ANDROID_HOME`, no `ANDROID_NDK_HOME`, no `adb` and no `zipalign`. Therefore these checks were not performed:

- Fresh Android NDK builds for GZDoom, FTEQW, Xash3D or OpenJK.
- Full Gradle APK assembly and final APK native/ZIP alignment verification.
- Android installation, startup, renderer/audio/input, touch/controller, pause/resume or save/load device tests.
- Jedi Outcast and Jedi Academy level-launch tests.

## Conclusion

The source-level changes and available OpenJK native bundle pass the listed checks. The all-engine ARM64 runtime requirement remains incomplete: only OpenJK has a verified native binary set, three engines remain pending, and the combined SDL SONAME conflict must be resolved before a single APK can safely include all four runtimes.
