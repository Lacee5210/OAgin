# OAgin 0.5.75

## Outlast Linux Engine Core integration

- Add the OAgin-owned SDL2 Android Activity and legacy launch adapter for the separately distributed Outlast ARM64 Linux Core.
- Register Outlast in the game catalogue and Engine Registry, and provision `OAgin/Games/Outlast/` after Core activation.
- Load the installed, SHA-256-verified Outlast Core from app-private storage; the native libraries remain outside the base APK.
- Add bounded validation of the complete user-owned Linux installation before launch: ELF64 x86-64 executable, non-empty `Engine/` and `OLGame/` trees, safe paths, no symbolic links, at most 50,000 files and 8 GiB total.
- Identify Windows-only `Binaries/Win32/OLGame.exe` and `Binaries/Win64/OLGame.exe` data as incompatible with the Linux Core. Renaming a Windows executable does not convert it to Linux ELF.
- Add Android JVM and Python regression coverage for platform discrimination, incomplete game-data trees and the isolated Core build path.
- Include the required Outlast MIT and SDL2 zlib notices in the APK assets.

## Compatibility and validation

- Outlast requires the user's complete GOG Linux game installation: `Binaries/Linux/OLGame.x86_64`, `Engine/` and `OLGame/`.
- This Core is single-player; external mods remain disabled until their loading paths are verified.
- The Outlast native Core is an independently published Engine Core. The 0.5.75 APK contains the Java/SDL host and adapter, not the commercial game data or the Outlast native Core libraries.
- Successful APK packaging and source tests do not establish device gameplay. Physical-device launch, graphics, audio, input, pause/resume and save/load checks remain separate validation gates.

## Distribution

- Stable GitHub Release `v0.5.75` published on 2026-12-18 at 10:49:18 UTC and verified as the repository's `latest` release.
- APK size: 216,480,233 bytes.
- APK SHA-256: `bf877367b115d74349fad136dee446ce34f0250e6f041dedcdafbdab0e58effe`.

- versionCode: 83
- versionName: 0.5.75
- Application-only update. Previously verified ARM64 Engine Core Releases are reused unchanged; no engine-native rebuild is required.
- APK asset name: `OAgin-v0.5.75-Android-ARM64-debug.apk` with its matching `.sha256` sidecar.
