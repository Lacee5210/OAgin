# Chocolate Doom Android runtime integration

## Scope and readiness boundary

OAgin 0.5.17 replaces the former Chocolate Doom catalogue-only descriptor with a dedicated Android runtime module and a concrete `EngineAdapter`. The port is based on Chocolate Doom 3.1.1 and SDL 2.32.10. The selected source archives are pinned by SHA-256 in `chocolate-doom-runtime/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json`.

The Android module is configured for `arm64-v8a` only and Android API 29+. It owns an SDL Activity, a relocated SDL Java/JNI namespace, four shared game entrypoints, touch controls, a native-library provenance manifest and an Android NDK build/verification script. Commercial IWADs and other commercial game data are not bundled.

**Current delivery status:** the full four-game source tree has successfully compiled as host Release shared libraries, with the correct namespaced SDL SONAME and engine `DT_NEEDED` references. The Android `arm64-v8a` compile has not been run in this workspace because no Android SDK/NDK is installed. The native manifest intentionally remains pending, the Android runtime readiness gate remains closed, and this source archive does not claim Chocolate Doom as playable.

## Native libraries and game routing

| Game family | Android shared object | Entry function |
|---|---|---|
| DOOM, DOOM II, Freedoom, Final Doom TNT/Plutonia | `libcdoom.so` | `SDL_main` |
| Heretic | `libcheretic.so` | `SDL_main` |
| Hexen | `libchexen.so` | `SDL_main` |
| Strife | `libcstrife.so` | `SDL_main` |
| SDL 2.32.10 Android host | `libCDSL.so` | SDL JNI bridge |

The game entrypoints all link against the exact `libCDSL.so` SONAME. The generic SDL name `libSDL2.so` is not used by this runtime. The Android Java classes are relocated to `com.oagin.chocdoom.sdl`; the game Activity is `com.oagin.chocdoom.ChocolateDoomActivity` and chooses exactly one game frontend per launch. For uncompressed APK packaging, the Activity resolves the selected already-loaded frontend by its SONAME when the extracted `nativeLibraryDir` path is absent, matching the OpenJK SDL host strategy.

The CMake patch changes the four game executable targets into shared libraries, preserves the upstream `SDL_main` entrypoint contract, sets the output filenames and adds 16 KB page-size linker flags for Android. The SDL target disables CMake's auto-generated versioned SONAME and explicitly links with `libCDSL.so`; this avoids an empty-version edge case that can generate a broken `libCDSL.so.` SONAME.

## OAgin launch path

1. `EngineRegistry` resolves the profile's `chocolate-doom` engine to `ChocolateDoomRuntimeAdapter`.
2. `ChocolateDoomRuntimeStatus` checks API 29+, the ARM64 ABI, the Activity/JNI classes, source and SDL archive hashes, exact native library inventory, per-library SHA-256 values, ELF architecture and the 16 KB attestation. It fails closed when any native binary or manifest entry is missing.
3. `MainActivity` stages the selected primary WAD and active add-ons into an app-private persistent profile session. The selected WAD becomes `game/iwad.wad`; add-ons keep their ordering beneath `mods/`.
4. `ChocolateDoomLaunchPlan` canonicalizes every path and rejects files outside the private staging root. The primary game data must be a structurally bounded IWAD. WAD add-ons must have valid IWAD/PWAD headers and bounded directories. DEH/BEX patches are limited to 16 MiB each; at most 32 add-ons can be active.
5. Per-profile `user_files/config` and `user_files/savegames` directories are created. The launcher passes `-iwad`, `-config`, `-savedir`, `-file` and `-deh` arguments as separate argv elements (not a shell command string).
6. The non-exported SDL Activity runs in the `:chocolate` process and loads `CDSL` followed by the selected game frontend. The touch overlay sends SDL key down/up events and releases held keys on pause and destroy.

Only `.wad`, `.deh` and `.bex` add-ons are currently accepted. PK3/ZIP and engine-specific packaging is deliberately not accepted by this classic Doom runtime adapter. Original commercial game data must be supplied by the user.

## Reproducible source/build flow

The source archives are retained under `third_party/sources/`; the vendored trees used by CMake are under `chocolate-doom-runtime/src/main/cpp/vendor/`. `scripts/import_chocolate_doom_runtime.sh` checks archive hashes, applies the idempotent upstream CMake patch and clears stale Android `.so` files and attestations before a rebuild.

```bash
export ANDROID_NDK_HOME="$ANDROID_SDK_ROOT/ndk/27.2.12479018"
export ANDROID_NDK_ROOT="$ANDROID_NDK_HOME"
bash scripts/import_chocolate_doom_runtime.sh
bash scripts/build_chocolate_doom_android_arm64.sh
```

The Android build requires CMake 3.22.1 or newer, Ninja and an NDK with the legacy `sources/android/cpufeatures/cpu-features.c` compatibility source used by the pinned SDL 2.32.10 CMake files. The build creates `arm64-v8a` Release libraries, copies the exact five-file inventory into `src/main/jniLibs/arm64-v8a/`, then runs `scripts/verify_chocolate_doom_runtime.py`. Only after all checks pass does the verifier write the native-build attestation and hashes to the provenance manifest.

After a complete OAgin APK build, `scripts/verify_chocolate_doom_apk.py app/build/outputs/apk/debug/app-debug.apk` compares the APK manifest and each packaged `.so` byte-for-byte against the attested hashes, and rejects a generic `libSDL2.so` collision.

## Verification performed for 0.5.17

- Full Chocolate Doom/SDL source archives match their pinned SHA-256 values.
- Host CMake Release build compiles the four game frontends as shared libraries.
- Host `readelf` confirms `libCDSL.so` has `DT_SONAME=libCDSL.so`; all four engine libraries have their expected SONAME and `DT_NEEDED=libCDSL.so`.
- A test found and fixed the invalid `libCDSL.so.` SONAME before release.
- Python regression tests cover engine registration, source provenance, JNI namespace relocation, SONAME fallback for modern uncompressed APK packaging, WAD/DEH/BEX launch checks, native build gates, APK-hash verification/tampering, SDL namespace uniqueness and the five-engine runtime matrix.

The host build is a source/link integration test only. It is not an Android ARM64 build. Android Gradle compilation, NDK ELF verification, final APK inspection and device tests remain required before enabling launch.
