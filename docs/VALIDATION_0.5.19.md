# OAgin 0.5.19 validation report

## Automated tests

- Python regression tests: **95/95 passed** (`python3 -m unittest discover -s tests -v`).
- Python source compilation for OAgin `scripts/`, `tests/` and `tools/`: passed. Vendored legacy Python 2 helpers are excluded.
- OAgin-authored shell scripts (`scripts/*.sh`, `bash -n`): passed. Vendored legacy upstream scripts are excluded from this check.
- Gradle module inclusion, version code/name and engine registry wiring: covered by regression tests.
- Native runtime matrix: `1/7` verified; the strict `--require-all` gate correctly fails while six engines remain pending.
- SDL SONAME / Java/JNI namespace uniqueness: passed.
- Present and manifest-declared native library basename collision checks: passed.

## Serious Sam focused checks

- The supplied Serious Sam source archive SHA-256 matches the provenance manifest.
- The Android module is included in Gradle settings and app dependencies; the registry uses `SeriousSamRuntimeAdapter` rather than a metadata descriptor.
- The manifest is fail-closed and does not claim an Android native build.
- The eight required GRO names are represented in the launch contract; the real Java launch planner was compiled and executed on the host JVM against valid and invalid ZIP/GRO fixtures (7 runtime assertions passed).
- ZIP central directory, entry-count and expanded-size limits, traversal rejection, empty path components, duplicate/case-colliding entries and primary `Data/` tree requirements are checked.
- LP64 fixed-width engine scalars and 64-bit pointer identity changes are checked by source tests; the Android adapter contains a 64-bit pointer static assertion.
- JNI package/symbol declarations and lifecycle callbacks are checked; NativeWindow acquire/release, JNI thread detach and absence of process-wide `exit(0)` are checked.
- Android Back and Activity destruction enqueue the engine `Quit();` command, and native exit marks the Activity before Java `finish()` to avoid a second stale quit request.
- CMake root uses a single native JNI entrypoint and 16 KB linker flags; the native verifier checks AArch64 ELF/JNI/SONAME/dependency closure before attestation.
- No `.gro`, `.jks`, `.keystore` or `.p12` files are present in the working tree/release scope.

## Negative build-gate test

`bash scripts/build_serioussam_android_arm64.sh` was executed without `ANDROID_NDK_HOME` / `ANDROID_NDK_ROOT`. It exited with code 2 and the explicit message requiring Android NDK `28.2.13676358`, before CMake was called. The manifest remained unchanged (`nativeBuildCompleted=false`, `native16kAligned=false`).

## Android-native build and device tests not run

The environment has no Android SDK Platform 36, Android NDK 28.2.13676358, `android.jar`, `adb`, or NDK `llvm-readelf`/`llvm-nm`. Consequently:

- no Android `arm64-v8a` Serious Sam `.so` was produced;
- the native AArch64/JNI/DT_NEEDED/16 KB verifier was not run on a real engine binary;
- Gradle Android compilation and APK assembly were not run;
- no device test of EGL/GLES2, audio, touch/controller mapping, pause/resume or Back/quit was run.

## Overall result

The Serious Sam source integration, LP64 port groundwork, application adapter, game-data validation and fail-closed Android build/verification pipeline are included in OAgin 0.5.19. The actual Android ARM64 runtime is **pending**, and the launcher blocks it. The entire seven-engine matrix is `1/7` verified (OpenJK only); OAgin 0.5.19 is a source release, not a complete ARM64 APK.
