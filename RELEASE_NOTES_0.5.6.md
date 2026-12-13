# OAgin 0.5.6 — Xash3D SDL/JNI Android integration

## Implemented

- Added an OAgin-owned `su.xash.engine.XashActivity` based on the exact upstream SDL Android Activity contract.
- Added isolated `:xash3d` process execution to protect the OAgin launcher process from upstream Xash3D's native-global teardown behavior.
- Declared the internal Activity, OpenGL ES 2.0 minimum, optional touchscreen/gamepad features and runtime Internet/vibration permissions in the runtime library manifest.
- Added the SDL Android Java-source importer, requiring upstream SDL `release-2.32.8` and preserving the SDL license notice.
- Extended the native import pipeline to create provenance only after clean source/submodule, pinned SDL/HLSDK source, native ELF, 16 KB page alignment and dependency-closure checks pass.
- Added native-library SHA-256 values to provenance and on-device runtime readiness verification.
- Added OAgin APK verification for `XashActivity`/`SDLActivity` DEX presence, exact ARM64 `.so` inventory, per-library hashes and absence of bundled commercial GoldSrc PAK files.
- Added a reproducible Xash3D recursive-clone helper and a dedicated Windows 11/WSL2 build and runtime test guide.
- Added regression tests for ELF architecture/type, 16 KB alignment, unresolved native dependencies, symlink rejection, Activity isolation and fail-closed source checks.
- Hardened GoldSrc PAK validation: validates each directory entry path and payload bounds, reads complete headers, and treats `pak1.pak` as optional while validating it when present.
- Prevented launch-time environment extras from overriding the Activity's reserved game-library and extras-Pak variables.
- Bumped the app version to 0.5.6 / versionCode 14.

## Not yet verified

- The uploaded Xash3D ZIP is not a full Git checkout and omits submodules. The container cannot resolve GitHub, so the required recursive checkout, SDL and HLSDK downloads could not be obtained here.
- This environment has no Android SDK/NDK installation and no Android device bridge. The upstream NDK build, OAgin Gradle build and APK verification were not run against real engine libraries.
- The runtime does not become launch-ready until the user's complete upstream checkout builds, all ARM64 `.so` files pass verification, SDL Java sources are imported, provenance is generated and the final OAgin APK passes verification.
- Physical-device tests (including HONOR 90 Lite), actual game startup, renderer, input, sound, suspend/resume, memory and stability remain outstanding.

## Important boundary

This release implements the Android Activity/JNI/SDL integration path and fail-closed build/import machinery. It does **not** claim that a runnable Xash3D ARM64 APK or playable Half-Life installation has been built in this workspace.
