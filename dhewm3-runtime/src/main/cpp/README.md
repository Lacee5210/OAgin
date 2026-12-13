# dhewm3 Android native build

The reviewed source preparation is performed by `scripts/prepare_dhewm3_source.py`.
It extracts pinned dhewm3 1.5.5, SDL 2.32.10 and OpenAL Soft 1.25.2 archives,
relocates SDL Java and JNI together, and patches the upstream CMake, SDL entry
point, storage path and GL4ES integration. The build script configures upstream
`neo/` as the top-level CMake source and uses
`oagin_android_dependencies.cmake` through `CMAKE_PROJECT_dhewm3_INCLUDE`.

Two offline-only variants are produced: `libdhewm3.so` (base game) and
`libdhewm3roe.so` (Resurrection of Evil). SDL is `libD3SL.so`; OpenAL Soft and
GL4ES are linked statically. Android networking is replaced by
`sys/oagin/android_net_disabled.cpp`, so the runtime cannot make multiplayer,
DNS or socket connections. This is a security boundary, not merely a UI toggle.

A successful host build is not an Android build. The runtime manifest remains
blocked until NDK r28.2.13676358 emits all three AArch64 ELF shared libraries,
which pass SONAME, dependency closure, exported `SDL_main`, SHA-256 and 16 KB
`PT_LOAD` alignment checks. Physical device graphics/audio/input testing is a
separate required sign-off.
