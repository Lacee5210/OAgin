# OAgin 0.5.23 — validation record

## Yamagi-specific checks

| Check | Result | Notes |
|---|---|---|
| Source provenance | Pass | Yamagi 8.70 and SDL 2.32.10 archives are SHA-256 pinned and copied into the release source tree |
| Source preparation | Pass | SDL Android Java source copied; Java/JNI namespace rewritten to `com.oagin.yamagi.sdl`; Android entry point and loader patches present |
| Preparation repeatability | Pass | The preparation command was run repeatedly; existing patches are recognized rather than treated as source drift |
| Host JVM launch plan | Pass | 12/12 test cases: base Quake II, Xatrix, Rogue, missing packages, malformed headers, PAK directory/file bounds, traversal, case collisions, mods, wrong package and wrong engine |
| Provenance readiness gate | Pass | Source/CMake/GLES3 integration recorded; native build and package verification remain false |
| Per-engine CMake/build script syntax | Pass | `bash -n` accepts both Yamagi and aggregate ARM64 build scripts |
| Python validation tooling syntax | Pass | `py_compile` passes for source preparation, native verifier and aggregate APK/matrix validators |

## Android build boundary

- Android SDK Platform 29 is not installed or configured in the current environment.
- Android NDK `28.2.13676358` is not installed/configured.
- The dedicated native builder correctly exits with status 2 before creating build output when `ANDROID_SDK_ROOT` / `ANDROID_HOME` is missing.
- The standalone native verifier correctly rejects the empty Yamagi native-library directory; no fabricated `.so` files are supplied.
- The Gradle wrapper is executable in this release source. The Java compile task was attempted, but Gradle 9.6.0 could not be downloaded because `services.gradle.org` could not be resolved in this environment.
- No APK or physical Android runtime test was produced.

The Yamagi manifest intentionally remains fail-closed: `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29BuildVerified=false`, `nativeLibrariesPackagedVerified=false`, `nativeLibrariesPackaged=[]`, and no binary hashes are declared.

## Global test and ARM64 matrix results

- Full regression suite: **142/142 tests passed** (`python3 -m unittest discover -s tests -v`).
- The global audit confirms unique SDL SONAMEs and Java/JNI packages for all eleven runtime modules, with no cross-runtime native-library basename collisions.
- Current binary verification matrix: **1/11**. OpenJK is the only engine with an imported and structurally verified ARM64 native bundle; Yamagi is source-integrated but native-pending.
- The strict `--require-all` audit correctly exits non-zero, preventing combined APK packaging while ten native runtimes remain unverified.

## Validation commands

```bash
python3 -m unittest discover -s tests -v
python3 scripts/verify_arm64_runtime_matrix.py
bash -n tools/build_yamagi_android_arm64.sh scripts/build_all_arm64_runtimes.sh
python3 -m py_compile tools/prepare_yamagi_android.py tools/verify_yamagi_native.py
```

An exact Android ARM64 result must only be recorded after running the NDK builder, inspecting its `native-verification.json`, building the Gradle APK and running `scripts/verify_oagin_arm64_apk.py` plus physical-device renderer/audio/input/lifecycle tests.

## Source archive housekeeping

The distributable archive omits only optional OpenJK GL4ES trace/demo bundles and SDL2's own `test/` suite. The OAgin Android build disables SDL tests, and neither payload is a runtime dependency. Engine source, Android runtime libraries, licences, build scripts and pinned source archives are retained.
