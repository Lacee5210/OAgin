# OAgin 0.5.26 — ARM64 runtime readiness audit

> **Historical snapshot:** the 1/11 result and missing SDK/NDK inventory below describe the OAgin 0.5.26 workspace at the time of that audit, not the later packaged release. OAgin 0.5.43 subsequently passed the combined eleven-engine artifact and APK verification workflow. OAgin 0.5.44 is an application-only update; its current package state is documented in [`../BUILD_STATUS.md`](../BUILD_STATUS.md) and [`VALIDATION_0.5.44.md`](VALIDATION_0.5.44.md).

**Verified Android ARM64 runtimes: 1/11**

This audit distinguishes source presence from a verified Android native runtime. It does not claim a build completed unless the manifest, actual JNI library inventory, ELF architecture, SHA-256 provenance and 16 KB PT_LOAD alignment all agree.

## Integrated runtime modules

| Module | Required NDK | Packaged `.so` | State | Issues |
|---|---|---|---|---|
| chocolate-doom-runtime | 27.2.12479018 | 0/5 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| dhewm3-runtime | 28.2.13676358 | 0/4 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| fteqw-runtime | 27.2.12479018 | 0/1 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| gzdoom-runtime | 27.2.12479018 | 0/7 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| ioquake3-runtime | 28.2.13676358 | 0/2 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| openjk-runtime | 28.2.13676358 | 9/9 | VERIFIED | — |
| quakespasm-runtime | 28.2.13676358 | 0/2 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| serioussam-runtime | 28.2.13676358 | 0/2 | PENDING | nativeBuildCompleted is not true; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| uhexen2-runtime | 28.2.13676358 | 0/2 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| xash3d-runtime | 29.0.14206865 | 0/2 | PENDING | nativeBuildCompleted is not true; nativeBuildAbi is not arm64-v8a; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |
| yamagi-runtime | 28.2.13676358 | 0/4 | PENDING | nativeBuildCompleted is not true; native16kAligned is not true; nativeLibrariesPackaged differs from nativeLibrariesExpected |

## Android SDK / NDK prerequisites

| Package | Present | Path |
|---|---:|---|
| SDK Platform 35 | No | `/mnt/data/oagin_work/android-sdk/platforms/android-35/android.jar` |
| SDK Platform 36 | Yes | `/mnt/data/oagin_work/android-sdk/platforms/android-36/android.jar` |
| Build-Tools 36.0.0 | Yes | `/mnt/data/oagin_work/android-sdk/build-tools/36.0.0/aapt2` |
| Platform-Tools adb | Yes | `/mnt/data/oagin_work/android-sdk/platform-tools/adb` |
| SDK CMake 3.22.1 | No | `/mnt/data/oagin_work/android-sdk/cmake/3.22.1/bin/cmake` |
| Android NDK 27.2.12479018 | No | `/mnt/data/oagin_work/android-sdk/ndk/27.2.12479018/source.properties` |
| Android NDK 28.2.13676358 | No | `/mnt/data/oagin_work/android-sdk/ndk/28.2.13676358/source.properties` |
| Android NDK 29.0.14206865 | No | `/mnt/data/oagin_work/android-sdk/ndk/29.0.14206865/source.properties` |

## Retained engine/dependency source archives

| Archive | SHA-256 | Result |
|---|---|---|
| OpenJK-master.zip | `f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295` | PASS |
| xash3d-fwgs-master.zip | `060740d6590206b835b37127d656df278d81bab09c07b3e3ea236b968785b422` | PASS |
| gzdoom-master.zip | `094384c08e291ffd5f3a77981ea5531283f9138f2d073de02f050c8a685f61ef` | PASS |
| UZDoom-trunk.zip | `2f1eec17bd741d9d693cf0365caf48b4d79536842a79eecd8141df609b06b947` | PASS |
| iortcw-master.zip | `3d562383dc8962b466304c2a20ae2ec747d7c99b3fbed81d18eb4089a2a9331a` | PASS |
| openarena-engine-master.zip | `fa7a3c15bd5fced72ece685c1fce6178fe4ccba1383494cd000c361d1f064c49` | PASS |
| thedarkmod.2.14.src.zip | `ec0d8b70305474f2fe11e8eb768110e0707b04eae852eb1e9ab3434c13267b2d` | PASS |
| openq4-0.14.1-android-dependency-sources.zip | `509af7c29a74674845798754bd0bdce9867260657099b2f9c969e76bbf7f3207` | PASS |
| chocolate-doom-master.zip | `28103163063ff1485a91321136cb57dd8ee4455c750f8e75eeb00566825bca96` | PASS |
| dhewm3-master.zip | `cf8bc8f502b5d6a9ed86e63bb5cb71b8eb273002b84e201ab1b6f703ce720600` | PASS |
| fteqw-master.zip | `f3a743e8ad36e8b692a2fc3e2083afc9bc3e47a6c0a3d37179a2a8a3042f90e5` | PASS |
| ioq3-main.zip | `18c8e7dcd42d1d4c31189020fcd0a4178ffbee9bb43c322cdc8d8f2cbc0e0023` | PASS |
| quake2-8.70.zip | `f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5` | PASS |
| quakespasm-master.zip | `17f52bc708d4c5cf4c7caabb2a53e3711b2ef74fdd0cdfa0eed1daa73844c4a4` | PASS |
| uhexen2-master.zip | `4fd8f9e632d69df6cd39d7777d4122af7ceec61f2d309b6bad8c2bb8bda2cb71` | PASS |
| SDL2-2.32.10.tar.gz | `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165` | PASS |
| openal-soft-1.25.2.tar.gz | `fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894` | PASS |

## Additional engine-source candidates

- **Quake 4 / OpenQ4** — `dependency-source-only`. The retained ZIP contains SDL3 and OpenAL Soft source dependencies, not the OpenQ4/Quake 4 engine source. No Quake 4 ARM64 runtime can be built from it.
- **Return to Castle Wolfenstein / iortcw** — `source-only`. The iortcw source ZIP is retained, but no OAgin Android Activity/JNI/native Android port module or ARM64 ELF output is present.
- **The Dark Mod** — `source-only`. The source ZIP is retained, but there is no Android platform layer/runtime module or ARM64 ELF output.
- **OpenArena engine fork** — `covered-by-ioquake3-profile`. The OpenArena game profile currently runs through the ioquake3 runtime; the separate OpenArena engine source is retained for review, not built as a second runtime.
- **Wolfenstein 3D original DOS source** — `excluded-license`. The uploaded source snapshot has restrictive license terms and is excluded from the release package and runtime catalog.

## Validation boundary

A module with source code, Android Gradle configuration, or an expected library list is not a completed runtime. A runtime is counted only when the native ELF files exist and every recorded verification passes. Device playability still requires a physical Android smoke test of rendering, audio, controls, app pause/resume and game-data loading.
