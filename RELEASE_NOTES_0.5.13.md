# OAgin 0.5.13 — pre-build audit corrections

## Fixed

- Corrected the launcher header and Settings/About app-version labels from the stale 0.5.8 string to 0.5.13.
- Increased the Android `versionCode` to 21 and kept `versionName` consistent at 0.5.13.
- Updated the Android CI workflow to install the same pinned Android SDK Platform 36, Build-Tools 36.0.0, NDK 28.2.13676358 and SDK CMake 3.22.1 required by the native build script.
- Changed CI to run the JVM unit tests and the verified OpenJK native build/APK pipeline, rather than only producing an APK without running the project's native ELF/provenance/APK gates.
- Kept the OpenJK runtime fail-closed: the source package does not claim that ARM64 libraries or a playable APK exist before an actual NDK build and device test.

## Audit baseline

The OpenJK pre-build source audit fixes recorded in `docs/VALIDATION_0.5.12.md` remain in place, including touch input release, multi-pointer ownership, app-pause release, native-host session protection, Android SONAME module loading, GBM/KMSDRM disablement, pinned dependency/toolchain versions and archive source identity.

The 0.5.13 validation report records all checks rerun for this release. Commercial Jedi game data is not bundled.
