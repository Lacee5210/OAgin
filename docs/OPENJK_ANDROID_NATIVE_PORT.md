# OpenJK + JK2MV native Android runtime — OAgin development branch

> **Correction after the 0.5.128 device retest — 2026-12-31:** the uploaded trace enters the separately compiled `libjk2mvmp.so` / `SDL_main`, then fails in the JK2MV renderer. The earlier #492 fix updated OpenJK's own renderers and SDL resolver, not the independently checked-out JK2MV `src/renderer/tr_init.cpp` and `src/sdl/sdl_window.cpp`. The JK2MV-specific patcher and native source attestation are now being extended to cover those exact files. Only the OpenJK Core is selected for rebuild; other successful Engine Cores are preserved. See [VALIDATION_JK2MV_ANDROID.md](VALIDATION_JK2MV_ANDROID.md).


> **JK2MV GL4ES startup hotfix — native Core built, verified and released, 2026-12-31:** isolated workflow [#52977733793](https://github.com/Lacee5210/OAgin/actions/runs/52977733793) passed all 672 regressions, built the dedicated OpenJK/JK2MV ARM64 native set and verified all 19 libraries, AArch64 ELF type, 16 KB PT_LOAD alignment, complete DT_NEEDED closure and JK2MV/SDL entry-point exports. Release: [oagin-engine-openjk-52977733793](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-52977733793). The build selected only OpenJK; all other engine Core releases were not rebuilt. APK packaging is the next independent step; device gameplay remains pending.


> **0.5.127 device failure / targeted renderer hotfix — 2026-12-31:** the first combined APK reached Android, but the user's screenshot shows `bad getprocaddress`. Source tracing identifies the fatal `GL_EXT_compiled_vertex_array` pointer check in both the SP and dedicated JK2MV MP renderers. The Android GL resolver previously preferred a generic process `libGL.so` and bypassed GL4ES's own `gl4es_GetProcAddress()`. The targeted hotfix now resolves the app-private GL4ES first, uses its extension-proc resolver, and treats compiled vertex arrays as an optional acceleration on Android. The next matrix selects `engine=openjk` only; no other Core is rebuilt. The updated APK will be `0.5.128-debug` / versionCode `136`. Build and device acceptance are pending.


> **Combined APK verified and published — 2026-12-31:** [package workflow #1415](https://github.com/Lacee5210/OAgin/actions/runs/52964849346) completed successfully using the verified #488 OpenJK/JK2MV Core and the previously built Engine Core Releases; no native engine was rebuilt. App version: `0.5.127-debug` / versionCode `135`. The exact 57-library combined ARM64 APK passed manifest/hash, ABI, ELF and 16 KB ZIP-alignment checks, plus JK2MV source-lock/PK3, DEX host and commercial-game-data-exclusion checks. Published non-latest prerelease: [oagin-apk-rc-jedi-outcast-mp-52964849346](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-52964849346). APK SHA-256: `3b8a000b69fbc441aa78ed883691a47755991b602446b9b5f942dc87f0465a90`. Physical-device/server-browser/gameplay and suspend-resume tests remain pending.

> **Verified native build status — 2026-12-31:** isolated [workflow #488](https://github.com/Lacee5210/OAgin/actions/runs/52837755299) passed all 668 tests, completed the OpenJK + dedicated JK2MV Android ARM64 native build, verified the exact 19-library inventory, AArch64 ELF type, 16 KB PT_LOAD alignment, DT_NEEDED closure, JK2MV VM/SDL entry-point exports and provenance, and published the Core Release [oagin-engine-openjk-52837755299](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-52837755299). Archive: `OAgin-ARM64-openjk-52837755299.tar.gz`, 50,056,318 bytes, SHA-256 `5672907e3ae7117242fcf884319dfd3654d6366cd59c7ceff89a62276f85ed6e`. The combined APK step was skipped by the per-engine workflow; device testing remains pending.

> **CI recovery — 2026-12-30:** workflow [#468](https://github.com/Lacee5210/OAgin/actions/runs/52796016756) exposed five stale regression expectations before native compilation; commit [5216702](https://github.com/Lacee5210/OAgin/commit/5216702086e2881b93c695eea67d486f6fa1bb81) aligned them with current JK2MV behavior. [Run #469](https://github.com/Lacee5210/OAgin/actions/runs/52802111664) then reached 668 tests and revealed one final `{key}` assertion, corrected in [15a35fd](https://github.com/Lacee5210/OAgin/commit/15a35fd6ee8b13b28674c2628eb3d35d87edbb02). [Run #470](https://github.com/Lacee5210/OAgin/actions/runs/52802537306) passed all 668 tests and entered native setup, but JK2MV patching failed because four pinned CMake lines include trailing inline comments absent from the patcher anchors. The follow-up source patch now includes those comments and asserts them in tests. No native OpenJK/JK2MV build artifact has yet been produced; device playability remains unverified. The redundant second menu-prefix rewrite and its obsolete marker requirement have now been removed; one module-prefix rule is the single source of the Android SONAME transform. Run [#472](https://github.com/Lacee5210/OAgin/actions/runs/52803601307) additionally exposed missing marker comments in several replacement blocks; marker presence is now enforced by the patch helpers and the affected C/C++/CMake output blocks include their markers. The patcher now enforces marker-bearing replacements, and bootstrap resets the tracked JK2MV/MVSDK source files to their exact locked commits before each patch pass to neutralize partial edits from failed persistent-runner builds. The helper first accepts an already-present marker (for repeated callsites), then requires new replacements/injections to embed that marker. The regression assertions inspect helper ordering structurally and verify the marker comments in the actual replacement source, avoiding fragile escaped-newline checks. The #477 pre-build SyntaxError in the marker-helper error messages has been corrected; regression tests now compile the patcher source before checking its contract. The #478 reset check has been narrowed to exclude only the independently SHA-pinned MVSDK gitlink; all other tracked JK2MV paths remain required clean and MVSDK has its own separate clean check. Run [#479](https://github.com/Lacee5210/OAgin/actions/runs/52805994705) passed the source checks and native bootstrap but its host-side CMake gate inherited `amd64` through JK2MV's separate `SystemProcessor` cache variable; the gate now explicitly sets `SystemProcessor=arm64`. Run [#480](https://github.com/Lacee5210/OAgin/actions/runs/52806571339) passed all 668 regressions, both JK2MV patch passes, and ARM64 CMake target metadata, but native compilation stopped at the separate `jk2mvmenu_arm64` target because the generated `mvsdk_setup.h` directory was absent from `MVMENUIncludeDirs`. The new patch adds the top-level CMake binary directory for Android only and the source gate verifies the generated header. Run [#481](https://github.com/Lacee5210/OAgin/actions/runs/52807584611) confirms the MVSDK setup-header include fix; the next compiler errors were `unzip.h` and `mongoose.h`. Their exact pinned JK2MV headers exist in its own `libs/` tree, but upstream CMake exported parent OpenJK paths via CMAKE_SOURCE_DIR. The patcher now rebases both exports to CMAKE_CURRENT_SOURCE_DIR and the CMake gate verifies the real compile database includes. Run [#482](https://github.com/Lacee5210/OAgin/actions/runs/52808707623) passed source tests but the CMake gate stopped because the newly inserted compile-database option lacked a shell line-continuation; the continuation is fixed and covered by a regression assertion. Run [#483](https://github.com/Lacee5210/OAgin/actions/runs/52809248023) passed the compile-database gate and resolved minizip/mongoose; compilation reached 1,614/1,722 actions before `jpeglib.h` failed. The remaining JPEG/libpng/zlib include exports are now rebased to their own JK2MV source directories and asserted against compile_commands.json.
> **JK2MV Jedi Outcast Multiplayer integration — 2026-12-30:** `jko-mp` now has a dedicated JK2MV client path rather than reusing the Jedi Academy multiplayer client. The implementation is on `feature/jedi-outcast-multiplayer-android`; JK2MV and MVSDK commits are pinned, the Android CMake patcher, library load plan, generated menu-PK3 staging and provenance gates are in place. **The isolated ARM64 `openjk` build has not yet been run on the self-hosted runner; no new native `.so`, APK or playable result is claimed.** Physical-device multiplayer testing remains pending.
> **Validation record:** see [VALIDATION_JK2MV_ANDROID.md](VALIDATION_JK2MV_ANDROID.md) for the source pins, build gates, exact native inventory and remaining acceptance checks.


## Scope and current state

This Android engine family targets four separate launch variants: Jedi Outcast single-player (`jko`), Jedi Outcast multiplayer (`jko-mp`), Jedi Academy single-player (`jka`) and Jedi Academy multiplayer (`jka-mp`). OpenJK's Jedi Academy multiplayer client is not used as a substitute for Outcast MP: `jko-mp` launches a separate, pinned JK2MV client and its own MVSDK modules.

| OAgin game ID | Title | Engine entry library | Game/cgame/UI modules | Renderer | Additional client/menu module |
|---|---|---|---|---|---|
| `jko` | Star Wars: Jedi Knight II — Jedi Outcast | `libopenjo_sp.so` | `libjospgame.so` | `librdjosp-vanilla.so` | — |
| `jka` | Star Wars: Jedi Knight — Jedi Academy (Single Player) | `libopenjk_sp.so` | `libjagame.so` | `librdsp-vanilla.so` | — |
| `jka-mp` | Star Wars: Jedi Knight — Jedi Academy (Multiplayer) | `libopenjk_mp.so` | `libjampgame.so`, `libcgame.so`, `libui.so` | `librd-vanilla.so` | — |
| `jko-mp` | Star Wars: Jedi Knight II — Jedi Outcast (Multiplayer) | `libjk2mvmp.so` | `libjk2mpgame_arm64.so`, `libcgame_arm64.so`, `libui_arm64.so` | Integrated into `libjk2mvmp.so` | `libjk2mvmenu_arm64.so` |

The Android host is SDL2's Java `SDLActivity`, extended by `OpenJkSdlActivity`. The host selects the engine shared object explicitly and supports both extracted native-library directories and modern uncompressed-in-APK SONAME loading. A separate non-exported `OpenJkActivity` launch gate validates the game ID and private game-data paths before forwarding to SDL. The `jko-mp` branch preloads `libOJK2.so` and `libGL.so`, then the JK2MV-native game/cgame/UI/menu modules, and loads `libjk2mvmp.so` last as the SDL main client. The JK2MV source patch adds Android SONAME lookup for modules that are not found by ordinary filesystem search. SDL2 Java sources are relocated into `com.oagin.openjk.sdl`; both the SDL Java and native JNI registration namespaces are kept aligned. GL4ES supplies the legacy OpenGL compatibility API over the GLES context created by SDL2. The SP and MP variants retain separate engine/game/module lists; none of the game-specific `.so` files are aliased between Outcast and Academy.

**Build status:** the isolated #487 OpenJK ARM64 native build completed successfully, including the JK2MV client and all native modules. ELF export checks passed for the JK2MV game/cgame/UI/menu libraries and the SDL main entry point. The run failed only because the post-build provenance verifier still required the obsolete `OAGIN_ANDROID_NATIVE_PORT_MENU_PREFIX` marker after the patcher had consolidated it into `OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX`. That stale verifier expectation is removed and covered by regression. The 19-library inventory, ELF/dependency closure, 16 KB alignment, SHA-256 provenance, Core Release artifact and combined APK have not yet been verified/published; they remain the required next build gates. Commercial Jedi data is not bundled.

## Dedicated JK2MV multiplayer client

The Outcast multiplayer source is not an OpenJK alias. The source lock in `openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json` pins:

- JK2MV: `mvdevs/jk2mv`, commit `7d601454c3db68492289d4d4e3dc30bff39e4246`.
- MVSDK: `mvdevs/mvsdk`, commit `4c7c463638192aead1ff3de8a88cc5de266bf3a2`.

`scripts/bootstrap_jk2mv_android_dependencies.sh` checks out those exact commits and invokes the idempotent `tools/patch_jk2mv_android.py` patcher. The patch adapts the nested CMake project roots/output directories, creates a shared SDL Android client, uses the existing OAgin SDL2/GL4ES targets, requests a GLES2 EGL surface, keeps the Android `lib*.so` prefixes on the JK2MV menu/game/cgame/UI modules, resolves their preloaded SONAMEs, disables the cross-compiled QVM tools and avoids the desktop fork-based crash logger. The upstream SDL audio backend (`src/sdl/sdl_sound.cpp`) remains enabled; OpenAL is not required on Android.

The JK2MV asset target generates `base/assetsmv.pk3`. This is the source-provided GPL menu/compatibility package, not the commercial `assets*.pk3` data. It is copied into the APK under `assets/jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3`. Before launching `jko-mp`, the Android gate verifies its SHA-256 against the runtime manifest and copies it atomically into the profile-private `base/assetsmv.pk3` path. The destination basename is intentional: JK2MV restricts `menu_patch` entries to a PK3 whose basename is `assetsmv`. A pre-existing `base/assetsmv.pk3` is accepted only when its hash matches this pinned build; a different file is not silently overwritten and the launch fails closed. The user's original `assets0.pk3` and other commercial archives are not modified.

The current native inventory is 19 libraries: the previous OpenJK/SDL2/GL4ES library set, five JK2MV native client/menu/game/cgame/UI libraries, and the shared C++ runtime. The native verifier checks both pinned source commits, ELF64/AArch64/ET_DYN, all PT_LOAD segments at 16 KB alignment, complete bundled/system `DT_NEEDED` closure, the PK3 ZIP integrity and the SHA-256 manifest. The APK verifier independently checks the packaged source lock, the 19-library inventory/hashes and the exact JK2MV PK3 bytes.

## Native changes in OpenJK

The source patcher `tools/patch_openjk_android.py` applies narrowly-scoped, idempotent changes to the bundled OpenJK source tree:

- Forces the Jedi Academy MP client, its game/cgame/UI/renderer modules, and both SP variants on; the dedicated server and experimental renderer remain disabled on Android.
- Builds the two engine entry points as shared ARM64 libraries.
- Builds separate JKA/JK2 SP game and renderer modules plus the Jedi Academy MP game/cgame/UI/renderer modules with Android `lib*.so` naming.
- Imports SDL2 and GL4ES from source as CMake subprojects.
- Overrides SDL2 2.32.10 `getMainSharedObject()`: use the extracted engine path when present, otherwise use the engine SONAME. This is required because OAgin uses modern uncompressed-in-APK native library packaging, for which `nativeLibraryDir/lib*.so` is not guaranteed to be a filesystem file.
- Replaces the desktop system console backend with the passive console on Android.
- maps SDL's Android `main()` entry contract through `SDL_main.h`.
- Resolves renderer/game modules only from the application's native library directory or already-loaded packaged sonames, rejecting unsafe module names. Both the SP and MP module paths account for `useLegacyPackaging=false` when APK libraries are not extracted as ordinary files.
- Routes legacy OpenGL procedure lookup through the packaged GL4ES `libGL.so`, falling back to SDL only when the compatibility layer does not provide a symbol.
- Adds a 16 KB linker page-size setting to shared and module libraries.

The JK2MV source changes are kept separately in `tools/patch_jk2mv_android.py`; the OpenJK patcher does not modify JK2MV sources.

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

The script first runs `scripts/verify_openjk_cmake_configure.sh`, which configures the OpenJK + JK2MV graph with an ARM64 system processor, checks the separate JK2MV client/menu/game/cgame/UI targets and 16 KB link flags, confirms that QVM targets are absent, and builds/validates only the source-provided `assetsmv.pk3` target. It then builds `:openjk-runtime:externalNativeBuildDebug` and locates 18 engine/SDL2/GL4ES/JK2MV shared libraries in `oagin-native-libs`. The NDK's AArch64 `libc++_shared.so` makes the complete 19-library verification set. `scripts/verify_openjk_native.sh` validates ELF/dependency closure, 16 KB `PT_LOAD` alignment, both source commits, the generated PK3 ZIP integrity and per-library/asset SHA-256. Only after success does the script copy the native libraries into `jniLibs/arm64-v8a` and the generated PK3 into the Android assets tree. The APK verifier checks the packaged 19-library inventory, hashes, pinned source lock, JK2MV PK3 digest, DEX host classes, commercial-data exclusion and 16 KB ZIP alignment.

The build script deliberately does **not** set `androidSdlHostVerified=true`. That value can only be set after manual device testing.

## Device verification still required

After a verified APK exists, install it on an ARM64 Android 10+ device and test `jko`, `jko-mp`, `jka` and `jka-mp` independently. For `jko-mp`, specifically verify the JK2MV menu, server browser, LAN and Internet discovery, direct-address connect, disconnect/reconnect and JK2MV protocol compatibility:

1. First launch and title/menu rendering.
2. Level load and in-game rendering (not just the menu).
3. Touch controls, physical gamepad, mouse-look and keyboard input.
4. Music, effects, pause/resume and audio focus after app switching.
5. Save/load, configuration persistence, app-private `fs_homepath`, clean exit.
6. Surface recreation, screen lock, background/foreground and process recreation.

After all four launch modes pass, record device model, Android build, tested game-data version, multiplayer server version, test date, logs and result in the project release record. Do not mark the runtime device-verified from an APK build alone.

## Legal and game-data notes

OpenJK and JK2MV/MVSDK source components are GPL-2.0; retain the upstream license notices and comply with GPL obligations for any distributed modified binaries. SDL2's license and GL4ES's MIT license must also be retained with their source/binary distributions. The app does not include Jedi Outcast or Jedi Academy commercial game data. Users must provide legally obtained game data themselves.

## Historical verification limitations of this source delivery (superseded by the 0.5.129 Core and APK verification)

The prior OAgin 0.5.13 validation record covers the original OpenJK-only source state and is historical. For the 2026-12-30 JK2MV integration, the isolated ARM64 `openjk` workflow has not yet been executed against this branch. Therefore no new JK2MV `.so`, verified Core archive, APK or device gameplay result is claimed. The configure gate is designed to check the pinned JK2MV/MVSDK target graph and generated menu PK3 before the native build; the workflow result and any compiler failures must be recorded in `BUILD_STATUS.md`. Device validation of Outcast SP/MP and Academy SP/MP remains a separate release gate.


### Touch input ownership and lifecycle

The touch overlay tracks key ownership by pointer ID, uses a counted primary mouse-button state, and gives the virtual movement stick to one pointer at a time. This prevents one finger or a menu tap from releasing another finger’s active movement/action/fire input. Look-pointer motion forwards the current mouse-button mask instead of unconditionally clearing it. On `ACTION_CANCEL` and Activity pause, every synthetic key/button is released before SDL suspends.


The Android renderer/module SONAME lookup is deliberately performed only after the stock `.pk3` extension rejection in `Sys_LoadDll()`. The source patcher preserves this order when rebuilding from the original OpenJK archive.

For ZIP-snapshot builds without `.git` metadata, `openjk-runtime/build.gradle` reads the pinned `sourceRevision` from `oagin-openjk-runtime.json` and passes a shortened archive identity to CMake. The patcher uses it as the engine `GIT_TAG` fallback, avoiding a misleading `vUNKNOWN` version string.

## Combined APK packaging with the verified JK2MV Core — 2026-12-31

The installed screenshot showed OAgin `0.5.126-debug` still using the source-controlled fail-closed OpenJK manifest template, so `jko-mp` was correctly reported as catalogue-only. This was an application package-state mismatch, not a missing or failed native Core: workflow [#488](https://github.com/Lacee5210/OAgin/actions/runs/52837755299) had already built, verified and released the dedicated JK2MV native client.

The package-only handoff now points `.oagin-engine-artifact-runs.json` at successful OpenJK run `52837755299`, and `.oagin-build-engine-matrix` selects `engine=package`. The package workflow is enabled on `feature/jedi-outcast-multiplayer-android` and uses the last successful isolated Releases for all thirteen registered engines. It restores the OpenJK archive, its generated runtime provenance manifest, the exact 19 ARM64 libraries, the JK2MV source lock and menu PK3, then assembles the application with `OAGIN_USE_VERIFIED_OPENJK_JNILIBS=true` while excluding the OpenJK native bootstrap. The per-engine workflow sees the package sentinel and performs only its package-only handoff; no native engine is rebuilt.

The app version is `0.5.127` (versionCode `135`). Package workflow [#1415](https://github.com/Lacee5210/OAgin/actions/runs/52964849346) completed successfully and published the non-latest prerelease [`oagin-apk-rc-jedi-outcast-mp-52964849346`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-52964849346). Asset: `OAgin-v0.5.127-Android-ARM64-debug.apk` (220,281,923 bytes), SHA-256 `3b8a000b69fbc441aa78ed883691a47755991b602446b9b5f942dc87f0465a90`. All 669 source regressions passed, all thirteen existing Core Releases were restored and verified, the combined APK contained 57 ARM64 native libraries, and APK manifest/hash/ABI/16 KB, DEX host, JK2MV source/PK3 and commercial-game-data-exclusion checks passed. The stable/latest release was not changed. Physical-device launch, server-browser/networking, audio, controls, pause/resume and multiplayer playability checks remain pending.


## Standalone JK2MV GL4ES resolver and renderer correction — Core verified 2026-12-31

The Android device trace reached the dedicated `libjk2mvmp.so` client entry point, so the remaining `bad getprocaddress` failure was in JK2MV's independently compiled renderer, not the Activity or OpenJK SP/MP resolver. The JK2MV patcher now modifies its own SDL GL procedure resolver and renderer initialization, resolving GL4ES extension aliases via the app-private `libGL.so` and treating compiled-vertex-array entry points as optional on Android.

Isolated workflow [#499](https://github.com/Lacee5210/OAgin/actions/runs/53008205206) passed all 673 repository regressions and built the OpenJK/JK2MV ARM64 Core. Source patch idempotency, VM/client entry-point exports, native dependency closure and runtime provenance passed. The verified Core Release is [`oagin-engine-openjk-53008205206`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53008205206); archive SHA-256: `75f2c92f3f7d0718c62936bbe98aa12f7044fda334519375c49185337637e9bf`.

The other twelve engine Core Releases remain unchanged. Package workflow [#1426](https://github.com/Lacee5210/OAgin/actions/runs/53009038406) selected only the package target, restored all thirteen verified Core archives and published the combined OAgin **0.5.129 / versionCode 137** integration candidate: [`oagin-apk-rc-jedi-outcast-mp-53009038406`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-53009038406). The 220,284,471-byte APK SHA-256 is `80f1ebf41bd38eae617f5a9310b58112ee860d46bc4a06854574cf1924a780d1`. All 673 source regressions passed (2 skipped); the fourteen-runtime native hash inventory, ELF/dependency closure, APK manifest, and 16 KB alignment checks passed. No native engine was rebuilt during packaging; the stable/latest release was not changed.

Physical-device validation remains pending: install the candidate and verify Outcast Multiplayer's menu, server browser, real server join, controls, audio, pause/resume and relaunch before calling it device-verified.


## Legacy JK2MV menu-package refresh safety — OAgin 0.5.130

A 2026-12-31 device log showed the Java multiplayer gate rejecting a previously installed `base/assetsmv.pk3` before the native JK2MV client launch. The old check compared the complete ZIP-container SHA-256, which can differ because of timestamps/compression/entry ordering even when the uncompressed menu files are identical.

The host now uses `Jk2MvPk3Content` to compare exact relative entry paths and per-file SHA-256 values of the uncompressed payload. It ignores harmless ZIP metadata differences, rejects traversal and case-insensitive duplicates, and bounds the scan to 8,192 entries / 64 MiB. Only an identical internal payload is atomically refreshed. If any path or file bytes differ, the old PK3 is preserved and the gate reports a conflict. Commercial Jedi Outcast game-data PK3s are not touched.

OAgin **0.5.130 / versionCode 138** includes five dedicated JUnit cases and the package workflow runs `:app:testDebugUnitTest` before artifact restoration and APK packaging. The build remains package-only and reuses the already verified OpenJK/JK2MV Core; no native engine rebuild is required. Physical-device validation of the refreshed legacy profile remains a release gate.


## OAgin 0.5.130 build result

Package workflow [#1434](https://github.com/Lacee5210/OAgin/actions/runs/53024732177) succeeded on 2026-12-31. The clean source suite passed 674 tests (2 skipped); the explicit `:app:testDebugUnitTest` task completed with `BUILD SUCCESSFUL`. All 13 verified native Cores were restored without rebuilding any Core. The fourteen-runtime SHA-256 inventory, APK manifest, ARM64 ELF closure and 16 KB alignment checks passed.

The integration candidate is [`OAgin-v0.5.130-Android-ARM64-debug.apk`](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53024732177/OAgin-v0.5.130-Android-ARM64-debug.apk), 220,290,327 bytes, SHA-256 `a97a92dd6512e37f2f7e6235e024e3dae34aacfa05249bcd8cb48a09be607709`. Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-53024732177. Stable/latest was not modified.

The remaining acceptance gate is a physical-device retest using the existing affected profile, including confirmation of `OPENJK_JK2MV_ASSETS_REFRESHED` before multiplayer menu/server-browser/server-join checks.


## Native JK2MV startup diagnostics — OAgin 0.5.131 Core verified

The dedicated JK2MV client now forwards its native console (Sys_Print) to the OAgin log path and Android logcat, and records an Android fatal-signal code/fault address in a signal-safe way. The Java host supplies the guarded log path before SDL starts, and SDL Surface lifecycle/geometry events are recorded.

Per-engine workflow [#510](https://github.com/Lacee5210/OAgin/actions/runs/53203225980) built only the OpenJK/JK2MV ARM64 Core. All 675 source tests passed (2 skipped); patcher idempotency, SDL_main, multiplayer/menu VM exports, the 19-library native inventory, dependency closure and 16 KB ELF alignment were verified. Core Release: [oagin-engine-openjk-53203225980](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53203225980). Archive SHA-256: a59953dc1572bec879c00340b2f2238c8a3055c9143ba1a396461342d1441b8e.

The other twelve Engine Core Releases are retained unchanged. The matrix is now package-only, so the 0.5.131 APK workflow restores all thirteen Core archives without native engine rebuilds. Physical-device launch validation remains pending until the next APK is installed and the new native log output identifies whether the JK2MV engine completes initialization.


## Final native diagnostics Core and APK — OAgin 0.5.131 — 2027-01-01

The dedicated JK2MV client now forwards its native console (Sys_Print) to the OAgin log path and Android logcat, and records an Android fatal-signal code/fault address in a signal-safe way. The Java host supplies the guarded log path before SDL starts, and SDL Surface lifecycle/geometry events are recorded.

Per-engine workflow [#510](https://github.com/Lacee5210/OAgin/actions/runs/53203225980) built only the OpenJK/JK2MV ARM64 Core. All 675 source tests passed (2 skipped); patcher idempotency, SDL_main, multiplayer/menu VM exports, the 19-library native inventory, dependency closure and 16 KB ELF alignment were verified. Core Release: [oagin-engine-openjk-53203225980](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53203225980). Archive SHA-256: a59953dc1572bec879c00340b2f2238c8a3055c9143ba1a396461342d1441b8e.

The other twelve Engine Core Releases are retained unchanged. The matrix is now package-only, so the 0.5.131 APK workflow restores all thirteen Core archives without native engine rebuilds. Physical-device launch validation remains pending until the next APK is installed and the new native log output identifies whether the JK2MV engine completes initialization.


## JK2MV shader initialization SIGABRT — targeted fix — 2027-01-01

The 0.5.131 device log reached the GL4ES renderer and OpenGL extension setup, then stopped at `Initializing Shaders` with `OPENJK_NATIVE_SIGNAL signal=6`. The pinned JK2MV `CreateInternalShaders()` had two fatal assertions around optional ARB glow program compilation. The renderer capability detector could already disable dynamic glow when the required texture-rectangle/four-texture path was unavailable, but the shader initializer still compiled those programs.

The Android patch now creates the optional glow vertex/pixel programs only when `g_bDynamicGlowSupported` is true. Failed Android ARB program compilation is logged, cleaned up and downgraded by disabling only dynamic glow rather than terminating the client. Desktop behavior remains unchanged. The ordinary shader parser and game material shader files are not disabled. Detailed milestone logging brackets the shader initialization phases.

The build matrix selects only OpenJK/JK2MV ARM64. Other engine Core archives remain untouched. App candidate: OAgin 0.5.132 / versionCode 140. Physical-device verification must confirm the new shader-complete markers and multiplayer menu.


## JK2MV Dynamic Glow shader SIGABRT correction — OpenJK Core build verified — 2027-01-01

The isolated OpenJK ARM64 Core workflow [#514](https://github.com/Lacee5210/OAgin/actions/runs/53212182012) built successfully. All 676 source tests passed (2 skipped), and JK2MV patcher idempotency was verified. The native patch gates optional Dynamic Glow ARB vertex and fragment programs on the renderer's actual capability result. A program compile error now disables only the optional glow effect and logs the error position on Android; it does not abort the multiplayer client. Normal game/material shader loading remains enabled, and desktop assert behavior is unchanged.

The Core Release is [oagin-engine-openjk-53212182012](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53212182012), archive SHA-256 6cff3763304c531402a2b313d16ced2d579307fd724cf7a56651b22f16f7bbd6. The 19-library ARM64 ELF inventory, dependency closure and 16 KB load alignment checks passed.

No other engine Core was rebuilt. The next step is a package-only OAgin 0.5.132 / versionCode 140 APK build, restoring all thirteen independently built Core archives. Physical-device validation of the shader initialization fix remains pending until that APK is installed.


> **2027-01-02 JK2MV menu-load correction:** the OAgin 0.5.132 device log shows that SDL successfully preloads `libjk2mvmenu_arm64.so`, but JK2MV later fails when `VM_Create("jk2mvmenu")` calls `Sys_LoadModuleLibrary()`. Android's linker namespace does not resolve the bare SONAME in that loader path. The Android-only patch now tries the absolute `OAGIN_OPENJK_NATIVE_LIB_DIR/libjk2mvmenu_arm64.so` path first, with the original SONAME lookup retained as fallback. Native source attestation checks this lookup order. Rebuild only the OpenJK/JK2MV Core; all other Engine Cores remain unchanged. Device acceptance and stable/latest promotion remain pending.


## JK2MV nativeLibraryDir menu-loader fix — verified Core and 0.5.133 package handoff — 2027-01-02

The dedicated OpenJK/JK2MV ARM64 Core was rebuilt in isolation by workflow [#517](https://github.com/Lacee5210/OAgin/actions/runs/53279764846). The source regression suite passed 676 tests (2 skipped), and the native verifier passed the exact 19-library inventory, ELF64/AArch64 identity, DT_NEEDED closure, SDL_main/vmMain/dllEntry exports and 16 KB PT_LOAD alignment checks. The patch now resolves the JK2MV menu module through the absolute OAGIN_OPENJK_NATIVE_LIB_DIR path before trying a bare SONAME.

The verified Core Release is [oagin-engine-openjk-53279764846](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53279764846). Archive size: 50,061,606 bytes; SHA-256: e77b5d8df1912c1a56a400fb4c8cb4cdc823af278eef7a47e283db0335ebc74f.

All twelve other independently verified Engine Core artifacts remain unchanged. The combined APK is now advanced to OAgin 0.5.133 / versionCode 141 and built with the package-only workflow; no additional native engine compilation is selected. Stable/latest promotion is gated on a complete green APK verification run. Physical-device JK2MV menu, server-browser, network join, controls, audio and lifecycle acceptance remains a separate pending check.

## OAgin 0.5.133 stable GitHub Latest — 2027-01-02

The combined Android ARM64 APK was successfully published as the stable GitHub Release [OAgin 0.5.133](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.133), and GitHub's `/releases/latest` endpoint now resolves to `v0.5.133`. The package workflow [#1453](https://github.com/Lacee5210/OAgin/actions/runs/53284409041) completed with success. APK: `OAgin-v0.5.133-Android-ARM64-debug.apk`, 220,294,167 bytes, SHA-256 `ce75955ce1d28d00f3824ec4e2f468f101656d4f7ebb371c6a84c1149044496e`.

The package uses the independently verified OpenJK/JK2MV Core from workflow [#517](https://github.com/Lacee5210/OAgin/actions/runs/53279764846), and all other Engine Core artifacts were reused unchanged. The final package-only workflow passed the full 14-runtime inventory, native-library SHA-256, AArch64 ELF and 16 KB alignment checks; no native engine was rebuilt during packaging. The physical-device JK2MV multiplayer menu, server-browser, network join, input, audio and lifecycle retest remains a separate validation item.