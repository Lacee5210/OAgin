# OAgin 0.5.76

## Yamagi Quake II standalone Engine Core

- Integrate the Yamagi Quake II 8.70 Core-only runtime loader in the isolated `:yamagi` SDL process.
- Keep the SDL Java Activity and OAgin launch adapter in the APK while excluding the four native Yamagi libraries and the native runtime manifest from the base APK.
- Verify the installed Core's pinned Yamagi 8.70 / SDL 2.32.10 provenance, NDK build provenance, exact native-library inventory, AArch64 ELF identity, 16 KB PT_LOAD alignment and SHA-256 hashes before loading the native runtime from app-private storage.
- Publish the independently downloadable Core as [oagin-engine-yamagi-48358104203](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-yamagi-48358104203). The package reuses the already successful Yamagi ARM64 native build and does not rebuild any engine.
- Retain the Quake II, The Reckoning and Ground Zero profiles and user-provided game-data import. Commercial Quake II data is not included in the APK or Core archive.

## Validation

- Python regression: 467 tests passed, 2 skipped.
- Android JVM unit tests passed; Java/Kotlin compilation succeeded.
- Shell syntax checks passed.
- APK verifier confirms all four Yamagi native libraries are excluded from the base APK and the Yamagi Activity / SDL Java host remains included.
- Physical-device smoke tests remain required for startup, GLES3 rendering, audio, touch/controller input, pause/resume and save/load. The Core is not yet attested as device-tested.

## Distribution

- versionCode: 84
- versionName: 0.5.76
- Application-only update. Previously built native Engine Cores are reused; no native engine rebuild is selected.
