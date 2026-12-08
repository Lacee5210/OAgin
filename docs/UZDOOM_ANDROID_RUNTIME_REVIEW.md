# UZDoom Android runtime — integration review

**Review date:** 2026-11-20  
**OAgin target:** Android 10+ (API 29), arm64-v8a first

## Candidate reviewed

`https://github.com/manuelsiuro/GZDoom-Android-2026`

The repository documents a standalone Android app based on UZDoom 5.0.0-pre and a GZDoom 4.15-derived mobile engine. Its documented stack includes SDL2, OpenAL, ZMusic, mobile touch controls, NDK r27, a GLES renderer and native `uzdoom` library. The repository README has described minSdk 23, while the current Android app Gradle file has been observed declaring minSdk 33. These values conflict; the OAgin module uses minSdk 29 because Android 10 is a project requirement, but the upstream Java/native code must still be exercised on API 29 before the app claims support for the engine on that OS.

This is a review of upstream documentation/source and a design integration, not an independently reproduced OAgin build or benchmark.

## Important upstream source contract reviewed

- `com.msa.freedoom.Game` extends `org.libsdl.app2012.SDLActivity`.
- `Game.getLibraries()` loads `hidapi`, `saffal`, `openal`, `zmusic_uz`, `touchcontrols`, `SDL2`, `uzdoom` in that order.
- The launch Intent uses `args`, `game_path`, and `res_div` extras. The current `SDLOpenTouch` code does not read the legacy `game` extra.
- `org.libsdl.app.SDLOpenTouch.RunApplication()` appends GLES/display arguments, then calls `NativeLib.init(...)`.
- The helper turns the command-line string into an argument array by splitting on literal spaces. OAgin therefore uses simple, whitespace-free private staging paths and does not add shell-escaping syntax that the upstream parser does not implement.
- The reviewed runtime requires engine support resources named `uzdoom.pk3`, `uzdoom_game_support.pk3`, `lights.pk3`, `brightmaps.pk3`, `game_widescreen_gfx.pk3` and `gzdoom.sf2` in the runtime `res/` path.
- `SDLOpenTouch.java` references the Android-generated `R` resources from the SDL glue package; OAgin patches this source to import the runtime module namespace (`com.msa.freedoom.R`).
- The upstream manifest declares Internet, Wi-Fi-state and vibration permissions and uses `largeHeap`; OAgin keeps those runtime requirements in its library manifest.
- The native source layout includes an engine/JNI tree, SDL Java glue, touch-control code and audio support libraries. A JNI bridge alone is not sufficient without this dependency closure.

## OAgin 0.5.3 integration design

OAgin isolates the reference port into `:gzdoom-runtime` and `:gzdoom-touchcontrols` Android library modules. The adapter sends a staged IWAD and ordered add-ons to the SDL Activity:

- `-iwad <staged-wad>` for the primary IWAD;
- repeated `-file <staged-archive>` switches for PK3/PK7/ZIP/WAD add-ons;
- `-deh <staged-patch>` for DEH/BEX patches.

The launch planner requires the primary file to have an `IWAD` header, and it rejects files outside the app-private runtime tree, duplicates, unsupported extensions, empty files and paths containing whitespace. The adapter installs engine-only support assets under `<game_path>/res` and creates `<game_path>/user_files`.

Each profile uses a stable private directory so saves and settings survive app restarts. Content refresh clears only the `game/` and `mods/` directories and retains `user_files/` and `res/`. Failed staging transactions roll back only files produced by the failed transaction.

## Import/build procedure

```bash
./scripts/import_gzdoom_runtime.sh
ANDROID_NDK_HOME=/path/to/android-ndk-r27 ./scripts/build_gzdoom_native.sh
./gradlew testDebugUnitTest
./gradlew assembleDebug
```

The importer records the exact upstream Git commit in `oagin-gzdoom-runtime.json`, copies the JNI/Java/touch-control sources and selected engine support assets, and preserves upstream license files where available. It intentionally excludes IWADs, user mods and commercial game data. The native build script checks the seven library names loaded by the upstream `Game` Activity, validates every emitted `.so` as ELF64/AArch64, checks complete `DT_NEEDED` closure, and records every packaged native library including any transitive dependencies. It also records whether all `PT_LOAD` and `GNU_RELRO` segments meet the 16 KB rules.

The upstream source checkout is not included in the OAgin archive; it was not reachable from the current build environment. No native libraries or engine support assets are included yet.

## Runtime readiness policy

`GzdoomRuntimeAdapter.isRuntimeBundled()` returns true only when:

- all required AArch64 native libraries are installed in the APK (or available as APK native-library entries);
- all six engine support assets and a valid provenance manifest exist;
- the imported SDL `Game` Activity and SDLActivity classes are present;
- the native build marker is recorded;
- API 29 devices have a completed Android 10 smoke-test marker;
- Every packaged runtime must have verified 16 KB ELF alignment because OAgin targets API 36; APK ZIP alignment is checked separately with `zipalign -P 16`.

A true structural status remains only a package preflight. It does not assert gameplay correctness or compatibility with any particular mod.

## Required device tests

### Android 10 / API 29

- install, start OAgin and launch the SDL Game Activity;
- launch a clean Freedoom or licensed DOOM IWAD;
- launch a PK3 add-on and a DEH/BEX patch with a known order;
- check touch controls, hardware keys/gamepad, back/escape, audio focus, pause/resume and orientation;
- save a game, force-stop OAgin, relaunch the same profile and load the save.

Only after all checks pass, record the result with `scripts/record_android10_smoke_test.sh --confirm-after-successful-api29-device-test`.

### API 35+ / 16 KB page size

- run `scripts/verify_gzdoom_runtime.sh` and confirm all required ELF PT_LOAD alignments are at least 0x4000;
- run `scripts/verify_apk_16k.sh` after the APK is built and install on a 16 KB page-size device/emulator where available;
- confirm that all native libraries load and run the basic launch/save/input tests.

## Current honest state

OAgin 0.5.3 includes the adapter contract, module/build scaffolding, checksum-verifying atomic asset installer, runtime status gates, launch planner, Mod Manager launch button and upstream importer/build/ELF/RELRO/APK verification scripts. It does **not** include the upstream C/C++ tree, native `.so` libraries or engine support assets. No APK build or physical-device play test was completed. GZDoom is therefore not yet playable in this release.
