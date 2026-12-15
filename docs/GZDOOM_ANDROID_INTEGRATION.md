# OAgin GZDoom / UZDoom Android integration contract

**OAgin release:** 0.5.3  
**Minimum app API:** 29 (Android 10)  
**Target native ABI:** arm64-v8a

## Chosen reference port

`https://github.com/manuelsiuro/GZDoom-Android-2026`

This is a community Android port around UZDoom 5.0.0-pre and a GZDoom 4.15-derived engine branch. Its documented stack includes SDL2, OpenAL, ZMusic, touch controls, NDK r27 and a native `uzdoom` library. It is a reference implementation, not a complete drop-in Gradle library.

The upstream repository has a minimum-SDK discrepancy: its README advertises 23, while the current app module Gradle configuration has been observed declaring 33. OAgin sets its adapter/library module to minSdk 29 to keep the requested Android 10 installation floor, but API-29 runtime compatibility is intentionally not assumed. The engine readiness gate remains closed on API 29 until the test recording script is run after a real API-29 smoke test.

## Activity/JNI launch contract

The upstream gameplay activity is `com.msa.freedoom.Game`, a subclass of upstream `org.libsdl.app2012.SDLActivity`. Before OAgin compiles the library, `tools/relocate_sdl_java_package.py` relocates both `org.libsdl.app` and the adjacent `org.libsdl.app2012` package to `com.oagin.gzdoom.sdl` / `com.oagin.gzdoom.sdl2012`, and updates the native JNI/FindClass namespace. The imported `Game.kt` must therefore extend `com.oagin.gzdoom.sdl2012.SDLActivity`; the importer now fails closed if it does not. The final merged APK verifier inspects DEX class definitions and checks the direct superclass, rather than relying on class-name presence alone. The mobile glue forces its GLES3 renderer, so the adapter checks for OpenGL ES 3.0 before launch. Its native library list, in order, is:

1. `hidapi`
2. `saffal`
3. `openal`
4. `zmusic_uz`
5. `touchcontrols`
6. `GZDM`
7. `uzdoom`

OAgin starts the activity with three extras:

- `args`: engine command line, parsed by the upstream helper by splitting on spaces;
- `game_path`: engine base directory;
- `res_div`: resolution divider;

The upstream SDL glue then calls `SDLOpenTouch.RunApplication`, which appends its GLES3 and display-size settings and calls `NativeLib.init(...)`. The current upstream implementation hardcodes the native touch-control game type to Doom (1); it does not read a `game` Intent extra. GZDoom still receives the actual IWAD through `-iwad`, but Heretic/Hexen/Strife input/UI behavior must be confirmed in device tests. Because the argument helper splits on literal spaces, OAgin creates private staging aliases (`game/iwad.wad`, `mods/mod_000.pk3`, etc.) and rejects any path with whitespace. Do not add shell-style quoting: the upstream helper does not implement shell tokenization.

## Engine support files

The runtime module expects these engine support files as root Android assets and installs them into `<game_path>/res/`:

- `uzdoom.pk3`
- `uzdoom_game_support.pk3`
- `lights.pk3`
- `brightmaps.pk3`
- `game_widescreen_gfx.pk3`
- `gzdoom.sf2`

These are engine support resources, not user IWADs. The importer copies only these named resources and root-level `.png` touch assets. It does not package `doom.wad`, `doom2.wad`, Freedoom IWADs, commercial data or users' mods.

## OAgin launch flow

1. User selects a Doom-family game and a mod profile.
2. OAgin resolves a scanned IWAD match to a persisted SAF document URI.
3. OAgin obtains a stable per-game/profile directory under app-private `filesDir/oagin/runtime-staging/`.
4. OAgin clears only `game/` and `mods/`; it never clears `user_files/` or `res/` as part of content refresh.
5. Selected IWAD and enabled mods are copied into private paths. Enabled mod order is preserved from the profile array.
6. The launch planner checks the IWAD magic, game ID, file containment, extension allow-list, duplicate file paths, non-empty files and whitespace-free paths.
7. The adapter copies engine support assets to `res/`, creates `user_files/`, then starts the SDL Game Activity in its dedicated process.
8. On launch failure, only staged `game/` and `mods/` are cleaned. Persistent save/config data is preserved.

## Required native library checks

The runtime gate expects each library in the APK's arm64-v8a native library set and verifies ELF64 + little-endian + `EM_AARCH64`:

- `libhidapi.so`
- `libsaffal.so`
- `libopenal.so`
- `libzmusic_uz.so`
- `libtouchcontrols.so`
- `libGZDM.so` (ELF SONAME; Java loader token `GZDM`)
- `libuzdoom.so`

`libc++_shared.so` or additional transitive libraries may also be required by the actual linked outputs. OAgin treats the seven-library allow-list as the explicit `Game.getLibraries()` load sequence, then enumerates every `.so` emitted by the NDK build, validates the complete `DT_NEEDED` closure and records the full packaged set in the provenance manifest.

The importer relocates SDL Java/JNI sources from `org.libsdl.app` to `com.oagin.gzdoom.sdl` and rewrites JNI native symbol and class references. It must apply the rewrite to both the OAgin audit copy (`gzdoom-runtime/src/main/jni`) and the **active upstream compiler tree** (`$SOURCE/doom/src/main/jni`): `build_gzdoom_native.sh` runs the upstream `build_native.sh` under `$SOURCE`, so changing only the copied audit tree leaves the compiled `libGZDM.so` looking for `org.libsdl.app2012.SDLActivity`. The importer fails unless the actual upstream `SDL_android.c` registers `com/oagin/gzdoom/sdl2012/SDLActivity` and rewrites `SDL_JAVA_PREFIX` from `org_libsdl_app2012` to `com_oagin_gzdoom_sdl2012`. The native ELF verifier and final APK verifier require both the relocated FindClass registration and `Java_com_oagin_gzdoom_sdl2012_` native method symbols in `libGZDM.so`, and reject legacy dotted, slash and JNI-prefix strings. This prevents both duplicate SDL Java classes when Xash3D is included in the same APK and a JNI/DEX namespace mismatch at runtime. The importer retains the upstream Internet/Wi-Fi/vibration permissions and the `largeHeap` application setting required by the reference port. The native verifier requires all `PT_LOAD` segments to have at least 16 KB alignment and validates the `GNU_RELRO` boundary against the official Android rule. Any failure stops the native build marker from being written. After Gradle packages the APK, run `scripts/verify_apk_16k.sh`; it checks for every `.so` recorded by the native build (including transitive dependencies), six engine assets, provenance file and `zipalign -c -P 16 4`. Runtime readiness validates the same full library set. A failed native verification clears any previous success markers. ELF alignment and APK ZIP alignment are separate gates. Since OAgin targets API 36, the runtime gate requires the native ELF result on every device, not only when the current phone happens to use 16 KB pages.

Every engine resource also has a SHA-256 digest in `engineAssetSha256`. OAgin checks the resource stream against this imported-source digest before atomically replacing the profile's `res/` copy. The hash list is checked at runtime before launch.

## Import/build procedure

```bash
./scripts/import_gzdoom_runtime.sh
# If the upstream checkout contains verified prebuilt ARM64 libraries, the importer copies and checks them.
# Otherwise compile from source with NDK r27:
ANDROID_NDK_HOME=/path/to/android-ndk-r27 ./scripts/build_gzdoom_native.sh
./gradlew testDebugUnitTest
./gradlew assembleDebug
```

The import script writes the upstream Git commit and SHA-256 digests of all six engine resources into `oagin-gzdoom-runtime.json`, copies available upstream license files and clears stale imported source/resource/native outputs before re-import. It never includes IWADs or user mods. Review all notices, source patches and license compatibility before distributing any binary. The upstream source checkout is not included in the OAgin source archive because it is a separate third-party project and was not reachable from the current build environment.

## Device test gate

### API 29 / Android 10

- Install and launch the APK.
- Launch a supported IWAD without mods.
- Launch a PK3 mod and a DEH/BEX patch in a known-good order.
- Verify touch input, hardware keyboard/gamepad input, back/escape, pause/resume, audio focus, orientation and clean process shutdown.
- Save a game, force-stop OAgin, relaunch the same profile and load the save.

Only after all steps pass, run:

```bash
./scripts/record_android10_smoke_test.sh --confirm-after-successful-api29-device-test
```

### Current Android / 16 KB page size

- Confirm each native ELF `PT_LOAD` and `GNU_RELRO` segment with `scripts/verify_gzdoom_runtime.sh`.
- After assembling the APK, run `scripts/verify_apk_16k.sh` to check package contents and ZIP alignment.
- Install on an Android 15+ 16 KB page-size device/emulator where available.
- Verify the native libraries load and run the same core gameplay checks.

### Mod compatibility

A valid archive header and supported extension do not prove that a mod is compatible. Maintain a versioned test matrix with exact UZDoom/GZDoom commit, IWAD, mod version, load order, device/GPU, renderer, result and known issues. Prioritize vanilla IWAD launch, Freedoom, Heretic, Hexen, Brutal Doom and Aliens: Eradication in separate tests.

## Current honest state of OAgin 0.5.3

The adapter, build modules, source importer (including optional upstream prebuilt ARM64 library import), launch planner, checksum-verifying engine-resource installer, native/ELF/RELRO verifier, APK ZIP-alignment verifier and UI launch gate are present. This development archive does not include the third-party native source checkout, `.so` output or engine support assets because the upstream repository could not be fetched in this workspace. No APK or real device launch has been verified. The GZDoom runtime is therefore not yet playable in this delivered package.

### 2026-12-15 device follow-up: stale SDLActivity lookup despite DEX hierarchy pass

The user later reported that OAgin 0.5.53 still displayed `Didn't find class "org.libsdl.app2012.SDLActivity"`. The previous #508 APK verifier checked DEX type descriptors and the direct `Game -> com.oagin.gzdoom.sdl2012.SDLActivity` superclass, but it did not inspect arbitrary DEX string constants used by reflection. That left a gap for a stale `Class.forName("org.libsdl.app2012.SDLActivity")`-style lookup even when the class hierarchy was correct.

OAgin 0.5.54 closes two additional static-package gaps:
- Scan every DEX blob for both dotted and slash-form `org.libsdl.app2012` names, in addition to checking DEX class/type descriptors.
- Run `aapt dump xmltree` on the final APK manifest, reject a legacy `org.libsdl.app2012.SDLActivity` Activity declaration, and require the actual `com.msa.freedoom.Game` Activity.

A synthetic DEX fixture now stores the legacy name only as a string constant (not a type descriptor) and must be rejected. These checks are intended to prevent recurrence in a newly assembled APK; they do not prove the phone error is cleared. After installing the exact OAgin 0.5.54 candidate, launch the same GZDoom profile. If it still fails, capture the complete OAgin log including `GZDOOM_ACTIVITY_PREFLIGHT`, plus the package version and APK SHA-256, before any further changes.

### 2026-12-15 OAgin 0.5.54 package verification result

Package-only workflow [#528 / 49546451131](https://github.com/Lacee5210/OAgin/actions/runs/49546451131) passed the strengthened checks against the final 0.5.54 APK:

- DEX class hierarchy: `com.msa.freedoom.Game` directly extends `com.oagin.gzdoom.sdl2012.SDLActivity`.
- Raw DEX bytes: no dotted or slash-form `org.libsdl.app2012` strings remain, including class names used only by reflection.
- Merged AndroidManifest: `com.msa.freedoom.Game` is declared and the old `org.libsdl.app2012.SDLActivity` is not declared.
- All declared ARM64 native files and hashes, 57 total libraries in the combined APK, and 16 KB ZIP alignment passed.

Published test APK: [OAgin 0.5.54](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.54-49546451131). APK SHA-256: `5f5e75bd803794be9de082fe97769e79cbbd7be42c64b4820460c45c193e1a32`.

This closes the static DEX/manifest verification gap but does not yet prove the installed phone can launch GZDoom. The user must install this exact APK and retry the same game profile. If the error persists, capture the complete `oagin.log`, app version and APK hash; inspect `GZDOOM_ACTIVITY_PREFLIGHT`, Android process/class-loader state and the actual installed package before changing the source integration again.
## 2026-12-15 reported SDLActivity ClassNotFoundException

A device screenshot reported a lookup for the original class org.libsdl.app2012.SDLActivity.

The package-only workflow #455 / 49481364713 subsequently passed the merged-APK DEX check. The verifier reported that com.msa.freedoom.Game directly extends the relocated com.oagin.gzdoom.sdl2012.SDLActivity, and that no stale upstream org.libsdl.app2012 DEX references remain. The same run passed the GZDoom native library inventory/hash checks. This is static APK evidence, not proof of a successful on-device Activity launch.

The screenshot does not identify the installed APK version or SHA-256, so it cannot establish whether the tested package was run #455. Retest using the exact APK from the latest OAgin Release before changing the source integration again. If the same dialog appears on that exact package, preserve the installed APK checksum and the OAgin log from the failed launch; investigate any reflective/string-based class lookup and the Android process/class-loader path against that exact binary. Do not restore or package the upstream org.libsdl.app2012 class as a workaround: it would reintroduce a duplicate SDL namespace beside the relocated OAgin SDL runtime.

The 0.5.52 package candidate repeats the DEX superclass and stale-reference checks. Device launch remains a required manual smoke test.

### 2026-12-15 OAgin 0.5.52 package verification

Package-only workflow [#460 / 49518021504](https://github.com/Lacee5210/OAgin/actions/runs/49518021504) passed the final merged-APK DEX check again: `com.msa.freedoom.Game` directly extends `com.oagin.gzdoom.sdl2012.SDLActivity`, and no upstream `org.libsdl.app2012` references remain. The APK was published as [OAgin 0.5.52 test candidate](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.52-49518021504). This does not prove that the reported device dialog is cleared on the target phone; check the exact installed APK version/hash and `GZDOOM_ACTIVITY_PREFLIGHT` log after installation.
