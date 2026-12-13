# dhewm3 Android runtime integration — OAgin 0.5.22

## Scope

This module integrates dhewm3 1.5.5 for DOOM 3 retail 1.3.1 and Resurrection of Evil as an isolated, offline, single-player Android runtime. It is a source integration/build pipeline, not a completed Android ARM64 binary release. The app adapter refuses to launch until all native-library, provenance and APK checks pass.

## Source and dependency pins

| Component | Version | Source archive SHA-256 |
|---|---|---|
| dhewm3 | 1.5.5 | `cf8bc8f502b5d6a9ed86e63bb5cb71b8eb273002b84e201ab1b6f703ce720600` |
| SDL | 2.32.10 | `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165` |
| OpenAL Soft | 1.25.2 | `fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894` |

`third_party/sources/` contains the pinned upstream source archives. `scripts/prepare_dhewm3_source.py` checks the exact hashes, rejects unsafe archive paths/symlinks and prepares the source trees in `.build/dhewm3/`. SDL Java/JNI code is relocated together to `com.oagin.dhewm3.sdl`.

## Android runtime layout

- Gradle module: `:dhewm3-runtime` (`com.oagin.dhewm3.runtime`).
- Activity: `com.oagin.dhewm3.Dhewm3Activity`, non-exported and isolated in process `:dhewm3`.
- SDL JNI namespace: `com.oagin.dhewm3.sdl`.
- SDL SONAME/loader: `libD3SL.so` / `D3SL`.
- Engine SONAMEs: `libdhewm3.so` for DOOM 3 and `libdhewm3roe.so` for Resurrection of Evil.
- C++ runtime: pinned NDK `libc++_shared.so`.
- Graphics: SDL-created GLES2 context with GL4ES linked statically; no shared `libGL.so` is added.
- Audio: OpenAL Soft linked statically with Android OpenSL ES.

The expected Android `arm64-v8a` library set is exactly:

```text
libD3SL.so
libdhewm3.so
libdhewm3roe.so
libc++_shared.so
```

`libc++_shared.so` is the only native basename intentionally shared between modules. The app uses `pickFirst` for that filename only, while the global runtime-matrix verifier requires every provider to declare the same exact SHA-256 value. Other duplicate `.so` basenames remain a hard error.

## Game data and launch profiles

DOOM 3 base game requires the nine original 1.3.1 archives:

```text
base/pak000.pk4
base/pak001.pk4
base/pak002.pk4
base/pak003.pk4
base/pak004.pk4
base/pak005.pk4
base/pak006.pk4
base/pak007.pk4
base/pak008.pk4
```

Resurrection of Evil additionally requires:

```text
d3xp/pak000.pk4
d3xp/pak001.pk4
```

The launch planner validates archive structure and bounds, entry count and expanded-size ceilings, unsafe/absolute/traversal names, duplicate/case-colliding entries and canonical path containment. The installer copies only required PK4s into application-private profile storage. Config, save and user-write directories are kept separate per game profile. Commercial PK4 files are not bundled in this source package or APK.

External mods are disabled until their DLL/native-code and filesystem behavior is separately reviewed.

## Network and security boundary

Android builds replace the engine networking implementation with `android_net_disabled.cpp`, which exposes the required engine symbols without providing socket/DNS/send/receive implementations. The launch plan also sets dedicated-server mode and the network port to disabled values. Online downloads, server hosting, multiplayer and external mods are not supported by this OAgin integration. This intentionally narrows the initial port to offline single-player.

## Build

Required toolchain:

- Android SDK Platform 36.
- Android NDK `28.2.13676358`.
- CMake and Ninja.
- A complete GL4ES source checkout available through `GL4ES_SOURCE_DIR` (not silently fetched or fabricated by the build).
- Linux host with NDK `llvm-readelf` available.

Run source preparation and Android build:

```bash
python3 scripts/prepare_dhewm3_source.py
export ANDROID_SDK_ROOT=/path/to/android-sdk
export ANDROID_NDK_HOME=/path/to/android-sdk/ndk/28.2.13676358
export GL4ES_SOURCE_DIR=/path/to/full/gl4es/checkout
bash scripts/build_dhewm3_android_arm64.sh
```

The Android builder produces base and RoE engine libraries separately, stages the exact four-library set, runs `scripts/verify_dhewm3_native.py`, then writes provenance through `scripts/write_dhewm3_provenance.py`. It rejects missing source/toolchain dependencies before CMake and must not leave a success manifest on failure.

For a host-only source/link smoke test (not Android):

```bash
bash scripts/build_dhewm3_host_release.sh
```

CURL is disabled in the host smoke build to avoid accidental coupling to host libcurl/TLS libraries. This does not alter the Android no-network stub.

## Verification requirements

The native verifier checks the exact library inventory, ELF64 little-endian AArch64 `ET_DYN`, unique `DT_SONAME`, dependency closure, `SDL_main` export, 16 KB `PT_LOAD` alignment and SHA-256 provenance. The app status gate independently checks the installed libraries and hashes before enabling launch. The final APK verifier checks the packaged native inventory against each runtime manifest.

Current manifest state in this workspace:

- `nativeBuildCompleted=false`
- `native16kAligned=false`
- `androidApi29BuildVerified=false`
- `nativeLibrariesPackaged=[]`
- `androidDeviceSmokeTested=false`

The SDK/NDK is unavailable in this workspace, so no Android ARM64 `.so`, merged APK or device result is claimed. The host CMake configure passed, but the full host target did not finish within the available execution window; no host executable is asserted. Any completed host output would be x86-64 Linux only. See [`VALIDATION_0.5.22.md`](VALIDATION_0.5.22.md) for exact checks and test counts.
