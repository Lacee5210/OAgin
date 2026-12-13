# OAgin 0.5.20 validation report

## Automated results

- Python regression suite: **109/109 passed** (`python3 -m unittest discover -s tests -v`).
- QuakeSpasm Java launch-plan harness: **10/10 passed** on the host JVM. Cases include base Quake, missing base `pak1.pak` for Hipnotic, valid Hipnotic/Rogue arguments, mod rejection, unsafe PAK entry paths, case-colliding PAK entries, invalid PACK magic, wrong engine assignment and a symlinked `pak1.pak` that attempts to escape profile-private storage.
- QuakeSpasm SDL Java/JNI relocation test: passed; verifies the Java package path, native JNI names and `SDL_JAVA_PREFIX` are relocated together.
- QuakeSpasm source patch checks: passed; GLES2 context is created before GL4ES initialization, GL4ES closes before SDL context teardown, and the initialization flag is declared exactly once.
- Runtime matrix test: includes eight integrated engine modules and reports 1/8 native ARM64 verified (OpenJK only). It blocks combined APK release while any other runtime manifest is pending.
- Aggregate Android native build script: QuakeSpasm appears as stage 8/8 and is included in the strict pre-package audit.
- Project Python/shell syntax checks: see command log; no syntax errors.

## QuakeSpasm source integration checks

- Module `:quakespasm-runtime` is included and linked to the app.
- The catalog and `EngineRegistry` map Quake/Hipnotic/Rogue profiles to the real `QuakeSpasmRuntimeAdapter`.
- SDL loader SONAME `libQS2S.so`, loader token `QS2S` and Java/JNI package `com.oagin.quakespasm.sdl` are unique in the eight-engine matrix.
- Expected native inventory is exactly `libQS2S.so` and `libquakespasm.so`; no binaries or hashes are claimed before native build.
- PAK parsing bounds, duplicate paths and canonical file containment are exercised in Java, including symbolic-link escape.
- No commercial Quake PAK files are part of this source release.

## Not verified in this workspace

- Android CMake/NDK compilation: the workspace has no `ANDROID_SDK_ROOT`, `ANDROID_HOME` or Android NDK.
- GL4ES source commit: no external GL4ES Git checkout was supplied, so the source remains unverified and is not represented as pinned.
- Android ARM64 ELF properties, JNI dynamic symbols, SONAME resolution and 16 KB load segment alignment for QuakeSpasm: no QuakeSpasm Android `.so` files were produced.
- Full Gradle APK assembly and installation, audio, renderer, touch input, suspend/resume and actual gameplay on a physical Android device: not run.

The native manifest remains intentionally fail-closed. QuakeSpasm is integrated at the source/application level, but it is not yet an attested or playable Android ARM64 runtime.
