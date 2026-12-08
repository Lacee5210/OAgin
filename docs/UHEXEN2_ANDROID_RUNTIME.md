# uHexen2 / Hammer of Thyrion Android runtime — OAgin 0.5.18

## Scope

This integration adds a distinct engine adapter for Hexen II and Hexen II: Portal of Praevus. The separate runtime is useful even though FTEQW also supports Hexen II: the profile can choose the Hammer of Thyrion implementation and its engine-specific configuration/compatibility behavior.

## Pinned inputs and license

- Engine: uHexen2 / Hammer of Thyrion 1.5.10, supplied archive `third_party/sources/uhexen2-master.zip`.
- Engine archive SHA-256: `4fd8f9e632d69df6cd39d7777d4122af7ceec61f2d309b6bad8c2bb8bda2cb71`.
- Engine license file: `docs/COPYING` in the upstream source (GPL-2.0).
- SDL: 2.32.10, `third_party/sources/SDL2-2.32.10.tar.gz`.
- SDL archive SHA-256: `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`.
- No commercial game data is shipped.

The upstream `patches/sdl2.patch` is documented by upstream as experimental. The source preparation tool records it as experimental and the runtime remains fail-closed; a host build does not promote it to a supported Android port.

## OAgin module and loading contract

- Gradle module: `:uhexen2-runtime`, restricted to `arm64-v8a`, min API 29.
- Activity: `com.oagin.uhexen2.UHexen2Activity`, non-exported and isolated in the `:uhexen2` process.
- SDL Java/JNI package: `com.oagin.uhexen2.sdl`.
- SDL alias: `libH2SL.so`, loaded as `H2SL`.
- Engine library: `libuhexen2.so`, loaded as `uhexen2`.
- SDL entry point: `SDL_main`; desktop `main` is excluded under `OAGIN_SDL_ANDROID_ACTIVITY`.
- The activity resolves the loaded engine SONAME if Android does not extract a `.so` into `nativeLibraryDir` for uncompressed APK loading.

The namespace is distinct from GZDoom, Xash3D, OpenJK and Chocolate Doom. The copied SDL Java tree is kept under the uHexen2 package only; no duplicate Chocolate Doom Java package is included.

## Supported profile data

**Hexen II** requires both:

- `data1/pak0.pak`
- `data1/pak1.pak`

**Hexen II: Portal of Praevus** requires both original base packages plus:

- `portals/pak3.pak`

The launcher stages only the required files from the selected installation root and blocks incomplete or cross-root sets. The launch planner verifies the `PACK` signature, directory table alignment, maximum entry count, directory bounds and every entry's file extent. It rejects absolute paths, parent traversal, backslashes and drive-like paths before the engine parses the package. Runtime data is copied to app-private `uhexen2-data`; user/save/config paths are separated to `uhexen2-user`. Archive-only mods are not enabled.

Touch controls follow the uHexen2 `gamecode/res/h2/default.cfg` bindings: Ctrl attack, `/` jump, Enter use, Space crouch, Shift run and Escape menu. SDL key state is released when the Activity pauses or is destroyed.

## Reproducible source preparation

Run from the project root:

```bash
python3 scripts/prepare_uhexen2_source.py \
  --root uhexen2-runtime/src/main/cpp/vendor/uhexen2-master \
  --archive third_party/sources/uhexen2-master.zip
```

The script checks the archive SHA, applies upstream `patches/sdl2.patch` and adds the `-basedir` / `SDL_main` OAgin patch. It is idempotent for a prepared tree and refuses unknown source layouts.

## Android build and verification

Required toolchain: Android SDK Platform 36, Java 17, SDK CMake 3.22.1, Ninja, and Android NDK `28.2.13676358`. The native target uses API 29 and maximum 16 KB page alignment.

```bash
export ANDROID_SDK_ROOT=/path/to/Android/Sdk
export ANDROID_NDK_HOME="$ANDROID_SDK_ROOT/ndk/28.2.13676358"
bash scripts/build_uhexen2_android_arm64.sh
python3 scripts/verify_uhexen2_runtime.py --attest
```

The builder compiles the relocated SDL2 host, builds the uHexen2 Hexen II client as `SDL_main`, namespaces SDL to `libH2SL.so`, and verifies both libraries. The verifier checks exact inventory, ELF64 little-endian AArch64 `ET_DYN`, each `PT_LOAD` alignment (at least and divisible by 16 KB), exact `DT_SONAME`, `DT_NEEDED=libH2SL.so`, dependency closure, and the exported `SDL_main` symbol. The APK verifier `scripts/verify_uhexen2_apk.py` checks the embedded manifest and native hashes after package assembly.

The global `scripts/build_all_arm64_runtimes.sh` performs all six engine builds and requires the whole matrix before it assembles the APK.

## Current completion boundary

Source integration, adapter/launch/data contracts and a host Release linker proof are present. A host build emitted ELF64 x86-64 `ET_DYN`, `DT_SONAME=libuhexen2.so`, a host SDL dependency and exported `SDL_main`. It is not an Android binary. No SDK/NDK, Android `adb` or connected test device is available in this workspace; the Android build script has not run. The manifest flags remain false, the two ARM64 `.so` files are absent and OAgin blocks launch. Do not treat this as a playable Android runtime until the NDK build, final APK check and physical-device smoke tests pass.
