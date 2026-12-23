# Quake 4 launch failure — Android host working-directory contract and diagnostics

Date: 2026-12-23  
Affected component: OAgin Quake 4 SDL3 Activity / openQ4 v0.15.0  
Application candidate: OAgin 0.5.97 / versionCode 105  
Quake 4 native Core: reused unchanged

## Device evidence

The supplied `oagin.log` records two Quake 4 launch attempts on the HONOR CRT-NX1:

- The game-library scan completed from the cached index.
- The launch staging cache reported 32 staged PK4 archives (2,818,946,572 bytes).
- Both attempts reached `ENGINE_ACTIVITY_HANDOFF` and `QUAKE4_ACTIVITY_HANDOFF`.
- The launcher explicitly recorded `nativeStartup=unconfirmed`; it had no evidence that the isolated `:quake4` process had loaded SDL3 or entered openQ4's native main function.

The supplied log proves that staging and the Android hand-off completed. It does **not** contain the native failure reason because the Quake 4 Activity runs in a separate Android process whose Java exceptions and native exit were not previously captured by the launcher logger.

## Pinned upstream host contract

The investigation was checked against the exact OAgin openQ4 pin, v0.15.0 commit `0fc858e6e7ea771859c122249a255a402f9c6363`.

The Android platform source defines `Sys_DefaultBasePath()` in terms of `Posix_Cwd()`, and its source comment states that the Android host must change the process working directory to the retail game-data root before entering the engine. That root is the directory **containing** `q4base/`, not the `q4base/` directory itself.

OAgin already supplied the correct `+set fs_basepath` and set `OPENQ4_CONTENT_ROOT`. The pinned POSIX Android implementation reads `OPENQ4_CONTENT_ROOT` in `Sys_DefaultCDPath()`, and the filesystem then assigns the locked `fs_cdpath` from that function. Therefore the original suspicion that OAgin omitted `fs_cdpath` was incorrect; adding a second `+set fs_cdpath` would be redundant and is not retained.

The source-level host contract that was missing from OAgin was the explicit process working-directory change before `SDL_main`.

## Correction

Before SDL invokes openQ4's native main function, `Quake4Activity.getArguments()` now:

1. Validates the canonical private `game-incoming/` directory and its `q4base/` child.
2. Changes the isolated `:quake4` process working directory to `game-incoming/` using `Os.chdir()`. An Android errno fails the launch closed with a diagnostic instead of silently continuing.
3. Keeps `+set fs_basepath` on that same directory.
4. Verifies the active Core overlay and retains `OPENQ4_CONTENT_ROOT`, which the pinned Android platform implementation uses for its locked `fs_cdpath`.
5. Retains the private `OPENQ4_SAVE_ROOT`, `OPENQ4_NATIVE_LIBS`, `fs_savepath` and `fs_cachepath` setup.

No retail game files or Core overlay are copied into the APK or duplicated.

This is a source-contract correction supported by the pinned upstream code. The previous device log does not prove that the absent `chdir()` alone caused the observed failure; physical-device acceptance remains required.

## Isolated-process diagnostics

The Quake 4 Activity runs in `:quake4`, which has a separate VM and uncaught-exception handler from the launcher. New diagnostics record:

- isolated process/Activity startup;
- the exact native library-load sequence and result;
- resolved process working directory, `fs_basepath`, Core content root, save/cache roots and native-library directory;
- launch argument construction;
- elapsed time for native library loading, full Core overlay SHA-256 verification and total argument preparation;
- SDL main entry, return and Java-side failures.

The full overlay hash check is performed before the native main function. Its duration is now explicit in the process log, so a long validation phase can be distinguished from an SDL/native startup failure. The launcher also inspects Android's historical `:quake4` process-exit records after returning to the foreground. It records the exit reason/status, saves an available Android tombstone trace, and copies the tail of a recent `openq4.log` into `OAgin/Logs/oagin.log`.

This closes the previous diagnostic gap: the next failed device launch should identify whether Activity setup, SDL/native library loading, openQ4 filesystem initialization or a native crash stopped startup.

## Build isolation

This is APK-owned Java host code and diagnostics only.

- No Quake 4 native library was rebuilt.
- The existing verified Quake 4 Core is reused.
- No other engine/Core builder is selected.
- The application version is advanced to 0.5.97 / versionCode 105.
- Regression tests cover the Android working-directory contract, existing Core content environment contract and isolated-process diagnostics.

## Acceptance boundary

Passing source tests and package verification confirms the Java host contract, not device gameplay. The change is accepted as device-verified only after OAgin 0.5.97 starts Quake 4 on the HONOR CRT-NX1, records the native filesystem startup paths, reaches the menu, and enters a single-player map. Multiplayer remains a separate validation item.

## CI follow-up: stale source-text assertion (2026-12-23)

The first complete self-hosted run for this candidate reached the Python regression suite successfully after checkout and LFS materialization. Run `51408944990`, job `158847916207`, completed the suite with 575 tests: 574 passed, one failed, and two were skipped by the downstream runner after the suite returned non-zero.

The only failure was `test_quake4_dynamic_modules_are_extracted_for_native_library_dir_dlopen`. Its assertion required the old one-line call:

```java
setEnvironmentVariable("OPENQ4_NATIVE_LIBS", getApplicationInfo().nativeLibraryDir);
```

The Activity now first stores the same Android `nativeLibraryDir` value in `nativeLibraryDirectory` so it can also be included in startup diagnostics, and then passes that variable to `setEnvironmentVariable`. The behavior and path are unchanged; the test was coupled to the former source formatting rather than the environment-variable contract.

The regression now checks both the `nativeLibraryDirectory` assignment and its use for `OPENQ4_NATIVE_LIBS`. This is a test-only correction. No engine source, native library, immutable Core artifact, or engine build matrix entry was changed. The required CI rerun is still pending.


## CI follow-up: Android working-directory API correction (2026-12-23)

The corrected regression assertions were exercised in run [#1429](https://github.com/Lacee5210/OAgin/actions/runs/51410939803). The complete Python regression suite passed, the isolated touch-controls JVM tests passed, and the shared touch-controls Android library assembled successfully. The app JVM/source compilation then exposed a real Android API mismatch in the first working-directory implementation:

```
Quake4Activity.java: Os.chdir(directory.getAbsolutePath())
error: cannot find symbol — method chdir(String) in android.system.Os
```

Android's public `android.system.Os` wrapper does not expose `chdir(String)`. The earlier implementation's assumption that it did was incorrect; the Java source therefore could not compile, and the candidate must not be packaged or released in that state.

### Corrected implementation

The APK already builds and packages the stable app-owned `liboagin_core_host.so` from `app/src/main/cpp/oagin_core_host_jni.cpp`. The Quake 4 Activity now explicitly loads that existing library in its isolated `:quake4` process and invokes a narrowly scoped JNI bridge. The bridge calls POSIX `chdir()` for the validated canonical `game-incoming/` directory and returns the captured errno to Java. Java converts a non-zero errno, or a missing JNI library/symbol, into an `IOException` and fails the launch closed.

This adds no new shared library, no native engine/Core inventory item, and no new engine build. The existing app-owned Core Host JNI library is simply extended with one exported process-working-directory function; its usual Gradle/CMake build and APK verification already cover it. Quake 4's seven verified Core libraries, all other engine artifacts and their run IDs remain unchanged.

Run #1429 is a failed compile and is not a successful APK build. The corrected JNI bridge and its source regression test require a fresh CI run before PR #46 can be merged. Physical-device launch validation remains pending.


## CI follow-up: explicitly compile the APK-owned JNI host

The app JVM task `:app:testDebugUnitTest` verifies Java/Kotlin compilation but does not guarantee that the app module's CMake target is built. Because the Quake 4 working-directory bridge is exported by the existing `liboagin_core_host.so`, the PR regression workflow now runs `:app:externalNativeBuildDebug` explicitly before the app JVM tests. This compiles the changed JNI source in the normal app-owned NDK/CMake target and catches missing JNI declarations, native headers or symbol compile errors before merge. It builds only the shared APK host library; no game engine builder or Engine Core artifact is selected.
