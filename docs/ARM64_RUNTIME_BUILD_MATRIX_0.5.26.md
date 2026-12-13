# OAgin 0.5.26 — ARM64 runtime build handoff

> **Historical snapshot:** this handoff records the build state observed for OAgin 0.5.26. Its 1/11 result predates the successful OAgin 0.5.43 combined-package validation, which checked all eleven independently built engine artifacts. For the current 0.5.44 app-only changes and APK packaging status, see [`../BUILD_STATUS.md`](../BUILD_STATUS.md), [`VALIDATION_0.5.43.md`](VALIDATION_0.5.43.md) and [`VALIDATION_0.5.44.md`](VALIDATION_0.5.44.md).

## Integrated runtime modules

The application currently includes eleven dedicated Android runtime modules. Their expected output libraries and current build status are tracked by `tools/audit_android_arm64_readiness.py` and each module's `oagin-*-runtime.json` provenance manifest.

| Runtime module | Android game support | Required native outputs | Current result |
|---|---|---|---|
| GZDoom / UZDoom | Doom-family profiles | `libGZDM.so`, `libuzdoom.so` plus dependencies | Source port checkout and NDK build not run |
| FTEQW | Quake / Quake II / Quake III / Hexen II compatible profiles | `libftedroid.so` | NDK build not run |
| Xash3D FWGS | Half-Life / Opposing Force / Blue Shift | `libXSH2.so`, `libxash.so` | Recursive upstream checkout and NDK r29 build not run |
| OpenJK | Jedi Outcast SP / Jedi Academy SP | Nine ARM64 libraries in the OpenJK manifest | Native bundle structurally verified; device test outstanding |
| Chocolate Doom | Doom / Heretic / Hexen / Strife | SDL alias plus four frontends | NDK build not run |
| uHexen2 | Hexen II / Portal of Praevus | SDL alias plus engine | NDK build not run; upstream SDL2 Android patch remains experimental |
| Serious Sam Classic | The Second Encounter | `libSeriousSamOagin.so`, C++ runtime | NDK build not run |
| QuakeSpasm | Quake / Hipnotic / Rogue | SDL alias plus engine | NDK and pinned GL4ES source build not run |
| ioquake3 | Quake III / Team Arena / OpenArena | SDL alias plus engine | NDK build not run |
| dhewm3 | DOOM 3 / Resurrection of Evil | SDL alias, two engines, C++ runtime | NDK and GL4ES source build not run |
| Yamagi Quake II | Quake II / The Reckoning / Ground Zero | SDL alias, engine, GLES3 renderer, game module | NDK build not run |

**Verified native runtime count: 1/11.** Only OpenJK currently has an actual ARM64 JNI library set whose ELF headers, dependencies, hashes and 16 KB load-segment alignment match its manifest. No other module may be treated as playable solely because it has a Gradle module, adapter, source files or expected library names.

## Build environment blockers observed in this workspace

The following SDK files were present: Command-line Tools, Platform-Tools, SDK Platform 36 and Build-Tools 36.0.0. The following were not present:

- Android SDK Platform 35 (`platforms/android-35/android.jar`)
- Android SDK CMake 3.22.1 (`cmake/3.22.1/bin/cmake`)
- Android NDK r27c `27.2.12479018`
- Android NDK r28c `28.2.13676358`
- Android NDK `29.0.14206865` (required by the current Xash3D upstream project)

Host Java 21, CMake 3.31.6 and Ninja 1.12.1 are installed. The Google SDK package host did not resolve during this build session, so the missing packages could not be installed here.

## Additional uploaded engine source candidates

- **Quake 4 / OpenQ4:** the uploaded `openq4-0.14.1-android-dependency-sources.zip` contains SDL3 3.4.18 and OpenAL Soft dependencies, not the OpenQ4 game engine source. A proper Quake 4 engine source checkout is still required before an Android runtime can be built. The DOOM 3 `dhewm3` runtime cannot be assumed to run Quake 4 game code.
- **Return to Castle Wolfenstein / iortcw:** source snapshot retained, but its uploaded tree has desktop makefiles and SDL headers, not an OAgin Android Activity/JNI port.
- **The Dark Mod:** source snapshot retained, but no Android platform layer/runtime module exists.
- **OpenArena:** its current OAgin game profile uses the ioquake3 runtime. The separate OpenArena engine source is retained for reference, not built as a duplicate runtime.
- **Wolfenstein 3D:** the uploaded DOS source has restrictive license terms and is excluded from this release's third-party source archives and runtime catalog.

## How to reproduce the audit

From the OAgin repository root:

```bash
export ANDROID_HOME="$HOME/Android/Sdk"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
python3 tools/audit_android_arm64_readiness.py \
  --root . --sdk-root "$ANDROID_SDK_ROOT" \
  --markdown-out docs/ARM64_RUNTIME_READINESS_0.5.26.md \
  --json-out docs/ARM64_RUNTIME_READINESS_0.5.26.json
```

The audit does not alter manifests or invent libraries. After installing all required SDK/NDK packages and the explicitly pinned upstream source checkouts, run:

```bash
bash scripts/verify_android_builder_env.sh
bash scripts/build_all_arm64_runtimes.sh
```

A complete build still requires device smoke tests for rendering, audio, touch/gamepad input, game-data loading, pause/resume and process teardown.
