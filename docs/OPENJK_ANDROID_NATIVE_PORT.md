# OpenJK native Android port — OAgin 0.5.13

> **Status update for OAgin 0.5.14:** a separate uploaded OpenJK runtime archive is now included and its nine ARM64 shared libraries passed ELF64/AArch64/ET_DYN, 16 KB `PT_LOAD` alignment and complete non-system `DT_NEEDED` closure checks. They are imported prebuilt outputs, not freshly compiled in this workspace. Final APK integration and physical-device smoke tests remain pending. See [`VALIDATION_0.5.14.md`](VALIDATION_0.5.14.md) and [`../BUILD_STATUS.md`](../BUILD_STATUS.md).


## Scope and current state

This integration supports the two original **single-player** variants and two independent multiplayer clients: **Jedi Academy MP** through OpenJK and **Jedi Outcast MP** through JK2MV.

| OAgin game ID | Title | Engine entry library | Game module | Renderer module |
|---|---|---|---|---|
| `jko` | Star Wars: Jedi Knight II — Jedi Outcast | `libopenjo_sp.so` | `libjospgame.so` | `librdjosp-vanilla.so` |
| `jka` | Star Wars: Jedi Knight — Jedi Academy (SP) | `libopenjk_sp.so` | `libjagame.so` | `librdsp-vanilla.so` |
| `jka-mp` | Star Wars: Jedi Academy (MP) | `libopenjk.so` | `libjampgame.so` + `libcgame.so` + `libui.so` | `librd-vanilla.so` |
| `jko-mp` | Star Wars: Jedi Knight II — Jedi Outcast (MP) | `libjk2mvmp.so` | `libjk2mv_game.so` + `libjk2mv_cgame.so` + `libjk2mv_ui.so` | Built into JK2MV client; menu module `libjk2mvmenu.so` |

The Android host is SDL2's Java `SDLActivity`, extended by `OpenJkSdlActivity`. The host chooses the engine shared object explicitly and accommodates both extracted native-library directories and modern uncompressed-in-APK SONAME loading. A separate non-exported `OpenJkActivity` launch gate checks the game ID and private game-data paths before forwarding the request to SDL; malformed or unsupported requests are rejected before any game/engine `.so` is loaded. SDL2 Java sources are relocated to the module-private `com.oagin.openjk.sdl` package: OAgin already has an `org.libsdl.app` placeholder in the Xash3D module, and shipping both under the same Java package would cause duplicate classes at DEX merge time. Crucially, the bootstrap also relocates SDL2's native JNI prefix and `FindClass` registration paths in `SDL_android.c` to the exact same package; moving only Java sources would make SDL's `JNI_OnLoad` fail to register its native methods. SDL2 Android resources are included in the OpenJK library namespace. GL4ES provides the legacy desktop OpenGL API expected by the original renderer on top of the GLES context created by SDL2. Jedi Academy MP is a separate `codemp` client with its own renderer and VM modules; it is not an SP mode toggle. Jedi Outcast MP is a different, independently built JK2MV client (GPL-2.0) pinned to its upstream source and MVSdk revisions. Its native game/cgame/UI/menu SONAMEs are intentionally unique so they do not collide with OpenJK's Jedi Academy modules. JK2MV's generated open-source `assetsmv.pk3` is staged into the APK and copied to the private game profile at launch. Original Jedi Outcast game data remains user-supplied.

**This source release is an in-progress native port, not a playable Android build.** The Android SDL2 and GL4ES dependencies are bootstrapped during build. The delivered source tree does not include built `.so` files, an APK, or commercial game data. The provenance manifest therefore intentionally has `nativeBuildCompleted=false` and `androidSdlHostVerified=false`.

## Native changes in OpenJK

The source patcher `tools/patch_openjk_android.py` applies narrowly-scoped, idempotent changes to the bundled OpenJK source tree:

- Forces Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP client targets on; the MP dedicated server and experimental rend2 renderer remain disabled for Android.
- Builds the two engine entry points as shared ARM64 libraries.
- Builds separate JKA and JK2 SP engines/modules plus the JKA MP client, game, cgame, UI and vanilla renderer modules with Android `lib*.so` naming.
- Imports SDL2 and GL4ES from source as CMake subprojects.
- Overrides SDL2 2.32.10 `getMainSharedObject()`: use the extracted engine path when present, otherwise use the engine SONAME. This is required because OAgin uses modern uncompressed-in-APK native library packaging, for which `nativeLibraryDir/lib*.so` is not guaranteed to be a filesystem file.
- Replaces the desktop system console backend with the passive console on Android.
- maps SDL's Android `main()` entry contract through `SDL_main.h`.
- Resolves renderer/game modules only from the application's native library directory or already-loaded packaged sonames, rejecting unsafe module names. The single-player `Sys_LoadSPGameDll()` path has its own explicit SONAME fallback, so Jedi game modules work with `useLegacyPackaging=false` when APK libraries are not extracted as ordinary files.
- Routes legacy OpenGL procedure lookup through the packaged GL4ES `libGL.so`, falling back to SDL only when the compatibility layer does not provide a symbol.
- Adds a 16 KB linker page-size setting to shared and module libraries.

The OpenJK touch overlay forwards relative look movement and key events through SDL2. Its primary-button state follows SDL Android semantics: bit 0 is set while pressed and cleared on `ACTION_UP`; the regression suite specifically checks both the FIRE control and menu-tap release path. The GL4ES build is configured for Android with X11 and GBM/KMSDRM disabled, GLES 2 by default, no EGL wrapper (SDL owns the context), and GLX stubs. The `GBM` CMake option is easy to misread: in the upstream CMake control flow, setting `GBM=ON` enters the `PkgConfig`/`libdrm`/`gbm` KMSDRM dependency branch. OAgin therefore passes `-DGBM=OFF`; the configure-gate stub mirrors that real branch condition and fails if it is accidentally re-enabled. GL4ES Android uses the EGL/GLES context created by the host (SDL in this project).

## Dependency bootstrap and reproducibility

Run `scripts/bootstrap_openjk_android_dependencies.sh` (also invoked by the Gradle pre-build task):

- Downloads SDL2 2.32.10 and verifies its archive SHA-256 (`5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`) before extraction.
- Validates the checked-in dependency lock before any download or clone. GL4ES is cloned at tag `v1.1.6` and its resolved HEAD must match the pinned commit `c9895df34cd466c23bc60c2bd3db3d87e98fcbe7`; the first build no longer chooses an arbitrary moving branch revision.
- Verifies the SDL Android Activity APIs used by the Java host and touch controls.
- Relocates all SDL2 Android Java sources into the isolated `com.oagin.openjk.sdl` package, then patches and verifies SDL's native JNI prefix and Java-class registration paths to match exactly.
- Preserves the SDL2/GL4ES license texts.
- Sets `androidActivityImported=true` only after source/API/JNI checks succeed.

The bootstrap requires internet access, but its dependency identities are fixed in `openjk-runtime/src/main/assets/openjk/native-dependencies.json`. A modified or incomplete lock is rejected before network activity. A changed GL4ES tag/commit is rejected rather than silently accepted.

## Android build

Requirements:

- Android SDK Platform 36 and Build-Tools 36.0.0.
- Android NDK **28.2.13676358** (pinned in both app and runtime Gradle modules). The build script requires the side-by-side NDK under `$ANDROID_SDK_ROOT/ndk/28.2.13676358`; an unrelated `ANDROID_NDK_HOME` path is rejected so shell verification and Gradle cannot silently use different toolchains.
- Android SDK CMake **3.22.1** (Gradle does not substitute an unrelated host CMake found on `PATH`).
- Java 17 or newer and network access for the first SDL2/GL4ES bootstrap.

From the OAgin project root:

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
export ANDROID_NDK_HOME="$ANDROID_SDK_ROOT/ndk/28.2.13676358"
./scripts/build_openjk_android.sh
```

The script builds `:openjk-runtime:externalNativeBuildDebug`, locates the CMake output containing the thirteen SDL2/GL4ES/OpenJK SP/MP libraries, adds the NDK's AArch64 `libc++_shared.so` to a temporary verification directory, and runs `scripts/verify_openjk_native.sh`. That verifier checks the exact fourteen-library inventory, ELF64/AArch64/ET_DYN headers, 16 KB `PT_LOAD` alignment, dependency closure, source provenance and per-library SHA-256. Only on success does it update the provenance asset. The script then assembles the app APK and runs `scripts/verify_openjk_apk.sh`, which checks the packaged ARM64 library inventory, hashes, DEX host classes, commercial-data exclusion and 16 KB ZIP alignment.

The build script deliberately does **not** set `androidSdlHostVerified=true`. That value can only be set after manual device testing.

## Device verification still required

Install the generated APK on an ARM64 Android 10+ device and test `jko` SP, `jka` SP and `jka-mp` independently:

1. First launch and title/menu rendering.
2. Level load and in-game rendering (not just the menu).
3. Touch controls, physical gamepad, mouse-look and keyboard input.
4. Music, effects, pause/resume and audio focus after app switching.
5. Save/load, configuration persistence, app-private `fs_homepath`, clean exit.
6. Surface recreation, screen lock, background/foreground and process recreation.

After all three modes pass, record device model, Android build, tested game-data version, test date, logs and result in the project release record. Do not mark the runtime device-verified from an APK build alone.

## Legal and game-data notes

OpenJK is GPL-2.0; retain the upstream `LICENSE.txt` and comply with GPL obligations for any distributed modified binaries. SDL2's license and GL4ES's MIT license must also be retained with their source/binary distributions. The app does not include Jedi Outcast or Jedi Academy commercial game data. Users must provide legally obtained game data themselves.

## Verification limitations of this source delivery

The execution environment used for this source audit did not contain Android SDK Platform 36, Build-Tools 36.0.0, NDK 28.2.13676358, SDK CMake 3.22.1 or `adb`. Consequently this development branch does not yet claim the updated MP Android ARM64 `.so` inventory, a new APK, or actual device gameplay results. The source patcher, isolated SDL Java importer, SDL native-JNI relocator and project-side tests are executable here. A CMake configure/generate pass was run using stub SDL2/GL4ES CMake targets: it confirmed the six OpenJK target names, shared-library output layout, 16 KB linker flags and disabled GBM/KMSDRM path, but it did not compile or link the real dependency sources. The MP Android build and device-specific renderer/audio/input/network behavior remain unverified; see `VALIDATION_0.5.13.md`.


### Touch input ownership and lifecycle

The touch overlay tracks key ownership by pointer ID, uses a counted primary mouse-button state, and gives the virtual movement stick to one pointer at a time. This prevents one finger or a menu tap from releasing another finger’s active movement/action/fire input. Look-pointer motion forwards the current mouse-button mask instead of unconditionally clearing it. On `ACTION_CANCEL` and Activity pause, every synthetic key/button is released before SDL suspends.


The Android renderer/module SONAME lookup is deliberately performed only after the stock `.pk3` extension rejection in `Sys_LoadDll()`. The source patcher preserves this order when rebuilding from the original OpenJK archive.

For ZIP-snapshot builds without `.git` metadata, `openjk-runtime/build.gradle` reads the pinned `sourceRevision` from `oagin-openjk-runtime.json` and passes a shortened archive identity to CMake. The patcher uses it as the engine `GIT_TAG` fallback, avoiding a misleading `vUNKNOWN` version string.
