# OAgin 0.5.27 — Windows 11 / no-WSL ARM64 build system

## Added

- Windows 11 PowerShell bootstrap for MSYS2 UCRT64, JDK 21 and the Windows Android SDK command-line tools.
- SHA-256 verification for the downloaded Windows Android command-line-tools archive.
- SDK Manager installation of Android Platforms 35/36, Build Tools 36.0.0, CMake 3.22.1 and the exact NDK r27c/r28c/r29 revisions used by the engine pipelines.
- Shared NDK host resolver for Linux, macOS and Windows `windows-x86_64` prebuilt tools.
- Windows-host LLVM tool support in the Serious Sam, Chocolate Doom, uHexen2, QuakeSpasm, ioquake3, dhewm3 and Yamagi build paths.
- PowerShell preflight/build entry points and a native-only build option that skips APK packaging after all engine libraries pass the runtime matrix verifier.
- Windows build guide and engine-coverage matrix distinguishing registered engines from actual Android-native build integrations.

## Fixed

- Corrected the Yamagi aggregate build path to call `tools/build_yamagi_android_arm64.sh`.
- Replaced remaining Linux NDK host-tool paths in the Windows-relevant build steps with host-tag resolution.
- Switched Unix-style Gradle wrapper invocations to `bash ./gradlew` for MSYS2 compatibility.
- Removed a symlink requirement from the uHexen2 SDL include staging step for NTFS/Windows hosts.

## Explicit limitations

- The current aggregate ARM64 build still covers 11 integrated native engine paths, not all 14 `EngineRegistry` entries.
- Zandronum and DarkPlaces remain catalogue-only; openQ4 is currently dependency-source material rather than a complete Android-native Quake 4 runtime.
- Xash3D requires a full recursive Git checkout; GZDoom requires an explicit reviewed commit pin; GL4ES is fetched at the exact commit already locked by the OpenJK dependency manifest.
- No Windows host or physical Android device is available in this build workspace. PowerShell scripts were statically reviewed; Windows compilation and gameplay testing must be run on the user's Windows host.
