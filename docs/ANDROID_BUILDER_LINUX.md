# OAgin Android ARM64 Builder — Linux setup

This guide documents the pinned Linux toolchain used by OAgin's per-engine Android ARM64 build scripts. Always treat the exact NDK selected by each engine builder as authoritative; do not infer that one installed NDK can replace another. It does not claim that a runtime is playable until its native ELF, APK packaging and physical-device checks pass.

## Pinned toolchain

| Component | Required version | Purpose |
|---|---:|---|
| Android Command-line Tools | 15859902 | `sdkmanager`, licenses and SDK package installation |
| Platform-Tools | current stable | `adb` and device interaction |
| SDK Platform | API 35 | Required by the upstream Xash3D Android Gradle project |
| SDK Platform | API 36 rev. 2 | OAgin `compileSdk` / `targetSdk` |
| Android Build-Tools | 36.0.0 | `aapt2`, `apksigner`, `zipalign` |
| Android SDK CMake | 3.22.1 | Pinned OpenJK Android build path |
| Host CMake | 3.31.0 or newer | Yamagi and other native CMake builds |
| Ninja | installed host version | Native build generator |
| JDK | 21 | Gradle daemon toolchain configured by this source release |
| Android NDK r27c | 27.2.12479018 | FTEQW, GZDoom and Chocolate Doom build paths |
| Android NDK r28c | 28.2.13676358 | OpenJK, uHexen2, Serious Sam, QuakeSpasm, ioquake3, dhewm3 and Yamagi build paths |
| Android NDK r29 | 29.0.14206865 | Exact NDK pinned by the upstream Xash3D Android Gradle project |
| Android NDK r30 | 30.0.16248370 | openQ4 / Quake 4 only; SDL3/OpenAL Android ARM64 port |

**Keep all engine NDK pins separate.** NDK r30 is an additional, dedicated requirement for openQ4 and must not replace the r27c, r28c or r29 packages used by other engines. A newer NDK does not automatically satisfy another engine's build assumptions. The exact packages are available via `sdkmanager`; r28c is also listed on Google's unsupported-version page. See the official [NDK downloads](https://developer.android.com/ndk/downloads) and [older NDK downloads](https://github.com/android/ndk/wiki/Unsupported-Downloads).

## Reuse the uploaded SDK archives

Put the four uploaded ZIP files into one directory, for example `~/Downloads/oagin-android-sdk/`:

- `commandlinetools-linux-15859902_latest.zip`
- `platform-tools-latest-linux.zip`
- `platform-36_r02.zip`
- `build-tools_r36_linux.zip`

Then from the OAgin source root:

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
export ANDROID_HOME="$ANDROID_SDK_ROOT"
export OAGIN_ANDROID_SDK_ARCHIVES="$HOME/Downloads/oagin-android-sdk"
bash scripts/bootstrap_android_builder_linux.sh
```

The bootstrap script imports the uploaded ZIPs if their matching SDK packages are not present, requests interactive license acceptance, and installs the additional pinned packages:

```text
platforms;android-35
platforms;android-36
build-tools;36.0.0
platform-tools
cmake;3.22.1
ndk;27.2.12479018
ndk;28.2.13676358
ndk;30.0.16248370
```

The two NDK packages are roughly 650–725 MB each. Keep several GB free for their extracted trees and native build output. The bootstrap script does not silently accept SDK licenses.

## Verify the environment

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
export ANDROID_HOME="$ANDROID_SDK_ROOT"
export ANDROID_NDK_R27="$ANDROID_SDK_ROOT/ndk/27.2.12479018"
export ANDROID_NDK_OPENJK="$ANDROID_SDK_ROOT/ndk/28.2.13676358"
export ANDROID_NDK_XASH="$ANDROID_SDK_ROOT/ndk/29.0.14206865"
export ANDROID_NDK_OPENQ4="$ANDROID_SDK_ROOT/ndk/30.0.16248370"
export PATH="$ANDROID_SDK_ROOT/platform-tools:$ANDROID_SDK_ROOT/build-tools/36.0.0:$ANDROID_SDK_ROOT/cmdline-tools/latest/bin:$PATH"

bash scripts/verify_android_builder_env.sh
```

The verifier checks JDK 21, host CMake, Ninja, SDK API 35/36, Build-Tools, `adb`, SDK CMake 3.22.1, all four exact NDK revisions, the NDK CMake toolchains and required LLVM/runtime files.

## Build only the new Quake 4 runtime

The openQ4 port uses its own NDK r30 toolchain and does not rebuild the other engine modules. On a prepared Linux host run:

```bash
bash scripts/build_one_android_arm64.sh openq4
```

The isolated workflow publishes a separate immutable motor artefact after native ELF, dependency, SONAME and 16 KB checks. The APK packaging workflow restores that artefact together with the previously verified engine artefacts; it does not compile them again.

## Additional source checkouts for the full 12-engine build

The supplied source ZIPs are retained for source inspection and offline preparation, but two upstream build paths deliberately require Git metadata/submodules, and GL4ES provenance also needs a full checkout:

- Xash3D FWGS: use a recursive upstream Git checkout and initialize the Android renderer submodules documented in `docs/ENGINE_PORTING_MATRIX.md`. The uploaded source ZIP alone is not sufficient.
- GL4ES: use a full `ptitSeb/gl4es` Git checkout, not the GL4ES directory vendored inside the OpenJK source snapshot.
- GZDoom Android port: `scripts/import_gzdoom_runtime.sh` fetches `https://github.com/manuelsiuro/GZDoom-Android-2026.git`; pin the exact reviewed commit with `OAGIN_GZDOOM_COMMIT`.

Before running the complete build, export:

```bash
export XASH3D_SOURCE_DIR="$HOME/src/xash3d-fwgs"
export GL4ES_SOURCE_DIR="$HOME/src/gl4es"
export GL4ES_EXPECTED_COMMIT="<40-character-reviewed-gl4es-commit>"
export OAGIN_GZDOOM_COMMIT="<40-character-reviewed-gzdoom-port-commit>"
```

Then run:

```bash
bash scripts/build_oagin_all_arm64.sh
```

This wrapper verifies the SDK/NDK prerequisites and the Git pin before invoking `scripts/build_all_arm64_runtimes.sh`. The aggregate build is intentionally fail-closed: it will not package the combined APK while any of the twelve native runtime manifests is incomplete or any native library fails the ARM64/16 KB/SONAME checks.

## Current validation boundary for this handoff

- SDK Platform 36 rev. 2, Build-Tools 36.0.0, Platform-Tools and Command-line Tools were imported and locally recognized in the preparation workspace.
- The current OAgin regression tests pass. The uploaded set does not include SDK Platform 35, SDK CMake 3.22.1, or the pinned Android NDK r27c/r28c/r29 packages. The workspace also cannot resolve Google's download host, so these missing packages could not be installed here.
- No new native `.so` files, combined APK or physical-device test are claimed in this handoff.
- The current native runtime inventory remains 1/11 verified: OpenJK. The remaining ten engines are source-integrated/build-prepared to varying degrees and remain blocked until their native builds pass verification.
