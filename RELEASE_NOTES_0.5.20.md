# OAgin 0.5.20 — QuakeSpasm source integration

## Added

- Integrated QuakeSpasm 0.97.1 as a dedicated Android library module and registered runtime adapter.
- Added original Quake, Scourge of Armagon and Dissolution of Eternity profiles with private PAK staging and `-hipnotic` / `-rogue` launch flags.
- Added PACK archive validation, duplicate/case-collision rejection, canonical path confinement and symlink-escape checks.
- Added isolated SDL 2.32.10 Java/JNI namespace and `libQS2S.so` SONAME. The relocator also updates SDL's native `SDL_JAVA_PREFIX`.
- Added a QuakeSpasm GLES2 context request and explicit, statically linked GL4ES init/teardown bridge.
- Added an NDK/CMake/Ninja ARM64 builder and native ELF/SONAME/dependency/hash/16 KB verification. GL4ES must be supplied as a clean Git checkout with a full reviewed commit SHA.
- Added touch controls and profile-private save/config directories.

## Fixed during final review

- Removed a duplicate GL4ES initialization-flag declaration in `gl_vidsdl.c` that would have caused a native compile error.
- Added canonical containment validation for optional base `id1/pak1.pak`; symlinks cannot point outside the private game-data root.
- Updated the aggregate native build matrix from seven to eight runtime modules.

## Verification boundary

The current regression suite passes 109/109 tests and the Java launch-plan harness passes 10/10 cases. No Android SDK/NDK or pinned GL4ES checkout was available, so QuakeSpasm ARM64 `.so` files and the combined APK were not built. The manifest remains fail-closed and device gameplay is not claimed.
