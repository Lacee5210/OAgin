# OAgin 0.5.23

## Added: Yamagi Quake II 8.70 Android source integration

- Added a dedicated `:yamagi-runtime` module and `YamagiRuntimeAdapter`.
- Added launch profiles for Quake II, The Reckoning (Xatrix) and Ground Zero (Rogue).
- Vendored the supplied Yamagi 8.70 engine source with a pinned SHA-256 and retained the separate OpenQ4 dependency-only classification.
- Added a pinned SDL 2.32.10 Android Java/JNI import and isolated it as `com.oagin.yamagi.sdl` / `libYQ2S.so`.
- Added an Android SDL entry point, app-private filesystem setup, game/renderer dynamic-loader changes, GLES3-only CMake target configuration and 16 KB linker flags.
- Added four-library ARM64 build and verification tooling for `libYQ2S.so`, `libyquake2.so`, `libref_gles3.so` and `libgame.so`.
- Added private base/mission-pack PAK staging and validation for PACK headers, directory bounds, entry offsets, path traversal, duplicate/case-colliding names and canonical primary/base package selection.
- Added touch movement, right-side look, Fire, Jump, Use, Run and Menu controls.
- Kept commercial game content out of the source package and external mods disabled.
- Added a 12-case Java launch-plan harness and Yamagi integration regressions.

## Validation boundary

The Java launch-plan harness passes 12/12 cases and the source-preparation script is repeatable. The workspace does not contain an Android SDK/NDK, so native ARM64 libraries, APK and device gameplay tests were not produced. All Yamagi native-ready manifest flags remain false, the adapter remains fail-closed, and the full engine matrix remains 1/11 verified (OpenJK only). Refer to [`docs/YAMAGI_QUAKE2_ANDROID_RUNTIME.md`](docs/YAMAGI_QUAKE2_ANDROID_RUNTIME.md) and [`docs/VALIDATION_0.5.23.md`](docs/VALIDATION_0.5.23.md).
