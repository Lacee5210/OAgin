# Outlast Linux ARM64 Core

## Decision and compatibility boundary

OAgin uses the Linux release of the user's GOG Outlast installation together with the open-source Android port at https://github.com/zwaetschge/outlast-android, pinned to commit 92f2795cac9b265b83dd58441b2623380ec7436d.

The Android port executes the original Linux x86-64 game executable through its Cranelift-based ARM64 Lazy JIT. It does not convert the Windows executable, and it does not require the Windows recompilation. This Core therefore accepts only:

- Binaries/Linux/OLGame.x86_64 — little-endian ELF64, machine EM_X86_64.
- Engine/.
- OLGame/.

A Windows OLGame.exe, a Windows-only game directory, a 32-bit Linux executable, or a partial installation is rejected before launch. The game must come from the user's own GOG Linux installer; the Core build does not download, extract, transform, or redistribute commercial game data.

## Runtime architecture

- Android target: arm64-v8a, API 29 or newer.
- Native build: Android NDK 27.3.13750724.
- Rust target: aarch64-linux-android, using the matching API-29 NDK linker.
- Engine entry point: liboutlast.so.
- SDL2 2.32.10: fetched from the official libsdl-org/SDL repository at commit 5d249570393f7a37e037abf22cd6012a4cc56a71, then namespaced as libOLSL.so. The Outlast port's source checkout references this SDL tree but does not vendor it; the build fetches this separate pinned dependency and checks the exact upstream version.
- SDL Java namespace: com.oagin.outlast.sdl.
- Outlast Activity/JNI namespace: com.oagin.app.engine.outlast.
- Android process: :outlast.
- The APK's existing Core installer validates the Release archive checksum, runtime manifest, ELF architecture, 16 KB load-segment alignment, library hashes and dependency order. The Activity then loads the verified Core from OAgin's private app storage.

The SDL Java/JNI namespace and SDL ELF SONAME are deliberately unique so Outlast cannot collide with other SDL-based engines in the same OAgin installation. The Android Java host is an app-side integration; native libraries remain an independently downloadable Core.

## Pinned native build dependencies

The pinned Outlast Android-port commit references `third_party/SDL2-2.32.10-src`, but does not vendor that directory in its clean Git checkout. The Outlast-only builder fetches the official `libsdl-org/SDL` source repository at immutable commit `5d249570393f7a37e037abf22cd6012a4cc56a71`, associated with SDL 2.32.10. It validates the exact version fields and the upstream license file before starting the Rust or CMake build. The checkout is stored below the ignored per-engine source cache and is not included in the published native Core.

The cache root is initialized before the SDL source path is derived. The builder checks out only the pinned Outlast and SDL commits, keeps all generated files in the Outlast cache/output directories, and invokes no other engine builder.

## Build one engine only

Run the existing per-engine workflow with engine=outlast, or invoke the selected builder on a configured NDK host:

    bash scripts/build_one_android_arm64.sh outlast

This selection invokes only scripts/build_outlast_android_arm64.sh. It does not invoke another engine builder and does not assemble the combined OAgin APK. The build uses a pinned upstream commit, an isolated Rust/Cargo home, a per-engine build directory, and the Outlast-only NDK selection.

Expected build output:

    outlast-core/
      native-libs/arm64-v8a/libOLSL.so
      native-libs/arm64-v8a/liboutlast.so
      oagin-outlast-runtime.json
      licenses/

The independent Release archive is named OAgin-ARM64-outlast-<run-id>.tar.gz and is published with the existing oagin-engine-outlast-<run-id> tag convention. The archive contains only the native Core, its runtime manifest, and source/license notices. It never contains the GOG executable, game assets, saves, or user configuration.

## GOG installation on the device

Install the Linux version of Outlast from the user's GOG library on a Linux system and copy the installed game directory contents to:

    OAgin/Games/Outlast/
      Binaries/Linux/OLGame.x86_64
      Engine/
      OLGame/

OAgin creates the Games/Outlast folder automatically. When the game directory is accessed through Android's Storage Access Framework, OAgin stages the full directory into the selected profile's private persistent storage on first launch. Repeated launches reuse a complete staged copy. Direct file-backed installations can be launched from their existing folder without an additional copy.

The user's source game files remain in their selected folder. The public Core Release and this repository must never contain the user's GOG files.

## Current limitations and validation gates

- External mods are disabled until the Linux port's mod search paths are verified.
- This Core is single-player; multiplayer support is not claimed.
- The Android game Activity and native Core have not yet been compiled together on the self-hosted runner.
- No physical-device startup, rendering, audio, input, save/load, or gameplay test is claimed.
- androidDeviceSmokeTested remains false until those checks are performed on the target device.
- A successful native Core build is not sufficient to mark the game playable; the APK host integration and real GOG Linux data must also pass the device smoke test.

## Source and notices

- Android port: https://github.com/zwaetschge/outlast-android, MIT, pinned commit above. The MIT notice is preserved in the Core archive.
- SDL2 2.32.10: official source libsdl-org/SDL at commit 5d249570393f7a37e037abf22cd6012a4cc56a71, zlib license. The exact upstream LICENSE.txt is copied into the Core archive.
- Original Outlast game code and content remain proprietary and are supplied only by the user through the GOG Linux installation.
