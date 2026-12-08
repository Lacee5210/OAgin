# OAgin 0.5.17 validation report

## Source and host-native checks

- Chocolate Doom source version: 3.1.1; source archive SHA-256: `28103163063ff1485a91321136cb57dd8ee4455c750f8e75eeb00566825bca96`.
- SDL source version: 2.32.10; source archive SHA-256: `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`.
- Host CMake Release configuration and build completed for `chocolate-doom`, `chocolate-heretic`, `chocolate-hexen` and `chocolate-strife`.
- The build produced `libCDSL.so`, `libcdoom.so`, `libcheretic.so`, `libchexen.so` and `libcstrife.so`.
- `readelf -d` confirmed exact `DT_SONAME=libCDSL.so` for the SDL library and `DT_NEEDED=libCDSL.so` for each engine frontend. Each engine frontend has its expected own `DT_SONAME`.
- An initial malformed `libCDSL.so.` SONAME was detected, fixed with explicit linker control, and rechecked after a fresh Release link.
- `verify_chocolate_doom_apk.py` has synthetic-package tests covering valid hash inventories and tampered native library rejection.

## Regression tests

- Python regression tests: **70/70 passed** on the final clean run. The suite also exercises the combined APK verifier with a synthetic ARM64 payload and verifies that modified native-library hashes are rejected.
- Shell syntax: all repository `scripts/*.sh` files passed `bash -n` on the final run.
- Python syntax: all repository runtime/build helper scripts and test modules passed `py_compile`.
- Runtime matrix: 5 integrated engine adapters; only OpenJK has an already-present, structurally verified Android ARM64 native bundle. Chocolate Doom's host Release shared libraries are not counted as Android ARM64 runtime binaries.
- Strict all-engine native matrix remains expected to fail until all five runtime manifests have exact native library inventories and verified hashes.

## Android validation not performed

This workspace has no configured `ANDROID_HOME`, `ANDROID_SDK_ROOT` or `ANDROID_NDK_HOME`; `adb`, Android `android.jar`, NDK toolchains and Android platform/build-tools are unavailable. Therefore:

- No `arm64-v8a` Android CMake/NDK compilation was performed.
- No Gradle Android build or JVM/Android unit-test task could be executed here.
- No final APK was assembled, so APK packaging/hash verification remains for CI or a configured Android build host.
- No device renderer, audio, touch, gamepad, suspend/resume or IWAD compatibility tests were performed.

The Chocolate Doom manifest intentionally retains `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29Verified=false` and an empty packaged-library inventory. The OAgin app does not expose Chocolate Doom as launch-ready until the NDK builder and verification flow pass. It is source-integrated, not yet device-playable.
