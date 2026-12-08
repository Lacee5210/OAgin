# OAgin 0.5.25 — ARM64 runtime hardening

## Runtime changes

- Hardened the FTEQW Android Activity lifecycle: JNI library load after `super.onCreate`, private-storage runtime path validation, safe null-intent handling, surface attach/detach across pause/resume, and native shutdown off the UI thread.
- Removed FTEQW `System.exit()` calls. Native engine exit now finishes only its isolated Activity instead of terminating the OAgin host process.
- Isolated FTEQW and Serious Sam Activities in dedicated Android processes.

## Builder changes

- Added exact NDK `29.0.14206865` to bootstrap and strict environment preflight for the upstream Xash3D Android project.
- Made the aggregate native build fail early if API 35 or NDK r29 is missing, before partially building other engines.
- Exported the Xash3D NDK explicitly from the top-level builder.

## Validation

- Python regression suite: see `docs/VALIDATION_0.5.25.md`.
- FTEQW Java Activity compiled against Android API 36 `android.jar`.
- Bash syntax checks passed for the builder scripts.
- Current verified ARM64 binary matrix remains **1/11** (OpenJK only).
- No new engine `.so` binaries or APK were produced in this environment. Native compilation is blocked by missing API 35, SDK CMake 3.22.1, NDK r27c/r28c/r29, unavailable Google SDK network access, and external Git checkout requirements.

## Version

- `versionName`: `0.5.25`
- `versionCode`: `33`
- `minSdk`: `29`
- `targetSdk`: `36`
