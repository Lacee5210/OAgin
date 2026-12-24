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


## Device log follow-up — actual 0.5.97 failure and filesDir alias fix

The new HONOR CRT-NX1 log from 2026-12-23, 22:41, provides a complete Java-side failure point:

- `QUAKE4_NATIVE_LIBRARY_LOAD_OK` loaded `OQ4Cxx`, `SDL3` and `quake4` in 39 ms.
- `QUAKE4_WORKING_DIRECTORY_SET` succeeded for the private `game-incoming` directory.
- `QUAKE4_CORE_CONTENT_VERIFY_START` was emitted.
- 33 ms later, `QUAKE4_ARGUMENT_PREPARATION_FAILED` reported `java.io.IOException: Quake 4 Core path contains a symbolic link: files`.
- The stack points to `Quake4PackageStorage.checkNoLink(filesDir)` at the initial private-root validation in `verifyInstalledCoreContent`. It occurs before the runtime manifest, package revision or any `baseoq4` overlay file is opened. `QUAKE4_PROCESS_EXIT_CAPTURED` classified the isolated process as `JAVA_CRASH`; it was not a native crash.

This is an Android path-alias false positive, not evidence that the installed Quake 4 Core contains a symlink or has corrupted files. `Context.getFilesDir()` is a trusted platform-supplied path. Android may resolve a system-managed parent alias during `getCanonicalFile()`; equality of the complete textual absolute and canonical paths is therefore too strict for this trusted root.

The fix separates the trust boundary: the final `filesDir` entry itself is rejected if `Files.isSymbolicLink(filesDir.toPath())` is true, then the trusted path is canonicalized once. Only after that do we resolve OAgin/Core descendants, retaining the old canonical-path equality and payload-containment checks on every child. Unit tests cover an Android-like parent alias that must be accepted, a final files-dir symlink that must be rejected, and an invalid non-directory root.

The Activity additionally records both original and canonical files-directory paths in `QUAKE4_PRIVATE_FILES_ROOT`. The two Android CI workflows now execute `:quake4-runtime:testDebugUnitTest` so this storage regression cannot regress silently.

The 0.5.97 package was successfully assembled and published as the latest release, but its physical Quake 4 launch failed at this storage gate. Version 0.5.98 / versionCode 106 contains the correction. Reuse the seven-library Quake 4 Core from run #49219816681; no engine builder is selected. Device confirmation remains pending.


## 0.5.98 package result — successful build, device retest pending

- PR #47 merged to main as `cfa3ad72d819fc250a386a8a513555a73fe77de8`.
- PR regression run [#1434](https://github.com/Lacee5210/OAgin/actions/runs/51447322352) passed 576 Python tests, app Java/JVM tests, touch-controls JVM tests, and `:quake4-runtime:testDebugUnitTest`.
- Package-only run [#1071](https://github.com/Lacee5210/OAgin/actions/runs/51448677425) succeeded. It restored the 13 independently built ARM64 engine artifacts, passed the 14-runtime ARM64 inventory and native hash/provenance checks, assembled the APK, compiled the Core Host SDK example and passed APK/16 KB alignment verification.
- Stable Latest Release: [OAgin v0.5.98](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.98).
- APK asset: [OAgin-v0.5.98-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.98/OAgin-v0.5.98-Android-ARM64-debug.apk), 212,279,845 bytes.
- SHA-256: `ac59b8cc5d253af88665027a7987ea99cc0872c1a602d1ac5165a094da8d1464`. Checksum sidecar: [OAgin-v0.5.98-Android-ARM64-debug.apk.sha256](https://github.com/Lacee5210/OAgin/releases/download/v0.5.98/OAgin-v0.5.98-Android-ARM64-debug.apk.sha256).
- The Quake 4 Core from isolated engine run #49219816681 was restored and hash-verified; no native engine/Core was rebuilt.
- **This establishes that the corrected APK builds and passes CI, not yet that Quake 4 is playable on the phone.** Install 0.5.98 on the HONOR CRT-NX1 and verify main-menu entry plus single-player map loading. The Activity now emits `QUAKE4_PRIVATE_FILES_ROOT` with both the original and canonical `filesDir` paths for the next diagnosis if needed.

## Graphics / Surface investigation — 2026-12-23

The new report describes intermittent audio with a black display and, when frames appear, a correctly rendered front-end menu but a zoomed/stretched 3D world and in-engine cinematics. The image attached with this report is the OAgin logo, not a Quake 4 gameplay frame or engine log, so no frame-level GPU error can be diagnosed from that attachment.

The pinned source comparison found two concrete differences between OAgin's Android Activity and the official openQ4 Android host:

- OAgin set r_fullscreen=1; the pinned upstream Android Activity sets r_fullscreen=0. In openQ4, r_fullscreen=1 enters SDL3's fullscreen display-mode/surface transition code. The Android Activity already owns the immersive fullscreen surface, so this is a redundant second transition.
- The pinned SDL3 backend creates a resizable render window. SDL 3.4.18's default SDLActivity.setOrientationBis() chooses SCREEN_ORIENTATION_FULL_USER for a resizable window when no explicit orientation is supplied. The upstream openQ4 Activity overrides that callback and reapplies its Android orientation policy. OAgin inherited SDL's default, which could override the Activity manifest's sensorLandscape request.

These two settings can make the renderer initialize/update against a display extent that does not match the final landscape Surface. This is consistent with the differing 2D menu and 3D/cinematic projection symptoms and the intermittent blank presentation. It is a source-contract diagnosis, not a claim that the user's device has already passed a retest.

The 0.5.99 candidate therefore:
1. Pins SDL callback orientation to Android SCREEN_ORIENTATION_SENSOR_LANDSCAPE, reapplied on create/resume/configuration change.
2. Uses the official Android-host r_fullscreen=0 setting and leaves immersive fullscreen presentation to the Activity.
3. Logs the SDL orientation request and Android configuration dimensions for any follow-up device diagnosis.
4. Reuses all native engine Core artifacts. No Quake 4 or unrelated native engine compilation is selected.

Device acceptance remains outstanding until repeat launch, map rendering, camera movement and an in-game cinematic are verified on the HONOR CRT-NX1.

## Follow-up gameplay FOV screenshots — 2026-12-24

The newly supplied screenshots show the Quake 4 front-end/pause menu is acceptable, but the 3D gameplay/cinematic presentation still appears excessively zoomed and perspective-stretched while rotating. This proves that the previous Android orientation and SDL fullscreen-mode correction was not sufficient to resolve gameplay framing.

The screenshots are 1536×695, approximately 2.21:1. The source path in the pinned openQ4 game module derives FOV from the renderer's actual pixel width and height: `GetScreenAspectRatio()` reads `renderSystem->GetScreenWidth()/GetScreenHeight()`, and `CalcFov()` expands the horizontal FOV from the 4:3 baseline for wider surfaces. With the default 90-degree base FOV, a 2.21:1 drawable yields about 118 degrees horizontal FOV; a 16:9 drawable yields about 106 degrees. The extremely wide projection is consistent with the zoomed/wide-angle appearance and side perspective distortion described by the user. The 2D menu uses a separate presentation path and can remain visually acceptable.

Root cause in the OAgin integration: the repository already contained a tested 16:9 Android contain viewport and a source patcher for SDL Activities, but the Quake 4 builder did not apply that patch. Quake 4's SDL SurfaceView therefore continued to occupy the full 2.21:1 device window.

The 0.5.100 candidate now applies the existing viewport patch to Quake 4's SDL3 Activity in both the checked-in host and the pinned-source builder. The wrapper holds the native SurfaceView and in-window touch layer together inside a centered 16:9 area without cropping/stretching. It also declares the shared `:oagin-touchcontrols` module dependency explicitly. The existing native Core is reused unchanged; no Quake 4 or unrelated native engine compilation is selected.

For the supplied 1536×695 display buffer, the testable target Surface geometry is 1236×695, with symmetric side letterboxing. Device validation must confirm that:
- the main menu and pause menu still render correctly;
- a single-player map and cutscene use the 16:9 area without zoom/crop/stretch;
- camera rotation no longer produces the reported edge stretching;
- virtual controls and HUD remain aligned with their touch targets;
- repeated launch and return-to-menu cycles retain the same Surface size.

The repository/CI changes are not treated as proof of physical-device acceptance until these checks are completed on the HONOR CRT-NX1.
