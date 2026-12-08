# OAgin 0.5.19 — Serious Sam Classic source integration

## Added

- Added `:serioussam-runtime` with `SeriousSamRuntimeAdapter`, a private Android Activity, GLES2 SurfaceView and JNI bridge for Serious Sam Classic: The Second Encounter.
- Added an LP64/AArch64 source-port pass: legacy engine scalar types remain fixed-width 32-bit, pointer identities use `uintptr_t` or pointer-typed containers, and Android adapters assert 64-bit pointers.
- Added a single statically linked `libSeriousSamOagin.so` target, `libc++_shared.so` inventory, Android NativeWindow management and NDK CMake build for `arm64-v8a` / API 29.
- Added eight-GRO profile import, ZIP metadata/path validation, private profile home and save-directory setup. Commercial game data is not bundled.
- Added isolated `com.oagin.serioussam` JNI namespace, touch controls, native state/error callbacks, lifecycle pause/resume and engine-coordinated Back/quit behavior.
- Added a native ELF/JNI/dependency/hash/16 KB verifier, a final APK verifier and integration into the seven-engine global build/matrix.
- Updated app version to 0.5.19 / versionCode 27.

## Fixed / safety

- Removed the upstream commercial `SE1_10.gro` and private `serious-sam.jks` from the working tree and release package.
- The engine main thread no longer calls `exit(0)` against the OAgin process; it requests Activity exit after engine shutdown.
- NativeWindow references are retained while EGL applies surface changes and released afterwards.
- Android Back now queues the engine's `Quit();` command instead of directly destroying the Activity while the native engine remains paused.
- GRO importer rejects unsafe archive entries, duplicate/case-colliding paths and oversized metadata.
- Runtime readiness remains false until actual Android ARM64 build and native verification complete.

## Validation

- Python regression tests: 95/95 passed.
- Runtime namespace and declared native-name collision audit: passed.
- Runtime matrix: 1/7 verified (OpenJK only).
- Serious Sam build script negative test without NDK: correct fail-closed exit before CMake.

## Known limitations

- Android SDK/NDK are not present in the current build workspace, so no Android ARM64 Serious Sam libraries or final APK were built.
- Serious Sam remains launch-blocked pending NDK 28.2.13676358 build, ELF/JNI/DT_NEEDED/16 KB verification and Android-device testing.
- The seven-engine matrix remains incomplete; six engines are awaiting verified Android ARM64 native libraries.
- The required eight commercial GRO archives must be supplied by the user. External mods are not yet supported.
