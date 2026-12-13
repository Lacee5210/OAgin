# OAgin 0.5.12 — OpenJK pre-build audit record

Date: 2026-11-20

## Scope

This audit checks the 0.5.12 source snapshot before an Android NDK build. It covers the two OpenJK single-player targets (Jedi Outcast and Jedi Academy), Gradle/CMake configuration, SDL2 Java/JNI relocation, native module loading, touch input, runtime gating, dependency locks, source patcher idempotence and the existing Xash3D regression surface.

## Findings and fixes

- **Fixed — touch primary mouse button did not release.** `OpenJkTouchControls.mouseButton(false, ...)` previously called `SDLActivity.onNativeMouse(1, ACTION_UP, ...)`. SDL's Android mouse handler interprets the first parameter as the *new button-state bitmask*, not a button identifier; leaving bit 0 set on `ACTION_UP` can retain the primary mouse button. The code now sends `down ? 1 : 0`, and a regression test checks the FIRE-up and menu-tap down/up paths.
- **Fixed — synthetic controls could remain pressed across app pause.** The SDL host now releases all tracked touch keys/buttons before delegating `onPause()` to SDL; this covers a lifecycle interruption where Android does not deliver the expected final touch-up event.
- **Fixed — multi-touch could release another pointer’s input.** Touch keys are tracked by pointer ownership, the primary mouse button is reference-counted across FIRE/menu taps, look motion preserves the active mouse-button mask, and only one pointer can own the virtual movement stick at once.
- **Fixed — a second game/profile request could target the existing `singleTask` SDL host.** Replacing already-loaded native engine libraries inside the same process is unsafe. The host now keeps its current intent/engine and displays an explicit message asking the user to close the active game before starting another title/profile.
- **Reviewed — AGP built-in Kotlin DSL.** `enableKotlin = false` remains in `app/build.gradle`: the project uses AGP 9.4.0, and the official AGP 9 migration guidance supports module-level `enableKotlin = false` for modules without Kotlin sources. It is not an invalid DSL entry and was not removed.
- **Fixed — Android renderer lookup could run before the `.pk3` DLL rejection.** The Android SONAME lookup now runs only after OpenJK rejects `.pk3`-named pseudo-libraries; the clean-source patcher inserts the lookup at the same guarded location, and the source + clean-upstream regression tests verify that order.
- Earlier 0.5.12 fixes remain in place: the GL4ES Android GBM/KMSDRM path is disabled with `GBM=OFF`; the Jedi single-player game-module loader has a SONAME fallback for unextracted APK libraries; SDL2 Java and native JNI package names are relocated together; GL4ES and SDL2 versions/checksums are pinned; and the NDK/SDK CMake prerequisites are strict.

## Passed checks

- Full project Python regression suite: **49 tests passed** (`python3 -m unittest discover -s tests -v`). This includes both OpenJK and Xash3D tests, clean-source patcher idempotence and the touch-release, multi-touch ownership, pause-release and native-host session and pinned source-version fallback regression tests.
- Java touch-overlay source compilation: **passed** with `javac -Xlint:all -Werror` against temporary Android/SDL API stubs. A separate Java behavior harness also passed overlapping jump pointers, simultaneous FIRE/look/menu interactions, single-stick ownership and ACTION_CANCEL release. These checks are not a substitute for compilation against the real Android SDK/device.
- Python syntax compilation: **passed** (`python3 -m compileall -q scripts tools tests`).
- Shell syntax validation: **passed** (`bash -n` on every `scripts/*.sh` file).
- OpenJK CMake configure/generate gate: **passed**. It generated target metadata for `openjk_sp`, `openjo_sp`, `jagame`, `jospgame`, `rdsp-vanilla` and `rdjosp-vanilla`; every checked shared target carried the 16 KB linker page-size flag and used the OAgin native output directory. The simulated GL4ES branch also confirmed that GBM/KMSDRM pkg-config is not entered with `GBM=OFF`. The generated OpenJK version header embeds `archive-f68fcd6815f4` from the pinned source revision instead of falling back to `vUNKNOWN` when `.git` metadata is absent.
- SDL `SDL_main` export probe: **passed**. A small host-side shared-object probe compiled with hidden default visibility still exported `SDL_main` through SDL's `SDLMAIN_DECLSPEC` annotation.
- The uploaded OpenJK source archive SHA-256 continues to match the pinned source identity in the OAgin provenance manifest.
- The checked-in runtime provenance remains fail-closed: no native build, 16 KB ELF attestation, imported SDL Activity, packaged native-library inventory or device verification is falsely marked complete.

## Blocked / not performed

- Android SDK Platform 36, Build-Tools 36.0.0, NDK 28.2.13676358, SDK CMake 3.22.1 and `adb` are not installed in this execution environment. `scripts/inspect_openjk_android_readiness.py --json` correctly reports `readyForAndroidNativeBuild=false` and `playable=false`.
- `./gradlew help --no-daemon` was attempted but the wrapper could not download the pinned Gradle 9.6.0 distribution because this environment cannot resolve `services.gradle.org` (DNS error). Gradle script evaluation and Android task graph therefore remain unverified here.
- SDL2 and GL4ES dependency source trees are not bootstrapped in this source snapshot; the bootstrap script must download the checksum-/commit-pinned sources before native configuration.
- The CMake gate uses stub SDL2/GL4ES targets. It verifies CMake configuration, target creation and link metadata only; it does **not** compile or link the actual OpenJK, SDL2 or GL4ES sources.
- No ARM64 `.so`, APK, Android installation, game menu/level, audio, touch/gamepad or lifecycle smoke test was performed.

## Release status

**Not playable yet.** The source audit found and fixed touch release, lifecycle input-release, native-host session-handling and ZIP-source version-identification bugs, then passed the available source/configuration checks. The next milestone is the real NDK/ARM64 compile, followed by ELF/dependency/16 KB validation, APK verification and on-device tests of Jedi Outcast and Jedi Academy separately. Commercial game data is not bundled.
