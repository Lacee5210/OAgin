# Xash3D FWGS Android runtime integration (OAgin 0.5.6)

## What is integrated

OAgin owns the launcher UI and now supplies an internal `su.xash.engine.XashActivity` that extends the upstream SDL Android `SDLActivity`. The upstream SDL Java sources are imported from the SDL checkout fetched by Xash3D's own Android configure step, rather than replaced with an invented Activity implementation.

The OAgin Activity:

- loads `SDL2` before `xash`, matching the upstream XashActivity library-load order;
- sets `XASH3D_GAME`, `XASH3D_BASEDIR`, `XASH3D_CRASH_DIR` and `XASH3D_RODIR` before the engine starts;
- forwards only bounded launch arguments and constrained optional XASH3D environment pairs;
- starts in sensor landscape orientation;
- runs in the isolated `:xash3d` process. Upstream currently exits the process at Activity teardown to reset native globals; isolating it prevents that teardown from killing OAgin's launcher process.

The Activity is non-exported. Game data remains in OAgin's private staging tree. No commercial game data, external game APK, or upstream launcher UI is bundled.

## Source inputs and exact upstream constraints

The uploaded `xash3d-fwgs-master.zip` is a source-review snapshot only. It does not contain `.git` metadata or the Git submodule contents, and therefore cannot be used for a reproducible native build. Use a full recursive checkout:

```bash
./scripts/clone_xash3d_source.sh "$HOME/src/xash3d-fwgs"
export XASH3D_SOURCE_DIR="$HOME/src/xash3d-fwgs"
```

The clone script follows the upstream README's recursive clone instruction and explicitly initializes the two renderer submodules that upstream marks `update=none` (`3rdparty/nanogl` and `3rdparty/gl4es/gl4es`). OAgin's source verifier checks the Git commit, required Android submodule gitlinks and upstream `ndkVersion` before allowing a build.

The uploaded source snapshot declares:

- Android `compileSdk = 35`;
- exact NDK `29.0.14206865`;
- Android Gradle Plugin `9.0.1` and Gradle wrapper `9.2.1`;
- ABI filters including `arm64-v8a`;
- Android native configuration through `scripts/configure-ninja.py`.

That configure script obtains SDL `release-2.32.8` and the `mobile_hacks` branch of `FWGS/hlsdk-portable`. OAgin records the SDL and HLSDK source commits in the native provenance manifest; it refuses tracked local modifications, requires the SDL `release-2.32.8` tag and the HLSDK `mobile_hacks` branch, and preserves the SDL license notice.

## Windows 11 / WSL2 build prerequisites

Build inside the WSL2 Linux filesystem, not under `/mnt/c`, to avoid slow native build I/O. Required host tools are JDK 17, Python 3, Git, CMake, Ninja and the Android SDK command-line tools.

Install Android SDK Platform 35, Build Tools 35.0.0 and the exact upstream NDK:

```bash
sdkmanager --install \
  "platform-tools" \
  "platforms;android-35" \
  "build-tools;35.0.0" \
  "ndk;29.0.14206865"
```

Configure the SDK environment (adjust the path if the SDK is installed elsewhere):

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
export ANDROID_HOME="$ANDROID_SDK_ROOT"
export PATH="$ANDROID_SDK_ROOT/cmdline-tools/latest/bin:$ANDROID_SDK_ROOT/platform-tools:$PATH"
```

## Build and import order

From the OAgin repository root:

```bash
export XASH3D_SOURCE_DIR="$HOME/src/xash3d-fwgs"
./scripts/verify_xash3d_source.sh
./scripts/build_xash3d_upstream_android.sh
./scripts/build_oagin_xash3d_apk.sh
```

`build_xash3d_upstream_android.sh`:

1. invalidates previous native outputs and provenance before changing anything;
2. checks the full upstream Git checkout and required submodules;
3. checks the SDK Platform 35 and exact upstream NDK revision;
4. builds the upstream Android debug APK with at most two Gradle workers;
5. extracts every ARM64 `.so` from the upstream APK;
6. verifies ELF64/AArch64 headers, bounded program-header tables, 16 KB `PT_LOAD` alignment and non-system `DT_NEEDED` dependency closure;
7. imports the SDL 2.32.8 Android Java sources and license notice;
8. writes provenance only after all prior checks succeed.

The provenance manifest records the engine commit, SDL and HLSDK commits, NDK version, upstream APK hash, all native-library hashes and the complete library inventory. The Android runtime status gate re-computes each packaged `.so` SHA-256 on-device before it reports readiness. `build_oagin_xash3d_apk.sh` runs the OAgin unit tests, creates the APK, verifies the final APK's DEX/native-library inventory and removes the APK if any gate fails.

After the SDK/NDK build succeeds and USB debugging is enabled on the Android test device:

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb logcat -c
adb logcat -s SDLActivity XashActivity xash
```

Launch OAgin from the device launcher, import the original Half-Life game folder into OAgin's private game-data area, and start Half-Life from its game page. Do not invoke the non-exported Xash Activity directly from ADB; OAgin supplies its validated launch intent.

## Runtime safety and game data

- Half-Life launches with `gamedir=valve`.
- Blue Shift keeps `gamedir=valve` and receives `-game bshift`.
- `pak0.pak` is required for the selected game directory; `pak1.pak` is optional, but is validated if present. Expansion profiles also require the base `valve/pak0.pak`.
- PAK directory entries are checked for safe relative paths and in-file data bounds before launch.
- Opposing Force remains blocked until its separate compatible ARM64 game-library import/verification flow exists.
- Archive-only GoldSrc add-ons remain blocked; GoldSrc mods require actual game directories and compatible game libraries.
- OAgin never bundles commercial game PAK files.

## Release gates

A successful native build and OAgin APK verification are not the same as a playable runtime. Before marking Xash3D playable, test on a physical Android device:

1. APK installation and Activity launch;
2. SDL surface creation and first rendered frame;
3. OpenGL ES context, resolution changes and pause/resume;
4. touch, keyboard and controller input;
5. sound initialization and audio focus;
6. Half-Life game data validation and map startup;
7. save/load, process exit and return to OAgin;
8. at least 30 minutes of play with memory, frame-time and crash-log monitoring.

The OAgin workspace that produces this source release does not contain Android SDK/NDK, a full recursive Xash3D checkout or a connected device. Therefore native compilation, APK assembly and physical-device playability remain explicitly unverified here.
