# OAgin 0.5.21 — ioquake3 Android source integration

## Added

- Dedicated `:ioquake3-runtime` Android module and `Ioquake3RuntimeAdapter`.
- Quake III Arena, Quake III: Team Arena and OpenArena profile routing.
- Pinned ioquake3 1.36 and SDL 2.32.10 source inputs with SHA-256 verification.
- Android shared-library build path for `libioquake3.so`, GLES2-first renderer setup and a unique SDL library/namespace (`libQ3SL.so`, `Q3SL`, `com.oagin.ioquake3.sdl`).
- Quake PK3 central-directory, QVM, path containment and profile-private staging checks.
- SDL touchscreen controls with relative-look pad and lifecycle input release.
- Per-engine native ELF verifier, provenance writer, APK verifier and inclusion in the nine-engine ARM64 matrix/build orchestrator.

## Validation

- 120/120 project regression tests passed.
- ioquake3 integration suite 11/11 and JVM launch-plan/security harness 10/10 passed.
- Host Linux Release CMake build succeeded for ioquake3 and SDL2 source targets.
- SDL SONAME/JNI namespace and declared native filename collision audit passed.
- Combined APK verifier test fixture passed across all nine engine manifests and rejected a tampered engine asset.

## Runtime status

This is a source integration release. No Android SDK/NDK or `adb` was available in the build workspace, so Android ARM64 libraries and a combined APK were not produced. The ioquake3 manifest remains fail-closed. The global ARM64 matrix remains 1/9 (OpenJK only), and no new engine is declared playable until native binary verification and device testing pass.
