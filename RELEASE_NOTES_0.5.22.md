# OAgin 0.5.22 — dhewm3 / DOOM 3 Android source integration

## Added

- Added `:dhewm3-runtime`, `Dhewm3RuntimeAdapter`, isolated `Dhewm3Activity` and explicit DOOM 3 / Resurrection of Evil launch profiles.
- Added pinned dhewm3 1.5.5, SDL 2.32.10 and OpenAL Soft 1.25.2 source archives and safe source preparation.
- Added dedicated SDL native library `libD3SL.so`, loader token `D3SL` and Java/JNI package `com.oagin.dhewm3.sdl`.
- Added separate base and RoE native engine targets (`libdhewm3.so`, `libdhewm3roe.so`) and a four-library native inventory with hash-pinned NDK `libc++_shared.so`.
- Added statically linked GL4ES/GLES2 graphics compatibility configuration and static OpenAL Soft/OpenSL ES audio backend configuration.
- Added bounded PK4 validation, per-profile private game-data staging, save/config paths and touchscreen input.
- Added offline-only Android networking stub, server-mode/port disablement and external-mod rejection.
- Added reproducible native build, ELF verifier, runtime provenance writer, APK/runtime matrix integration and host Release smoke script.

## Validation

- Full project Python regression suite: **132/132 passed**.
- dhewm3 Java launch-plan/security harness: **13/13 passed**.
- Host x86-64 Linux CMake configuration: passed; the full compile attempt was stopped by the workspace time limit during SDL/OpenAL compilation, without a compiler diagnostic. Not an Android build.
- Synthetic AArch64 four-library ELF verifier fixture: passed; temporary test artifacts are not bundled.
- SDL/JNI namespace and native basename collision audits: passed.
- ZIP source integrity: verified at release packaging.

## Explicitly not completed

- Android SDK Platform 36 and Android NDK `28.2.13676358` are absent, so Android ARM64 native libraries and the merged APK were not built.
- No device renderer/audio/touch/lifecycle test was performed.
- Runtime manifest flags remain false, no native `.so` files are staged for dhewm3, and the app continues to block launch.
- The initial Android integration is offline single-player only. Multiplayer, server hosting, online networking/downloads and external mods are disabled.
- Commercial DOOM 3 / Resurrection of Evil PK4 game data is not included.
