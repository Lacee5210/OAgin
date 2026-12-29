# OAgin FTEQW / FTEDroid Android integration

## 2026-12-29 — Quake 1 HUD stays invisible when FTEQW owns the Activity window Surface

The OAgin 0.5.122 device report established that input and gameplay-state detection were working, but no virtual controls were visible. Its log records `FTEQW_TOUCH_HUD_SYNC_STARTED` and `FTEQW_TOUCH_HUD_MODE gameplay=true surfaceReady=true`. The HUD overlay was attached to the Activity's FrameLayout, so the remaining failure was in Android rendering/composition rather than the native input sink.

The Activity previously called `getWindow().takeSurface(this)`. Android's Window API specifies that, after this call, the window's View hierarchy no longer draws into that Activity Surface. FTEQW renders directly into that Surface, while `OaginTouchControlsView` is an ordinary Android View. The view hierarchy continued receiving touch and layout events, but was not composited over the native image.

The Activity now uses `NativeContentView extends SurfaceView`, with the existing FTEQW Activity registered as its `SurfaceHolder.Callback2`. RGB_565 format, the deferred landscape startup gate, native `surfacechange()` attach/detach and the renderer/input JNI ABI are preserved. `Window.takeSurface()` has been removed. The shared OAgin HUD remains the final child in the FrameLayout, is explicitly visible and is brought to the front. Android's standard SurfaceView Z-ordering keeps the game surface below the normal View hierarchy.

The Activity records the selected Surface host, the touch HUD's measured/visible layout and a one-time gameplay `onDraw()` diagnostic. The source regression gate now checks these composition contracts and the FTEQW source importer hardener emits a SurfaceView-based host, preventing a future import from restoring the window-owned Surface.

The target package is OAgin 0.5.123 / versionCode 131. This is Java/Android host-only work; FTEQW Core #52620509461, Quake 4 Core #52516427322 and all other verified Engine Cores remain unchanged. Physical-device acceptance still requires visible controls and working movement/look/action inputs in gameplay, plus preserved menu cursor clicks.

## 2026-12-29 — OAgin 0.5.122 package published

OAgin 0.5.122 / versionCode 130 is stable and published. Package-only workflow [#52628063287](https://github.com/Lacee5210/OAgin/actions/runs/52628063287) passed 660 clean-source tests (2 skipped), Quake 4 Android host unit tests, the complete 14-runtime ARM64 matrix, all per-library SHA-256 attestations and 16 KB ELF/ZIP alignment. It restored all thirteen independently built Core artifacts and rebuilt zero native engines. APK size is 211,860,617 bytes; SHA-256 is `4feb7d32d4929288bdd899e6a47b8a981044ebe45d3c4c5996f2959f7f2c9f93`.

The application contains the Java-only FTEQW gameplay HUD lifecycle correction. FTEQW Core #52620509461 and Quake 4 Core #52516427322 remain unchanged. Device validation is still required to confirm the virtual movement/look/actions appear in gameplay and the menu cursor remains functional.

## 2026-12-29 — gameplay HUD poll restart after deferred native startup

The OAgin 0.5.121 target-device screenshot confirmed correct Quake 1 landscape output and working menu cursor taps, but the virtual FPS controls were absent after entering the 3D game. Source inspection found that the shared HUD is attached to the FTEQW Activity but remains in menu mode until its 150 ms `wantrelative()` poll reports gameplay.

In the deferred-landscape startup flow, `onResume()` can occur before a stable Surface exists. The first poll sees `nativeStarted == false` and returns; when `surfaceChanged()` later completes native startup, the poll was not restarted. The new `startTouchModeSync(source)` helper starts it after successful native startup and Surface attachment and restarts it on resume. New diagnostics record poll startup and each gameplay-mode transition. The existing native state signal remains authoritative to preserve menu cursor behaviour.

This is an APK-owned Java fix only. OAgin 0.5.122 / versionCode 130 will reuse FTEQW Core #52620509461, Quake 4 Core #52516427322 and every other verified native Engine Core unchanged. Physical-device retest must confirm the movement stick, look surface and action buttons appear during gameplay and that menu cursor taps still work.

## 2026-12-29 — OAgin 0.5.121 package published

Stable [OAgin 0.5.121](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.121) / versionCode 129 is published. Package-only workflow [#52621366605](https://github.com/Lacee5210/OAgin/actions/runs/52621366605) passed the 659-test source regression suite (2 skipped), Quake 4 Android host unit tests, full fourteen-runtime matrix, native SHA-256 attestation, dependency/SONAME checks and APK ELF/ZIP 16 KB alignment. It restored thirteen independently built ARM64 Core artifacts; no native engine was rebuilt during package assembly.

APK SHA-256: `043ae50f4d4b9e5f78ab2b3e58ab397039a0f50ac0782014fc9e77298ce2d919`; size 211,859,713 bytes. The separately published FTEQW Core is [oagin-engine-fteqw-52620509461](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52620509461). The Android FTEQW compile-command gate verified `ANDROID` + `GLQUAKE` and rejected `VKQUAKE`. Quake 1 physical-device orientation acceptance remains pending until this APK is installed and the game is cold-launched on the target phone.


## 2026-12-29 — GLES-only FTEQW Core build

The user's 0.5.120 device retest showed that Android Vulkan priority bypassed the previous GLES landscape fix. The Android FTEQW CMake patch now removes `VKQUAKE` after upstream Vulkan-header detection; the GLES backend remains enabled.

The isolated FTEQW ARM64 workflow [#52620509461](https://github.com/Lacee5210/OAgin/actions/runs/52620509461) passed the full 659-test source/regression gate (2 skipped), then built and published immutable Core [oagin-engine-fteqw-52620509461](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52620509461). The explicit compile-command verifier passed: Android GL video code had `ANDROID` + `GLQUAKE`, and no FTEQW compile command had `VKQUAKE`. ELF64/AArch64, 16 KB segment alignment and dependency checks passed. Archive SHA-256: `770c7a5238d7f899d0e2043dba480418171f61db926a6c8ad3261b6eb81f17a0`.

Only FTEQW was rebuilt. The artifact manifest was advanced to this run, preserving the existing Quake 4 Core #52516427322 and all other verified Engine Cores. The engine matrix is now package-only for OAgin 0.5.121 / versionCode 129. The combined APK still needs its own source, native-inventory, checksum, dependency, ELF and 16 KB alignment verification. A fresh physical-device Quake 1 test is still required after installation.


**Current OAgin update:** 0.5.123 (FTEQW native host uses a dedicated SurfaceView so gameplay touch HUD can render above it; package/device verification pending)  
**Minimum Android API:** 29 (Android 10)  
**Target ABI:** `arm64-v8a`  
**Renderer requirement:** OpenGL ES 2.0  
**Upstream:** https://github.com/fte-team/fteqw

## 2026-12-29 — 0.5.120 retest: Android Vulkan priority bypasses the GLES landscape fix

The user's 0.5.120 screenshot still shows classic Quake rotated, while the new `oagin.log` confirms FTEQW Core #52574593677 was installed and the native engine attached to a 2388x1080 landscape Surface. The previous Android screen-angle correction did not resolve the actual device output.

Upstream CMake adds `VKQUAKE` when Vulkan headers are detected and explicitly includes it in the Android platform defines. In `engine/gl/gl_viddroid.c`, Android Vulkan has priority 3 while GLES2 has priority 2. The previous OAgin patch modified GLES and software renderer paths, but not Vulkan. Since this Android integration requires OpenGL ES 2.0, the Android FTEQW build must select GLES rather than allow the higher-priority Vulkan backend.

The new patcher removes `VKQUAKE` from the final Android `FTE_DEFINES` list after upstream feature detection, retaining `ANDROID` and `GLQUAKE`. The native build exports `compile_commands.json` and runs `tools/verify_fteqw_android_backend.py` before compilation. That gate rejects `VKQUAKE` from every FTEQW compile command and requires `GLQUAKE` plus `ANDROID` on the Android GL video source. A source regression test simulates global Vulkan detection and verifies the Android-only removal.

Only FTEQW ARM64 Core is selected for the next build. OAgin 0.5.121 / versionCode 129 will then be assembled package-only, reusing all other verified Engine Cores unchanged. Device acceptance remains pending a cold-launch test on the target phone.


## 2026-12-29 — fix the Android landscape macro guard

The current OAgin 0.5.119 device log reproduces the Quake 1 sideways render while FTEQW starts successfully on a 2388x1080 landscape Surface. Core #50886566739 was installed, but its source helper used `#ifdef ANDROID`. Ordinary Android NDK application builds define `__ANDROID__`, not bare `ANDROID`; the helper therefore selected the desktop fallback and continued reading a saved `gl_screenangle`. The landscape Activity and deferred Surface startup were already functioning.

The native source patcher now emits `#if defined(__ANDROID__)`, forcing the renderer's effective screen angle to zero only on Android. Regression coverage compiles and runs the exact helper with and without `-D__ANDROID__`, checking that Android ignores a stored 90-degree angle while desktop preserves it. See [the renderer validation record](VALIDATION_FTEQW_ANDROID_DISPLAY_ROTATION.md). Rebuild only the FTEQW ARM64 Core; the subsequent APK assembly restores the remaining verified cores unchanged. Physical-device acceptance is pending until the corrected APK is installed and retested.


## Source and local changes

The OAgin release retains the supplied upstream source archive at `third_party/sources/fteqw-master.zip`. The archive SHA-256 and the SHA-256 digest of each engine support resource are recorded in `fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json`. The upstream license is retained at `third_party/licenses/fteqw/LICENSE`.

OAgin imports `engine/droid/src/com/fteqw/FTENativeActivity.java`, `engine/droid/fte.cfg`, `engine/droid/configs/touch.cfg` and only the named `touch_*.tga` controls. It does not import or package commercial game archives.

There are two local changes in the copied Activity. The startup path reads `oagin.fteqw.runtime_directory` from the launch Intent (falling back to the upstream external-files location for standalone use), and the launch-intent handler ignores a missing URI instead of passing a null Java string to JNI. The patch is labelled inside the Java source and is not submitted upstream.

## Supported game profiles

| OAgin game ID | FTE manifest game | Game data folders | Primary package | Base game required |
|---|---|---|---|---|
| `quake1` | `quake` | `id1` | `id1/pak0.pak` | No |
| `quake1-enhanced` | `quake` | `rerelease/id1` plus basedir `QuakeEX.kpf` | `id1/pak0.pak` | No |
| `quake1-hipnotic` | `hipnotic` | `id1`, `qw`, `hipnotic` | `hipnotic/pak0.pak` | `id1/pak0.pak` |
| `quake1-rogue` | `rogue` | `id1`, `qw`, `rogue` | `rogue/pak0.pak` | `id1/pak0.pak` |
| `quake2` | `quake2` | `baseq2` | `baseq2/pak0.pak` | No |
| `quake2-xatrix` | `quake2` | `baseq2`, `xatrix` | `xatrix/pak0.pak` | `baseq2/pak0.pak` |
| `quake2-rogue` | `quake2` | `baseq2`, `rogue` | `rogue/pak0.pak` | `baseq2/pak0.pak` |
| `quake3` | `quake3` | `baseq3` | `baseq3/pak0.pk3` | No |
| `hexen2` | `hexen2` | `data1` | `data1/pak0.pak` | No |

This matrix is the implemented OAgin mapping, not a claim that every retail release, expansion variant or mod has been device-tested. Quake III Team Arena and OpenArena remain mapped to the ioquake3 catalogue entry rather than this FTEQW adapter.

## Quake Enhanced / KEX rerelease profile

Quake Enhanced is kept separate from classic Quake. Its PC rerelease data normally has `rerelease/id1/pak0.pak` and `rerelease/QuakeEX.kpf`; the KPF is a ZIP-compatible support archive used by the rerelease content. FTEQW has upstream community-documented support for replacing the KEX client with FTEQW. See the [Quake Enhanced folder layout](https://github.com/sultim-t/vkquake-rt/issues/47) and the [FTEQW Quake Enhanced support discussion](https://quakeone.com/forum/news/quake/283211-quake-enhanced-is-out-now/page2).

OAgin's `quake1-enhanced` catalogue profile uses FTE's `game quake` manifest with `id1` as the base game. The launch planner requires `id1/pak0.pak` and the basedir-level `QuakeEX.kpf`. Staging maps the KPF to the FTEQW runtime data root (beside `default.fmf`), not inside `id1/`; the installer validates it as a ZIP archive and refreshes it on later imports. The classic `quake1` profile deliberately excludes KEX rerelease PAK signatures so it cannot silently choose the wrong data layout.

The target-device log supplied on 2026-12-19 shows the previous launcher route selecting `gameId=quake1`, staging 11 files (263,378,540 bytes), then handing off to FTEQW without recording a native startup result. Source inspection found that the old generic remapper accepted only files below `id1/` or `qw/` and rejected a single-component basedir file such as `QuakeEX.kpf`. OAgin 0.5.79 adds the dedicated enhanced profile and a strict root-file allowlist; it also emits `FTEDroid` logcat markers for Activity start, native-library load and native initialization result.

The previously verified FTEQW ARM64 native build [#49090407738](https://github.com/Lacee5210/OAgin/actions/runs/49090407738) is reused unchanged. This fix does not invoke `scripts/build_fteqw_native.sh` or rebuild any other engine. Quake Enhanced device retest remains required before it can be marked playable.

## Data staging and safety

1. OAgin resolves the game-signature match and its SAF source tree.
2. It finds the directory containing the detected primary package and stages all scanned files beneath that source root into a profile-private `game-incoming/` tree, preserving nested paths. Only the exact game directories and explicit root-file allowlist from the selected launch plan are retained. For Quake Enhanced, that allowlist contains only `QuakeEX.kpf`; unrelated files at the installation root are not copied.
3. The launch planner requires the exact primary package path and, for mission packs, the original base-game package. PAK validation checks `PACK`, directory bounds, entry count, every entry data range and internal filenames (rejecting absolute paths, traversal, drive prefixes and control characters). PK3 validation checks ZIP structure, entry count and rejects absolute, drive-prefixed and parent-traversal paths.
4. Enabled profile mods are staged separately, kept in profile order, and limited to validated `.pak` and `.pk3` archives under the exact private `mods/` directory.
5. The installer copies the full game data into `<session>/fteqw-data/`, creates the FTE manifest, installs support assets by SHA-256 and retains existing loose config/save files. PAK/PK3 files are refreshed; OAgin does not extract user archives.
6. Temporary `game-incoming/` and `mods/` staging directories are removed after launch or after a failed launch. The persistent FTE data tree remains for subsequent runs.

The staging source root can include files from several recognized game folders; only the currently selected game's allowed directories are copied. The base/expansion relationship is validated at launch, not inferred from a filename alone.

## Native build and verification

Prerequisites: JDK 17, Android SDK Platform 36, Android Gradle Plugin/Gradle versions declared by the project, and Android NDK r27 or newer. The isolated per-engine workflow pins FTEQW to NDK 28.2.13676358. Build output is restricted to ARM64 and Android API 29.

```bash
# Import upstream Android Activity/resources from the retained archive.
./scripts/import_fteqw_runtime.sh

# Build libftedroid.so with CMake / NDK. PK3 support requires usable NDK zlib.
ANDROID_NDK_HOME=/path/to/android-ndk-28.2.13676358 ./scripts/build_fteqw_native.sh

# Unit tests and APK assembly.
./gradlew :app:testDebugUnitTest
./gradlew assembleDebug

# Compare the APK to verified source inventory and check ZIP alignment.
ANDROID_SDK_ROOT=/path/to/Android/Sdk ./scripts/verify_fteqw_apk.sh app/build/outputs/apk/debug/app-debug.apk
```

The native build script removes stale output and clears old success markers before configure/build. It enables the CMake `ftedroid` module, requests 16 KB max/common page sizes for both shared and module linkers, and refuses to continue if zlib is not found. The verifier requires ELF64, little-endian, AArch64, all `PT_LOAD` segments at least `0x4000` aligned, and a closed set of Android system `DT_NEEDED` dependencies. It also compares the retained upstream archive hash and every bundled engine support asset hash before setting `nativeBuildCompleted=true`. It must write both `nativeLibrariesPackaged=["libftedroid.so"]` and `nativeLibrarySha256.libftedroid.so`; the Core Store installer rejects a missing SHA-256 map even when the library name is present. The no-rebuild repair procedure for the existing Core is documented in [FTEQW Core provenance fix](FTEQW_CORE_PROVENANCE_FIX.md).

Any verifier failure, including a Python parsing or provenance failure, clears native build, ABI, 16 KB and native inventory markers. APK ZIP alignment is then checked independently with `zipalign -c -P 16 4`.

## Isolated Activity diagnostics

The FTEQW Activity runs in the separate `:fteqw` Android process, so its Java/JNI startup failures are not written by the main process automatically. `FteqwDiagnostics` bridges Activity events into the app-owned `OAginLogger` through reflection; the runtime module remains independent of the app module at compile time. The bridge always keeps a Logcat fallback under `FTEDroid`.

The Activity records process creation, launch Intent/game ID, the extracted APK native-library path and presence, `System.loadLibrary` start/completion, native `startup()` begin/result, native-ready state, surface create/change/destroy and pause/resume/destroy lifecycle. Startup exceptions, JNI linkage errors and native error callbacks are appended to `OAgin/Logs/oagin.log` (or its app-private fallback). This lets the next supplied OAgin log identify whether launch stops before the Activity, at library loading, during native initialization, or after surface creation. Native fatal signals can still require Android Logcat because a killed process cannot flush a Java-side file log.

The target-device log uploaded on 2026-12-19 shows Core build `50481472964` installed successfully, followed by FTEQW Activity hand-offs. The installed app reports `0.5.78-debug`; it predates the `0.5.79` Quake Enhanced profile and the new FTEQW file-log bridge. The 0.5.79 package workflow is therefore required before the new diagnostics can be used on-device. No native engine rebuild is required.

## 0.5.80 — prevent touch-control JNI calls before FTEQW native startup

The 2026-12-19 HONOR CRT-NX1 / Android 15 log identifies the exact crash: `FTENativeActivity.onCreate()` calls `touchControls.setGameplayMode(false)` before `System.loadLibrary("ftedroid")`. The control view's reset path invokes `InputSink.movement(0, 0)`, which called the native `axis(int,int,float)` method before JNI registration. Android throws `UnsatisfiedLinkError: No implementation found`, terminating the isolated `:fteqw` process and returning the user to OAgin.

OAgin 0.5.80 guards all touch key/mouse/movement sinks and Activity key/pointer dispatch until `nativeStarted && !nativeShutdown`. Surface lifecycle calls already had the same startup guard. This is an APK-owned Java lifecycle fix; the existing verified `libftedroid.so` remains unchanged and is not rebuilt.

The same uploaded log shows that the user's saved profile still selected `gameId=quake1`, staging `id1/pak0.pak` without `QuakeEX.kpf`. The launcher now upgrades that legacy profile to `quake1-enhanced` only when the scan actually detects the KEX rerelease layout or its matching KPF. It then requires and stages the KPF; classic Quake remains unchanged when no rerelease indicator exists.

Regression coverage checks both the pre-JNI HUD reset guard and conditional profile upgrade. A physical-device retest with OAgin 0.5.80 is still required; do not mark Quake Enhanced playable until native startup and rendering pass.

## 0.5.81 — enforce landscape game surface and trace viewport geometry

The 2026-12-19 device screenshot shows the game canvas rotated 90 degrees inside the landscape Android display. The uploaded log confirms FTEQW reaches `started=true` / `OAGIN_FTEQW_NATIVE_READY` and reports a 2388 × 1080 Surface; the failure is no longer the pre-JNI native-axis crash seen in an earlier 0.5.80 attempt.

The upstream FTE Android CVar `sys_orientation` can request portrait/reverse-portrait through `FTENativeActivity.updateOrientation()`. Older archived config values can therefore override the expected game orientation. OAgin 0.5.81 fixes the app to Android `SCREEN_ORIENTATION_LANDSCAPE` in the Activity manifest and in the native orientation callback, and sets `sys_orientation "landscape"` in the packaged `fte.cfg`. The Activity logs the requested native orientation and enforced orientation; surface-change records include actual frame size, display rotation and Android configuration orientation.

The imported data in the supplied launch log is still the classic `Quake/` tree: `gameId=quake1`, 11 staged files and no root-level `QuakeEX.kpf`. This is not sufficient proof that the KEX Enhanced rerelease data was selected. Quake Enhanced must be re-imported with the complete original rerelease tree, including `rerelease/id1/pak0.pak` and its matching basedir-level `QuakeEX.kpf`. The prior FTEQW ARM64 build #49090407738 is reused; no native FTEQW rebuild is selected for the orientation correction.

### 0.5.81 follow-up — keep the landscape config and its provenance in sync

The package verifier caught that the OAgin-owned `sys_orientation "landscape"` line changed `fte/fte.cfg` without refreshing `engineAssetSha256` in `oagin-fteqw-runtime.json`. The app APK assembled successfully, but the FTEQW APK provenance gate correctly rejected the stale digest.

The importer now reapplies the OAgin landscape directive immediately after copying the retained upstream `fte.cfg`, before it computes the ten support-asset hashes and writes the runtime manifest. This keeps future source re-imports from silently restoring an upstream portrait setting. A regression test compares the checked-in config's actual SHA-256 with the manifest and checks that the importer applies the override before manifest generation.

The native FTEQW artifact remains build `49090407738`; this is an app/config provenance correction and does not compile FTEQW or any other engine.

### Package-only native artifact restore — preserve current asset provenance

The immutable FTEQW Core Release contains the native `libftedroid.so` and the manifest captured when that Core was built. The combined APK workflow restores this native payload after checking the source tree. Copying that historical manifest wholesale also replaced app-owned support-asset hashes such as the current `fte/fte.cfg` landscape directive, which caused the APK verifier to reject an otherwise successfully assembled package.

The package workflow now saves the source-controlled `oagin-fteqw-runtime.json` before restoring engine artifacts. After the Core payload and its manifest are restored, `scripts/merge_fteqw_runtime_provenance.py` merges only the current source metadata fields (`engineAssets`, `engineAssetSha256`, retained source identity and local Activity patch metadata) into the restored manifest. It preserves the Core's independent native build/ABI/16 KB attestation. The original immutable FTEQW Core predates the per-library `nativeLibrarySha256` map, so the merge helper does not require that later-added field; `scripts/attest_arm64_native_hashes.py` computes it from the exact restored `libftedroid.so` bytes after the full 13-engine ELF/dependency/16 KB matrix succeeds. The helper validates every current support asset against its source hash and fails closed if either side is incomplete.

Regression tests cover the merge result and enforce workflow ordering: save source metadata before Core restore, merge after native artifact extraction, and complete the merge before the APK verifier. No FTEQW native compilation is performed; Core build `49090407738` is reused.

## Android 10 smoke test gate

The module minSdk is 29, but this does not prove Android 10 runtime compatibility. The adapter stays launch-blocked on API 29 until a real API-29 device/emulator test confirms:

- The Activity launches without JNI/null-intent failure and can read the private runtime directory.
- Quake or Quake II launches from a complete original game-data directory.
- A Quake I or Quake II mission pack starts only when its base package is present.
- A known-good PAK and PK3 add-on can load; touch and hardware input work.
- Pause/resume, orientation, Back, return to OAgin and persistent save/load behave correctly.

Only after completing these checks, a maintainer may run:

```bash
./scripts/record_fteqw_android10_smoke_test.sh --confirm-after-successful-api29-device-test
```

This command records an explicit confirmation. It does not run the test and must not be used as a substitute for actual device verification.

## Historical OAgin 0.5.4 source-only delivery status

The Java adapter, FTEQW Android module, source archive, upstream license, engine support assets, import/build scripts, launch planner, profile data installer and verification gates are present. The current source package intentionally has no `libftedroid.so`; the native build and Android/Gradle packaging could not be run in the available workspace. The provenance manifest correctly retains `nativeBuildCompleted=false`, `native16kAligned=false` and `androidApi29Verified=false`. No APK or successful gameplay/device test is claimed. The engine is integrated at the source/adapter layer but is not yet launchable from this delivered source archive.


## 0.5.82 — wait for the real landscape Surface before native/EGL startup

The 2026-12-19 HONOR CRT-NX1 log shows that the Activity asks Android for landscape, but Activity creation and display rotation do not complete synchronously. FTEQW native startup() previously ran in onCreate() before the first Surface callback: the callbacks then reported 1080x1755 / configuration 1, 1080x2388 / configuration 1, and finally 2388x1080 / configuration 2. The screenshot still showed the game canvas rotated.

The Activity now validates its private runtime path during onCreate() but does not load libftedroid.so or call native startup() there. Both surfaceChanged() and onResume() route through maybeStartNativeOnLandscapeSurface(). Native startup requires a valid Surface, width greater than height, and Configuration.ORIENTATION_LANDSCAPE. Once those conditions are met, the Activity loads FTEQW, starts the engine and attaches that same landscape Surface. Later surface/lifecycle changes retain the existing pause/detach/re-attach behavior. This prevents a transient portrait EGL setup.

The upstream Activity hardener generates the same deferred-start contract, so a later import cannot restore eager initialization. The existing per-launch gl_screenangle 0 override and sys_orientation landscape config remain in place as separate safeguards. Verified Core #49090407738 is reused; no FTEQW native rebuild is required.

## 0.5.86 — force the FTEQW 2D renderer orientation after game config

The 2026-12-20 HONOR CRT-NX1 / Android 15 device screenshot shows the Quake menu/text rotated by 90 degrees inside the expected landscape app display. The matching OAgin 0.5.85 log confirms that this is not an Android Activity or EGL Surface orientation failure:

- FTEQW receives a valid 2388 × 1080 Surface and Android reports configuration orientation 2 (landscape).
- `SCREEN_ORIENTATION_LANDSCAPE` is Android's numeric orientation value 0; therefore `requestedOrientation=0` and `enforcedOrientation=0` are the expected locked-landscape values, not an unspecified orientation.
- FTEQW reports `started=true` and `OAGIN_FTEQW_NATIVE_READY`.
- The screenshot's 2D menu/HUD is sideways even though the Activity and Surface are landscape.

The [upstream FTEQW manifest documentation](https://github.com/fte-team/fteqw/blob/master/fteqw_readme.txt) explicitly defines `-` commands as running before the game config and `+` commands as running afterwards. In the upstream [OpenGL 2D renderer](https://github.com/fte-team/fteqw/blob/master/engine/gl/gl_draw.c), `GL_Set2D()` reads `gl_screenangle` and uses it to rotate the 2D projection. OAgin already emitted `-set gl_screenangle 0` in the generated `default.fmf`, but FTE manifest command prefixes are phase-sensitive: `-set` is evaluated before the saved game configuration is loaded. A retained `config.cfg` can therefore restore an old `gl_screenangle 90` after OAgin's early override, which explains why the earlier landscape and Surface fixes did not correct the menu.

OAgin 0.5.86 changed the generated manifest to retain `-set vid_fullscreen 1` and append these post-config directives:

```text
+set gl_screenangle 0
+set sys_orientation landscape
```

That change was necessary but not sufficient. The Android FTEQW source parser stored these lines in `defaultoverrides`, while `FS_ChangeGame()` forwarded only `defaultexec` to `CL_ExecInitialConfigs()`. The post-config list was therefore never executed. The 0.5.87 correction is documented below and includes the required FTEQW native Core rebuild.

**Enhanced-data identification note:** the supplied 2026-12-20 log records `gameId=quake1`, `autoEnhanced=false`, primary file `id1/pak0.pak` and no basedir support files. That launch is routed through the classic Quake profile; it does not prove that the KEX/Quake Enhanced data layout was selected. For a Quake Enhanced retest, import the complete rerelease layout containing `rerelease/id1/pak0.pak` and its matching `rerelease/QuakeEX.kpf`. OAgin should then report `gameId=quake1-enhanced` and stage the KPF as the FTE basedir support file.


## 0.5.87 — execute FTE manifest post-config overrides

The 2026-12-20 and 2026-12-21 HONOR CRT-NX1 device logs confirm that FTEQW starts successfully on the final 2388 × 1080 landscape Surface. Android reports the expected landscape configuration and the Activity locks the orientation correctly, but the Quake 2D menu remains rotated. The Java-side log does not include the native renderer CVar values, so it cannot independently prove which angle the renderer applied.

Source inspection identified the missing FTE manifest phase. The manifest parser stores commands intended for the post-config phase in `ftemanifest_t::defaultoverrides`. The old Android startup path called `CL_ExecInitialConfigs(man->defaultexec, ...)`, which loads and executes the game's `quake.rc`, `default.cfg`, `config.cfg` and `autoexec.cfg`, but it never executed `defaultoverrides`. It also retained the leading `+` in the stored command token, although the manifest serializer adds the phase marker when writing the manifest back out.

The OAgin FTEQW source patch now:
- removes one leading `+` from the command name when storing a post-config override, keeping the in-memory command executable and allowing the serializer to add the marker exactly once;
- queues and executes `defaultoverrides` immediately after `CL_ExecInitialConfigs()` has drained the game configuration commands;
- prints the effective `gl_screenangle` and `sys_orientation` values to the native diagnostic output.

The existing launch manifest continues to request `gl_screenangle 0` and `sys_orientation landscape`. Those settings now run after any retained Quake configuration, which is the intended FTE manifest behavior. The Android Activity landscape lock and the stable-landscape-Surface startup gate remain unchanged.

This is a native FTEQW source correction. Only the FTEQW ARM64 Core is rebuilt, using the workflow's pinned Android NDK 28.2.13676358. All other engine Core artifacts are reused unchanged. The new Core still needs to pass ELF/AArch64/16 KB/provenance verification, then a 0.5.87 APK package and a physical-device retest are required. The expected native diagnostic marker is `OAgin FTE post-config overrides: gl_screenangle=0 sys_orientation=landscape`.


## 2026-12-21 — first 0.5.87 regression gate failure and repair

The first dedicated FTEQW build attempt is [workflow #50751350018](https://github.com/Lacee5210/OAgin/actions/runs/50751350018), build job [156609054914](https://github.com/Lacee5210/OAgin/actions/runs/50751350018/job/156609054914). Checkout, Git LFS materialization, builder inspection, JDK setup and Python/CMake environment preparation all succeeded. The job stopped at the clean-source Python regression gate before the NDK-install or native-compilation steps.

The runner executed 536 tests (2 skipped) and reported five failures:
- two legacy FTEQW source-patcher tests did not create the newly required engine/common/fs.c fixture; the fail-closed test therefore saw a missing-file error instead of its intended unknown-source-anchor error;
- three unrelated app-version contract tests still expected the already superseded versionCode 94 / versionName 0.5.86.

The tests have been updated to provide the minimum complete FTEQW source layout, exercise the new post-config parser and command-buffer execution, and expect versionCode 95 / versionName 0.5.87. The native compiler did not run in the failed workflow and no Core artifact was produced by that attempt.

The corrected isolated workflow must now repeat the test gate. Only after it passes may the FTEQW builder run with NDK 28.2.13676358. The other engine artifacts remain untouched. This entry is a CI handoff record, not a claim that the 0.5.87 native Core or APK has been released or that the device orientation is fixed.


## 0.5.87 — FTEQW ARM64 Core built and published

The corrected isolated build [#50754540083](https://github.com/Lacee5210/OAgin/actions/runs/50754540083) completed successfully on the Linux self-hosted runner. Its clean-source regression gate passed 536 Python tests (2 skipped). The FTEQW-only native build linked libftedroid.so, and scripts/verify_fteqw_runtime.sh confirmed ELF64/AArch64, all PT_LOAD segments aligned to at least 16 KB, the closed Android system dependency set, and source/support-asset provenance. The native diagnostic added by this fix records the post-config values of gl_screenangle and sys_orientation.

The separate FTEQW ARM64 Core is published at [oagin-engine-fteqw-50754540083](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50754540083). Its archive is 8,740,081 bytes and the matching SHA-256 sidecar is included. This run compiled only FTEQW; all other engine Core artifacts remain unchanged.

The 0.5.87 APK package workflow is the next gate. It must restore this Core and reuse every other existing verified Core. No physical-device smoke test is claimed yet; after installing 0.5.87, confirm the native log marker OAgin FTE post-config overrides: gl_screenangle=0 sys_orientation=landscape and verify the Quake menu/HUD/world view on the actual device.


## 0.5.88 — run manifest orientation overrides when configs are unchanged

The latest 2026-12-21 device log confirms that both classic Quake (`quake1`) and the Quake I mission pack (`quake1-hipnotic`) reach FTEQW native-ready on a 2388 × 1080 Surface. Android reports landscape configuration and the Activity's locked-landscape constant. This moves the remaining investigation beyond the Java Activity/Surface startup path. The file log does not include FTE's effective renderer CVars, so native output is required to verify the applied angle.

Source review found that the first 0.5.87 correction placed manifest `defaultoverrides` inside FTE's nested `if (reloadconfigs)` block. FTE can process an allowed game-manifest/profile change without reloading user configuration when the config search paths are unchanged. In that case the post-config orientation commands were skipped.

The Android source patch now queues and executes `defaultoverrides` after any pending `fs_loadedcommand`, but outside the nested `reloadconfigs` branch and still inside `allowreloadconfigs`. This ensures the manifest's `+set gl_screenangle 0` and `+set sys_orientation landscape` take effect even when the profile switch does not reload the saved configuration. The patcher and regression tests assert this exact block ordering and remain idempotent/fail-closed.

Only the FTEQW ARM64 Core is selected for recompilation with NDK 28.2.13676358. Other verified engine Cores are reused. The device acceptance requirement remains unchanged: the Quake menu, HUD and in-game view must be confirmed upright on the physical device, and native output must report the expected effective CVar values. See [the dedicated orientation validation record](VALIDATION_FTEQW_ORIENTATION.md).


## 2026-12-21 — native renderer lock for Android landscape (Quake 1 orientation follow-up)

The 0.5.87/0.5.88 manifest post-config changes were not sufficient on the target device. The new 0.5.89 device log still records a correctly sized `2388x1080` landscape Surface and successful `libftedroid.so` startup, while the screenshot shows the game image itself rotated. The problem is therefore in FTEQW's renderer coordinate system, not the Android Activity or EGL Surface.

Source inspection found `gl_screenangle.value` in the OpenGL 2D projection, OpenGL 3D camera matrix, software 2D projection, software 3D camera matrix and console/HUD virtual-resolution calculation. A manifest command alone cannot protect those independent render paths from a retained or later-applied user CVar.

The Android source patch now provides `Oagin_FTE_ScreenAngle()` in `engine/client/r_2d.c`. It returns 0 degrees when compiled with the Android NDK macro `__ANDROID__` and preserves the original CVar on other platforms. Every renderer path listed above now uses this helper; the Android display is landscape-only, so the engine is no longer allowed to rotate its coordinate system independently of the physical Surface. A one-time native diagnostic records that effective policy. The CVar remains available for non-Android builds.

The source patcher remains temporary-tree-only, idempotent and fail-closed. Regression tests assert that every GL/software 2D/3D path and the console/HUD geometry use the shared helper and that no renderer file reads `gl_screenangle.value` directly.

**Build result:** isolated FTEQW-only workflow [#50886566739](https://github.com/Lacee5210/OAgin/actions/runs/50886566739) passed 537 Python tests (2 skipped), compiled only `libftedroid.so` with NDK 28.2.13676358, and passed ELF64/AArch64, Android dependency closure and 16 KB `PT_LOAD` checks. The new Core is [oagin-engine-fteqw-50886566739](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50886566739) (8,738,985 bytes; SHA-256 `d412fd2ed6152996fb64308b16fb08726d655e51c4343bd0fdf3835114c38b26`). The 0.5.90 / versionCode 98 package-only build reuses all other verified engine artifacts unchanged. Device rendering acceptance remains pending until the new APK is installed and Quake 1 is retested. See [FTEQW Android display-rotation validation](VALIDATION_FTEQW_ANDROID_DISPLAY_ROTATION.md).


## 2026-12-29 — corrected NDK platform guard and verified FTEQW Core

The earlier #50886566739 helper used the wrong `ANDROID` preprocessor guard. The corrected patcher now checks `#if defined(__ANDROID__)`, which is the platform macro supplied to Android NDK application builds. This makes the Android landscape renderer ignore a saved non-zero `gl_screenangle` value consistently across OpenGL/software 2D and 3D paths, while desktop builds retain the original CVar.

The corrected FTEQW-only workflow [#52574593677](https://github.com/Lacee5210/OAgin/actions/runs/52574593677) passed the full 658-test source gate (2 skipped), built the ARM64 native Core and published [oagin-engine-fteqw-52574593677](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52574593677). Archive SHA-256: `1e36f508f99babd703a8d696ebdce07214ceb75036bab2d528656f342ee79722`. Only FTEQW was rebuilt. The OAgin 0.5.120 APK package-only build is now selected; all other engine artifacts must remain unchanged. Physical-device rendering acceptance is pending the new APK installation and Quake 1 cold-launch test.



## 2026-12-29 — OAgin 0.5.120 Android landscape renderer release

The incorrect bare `ANDROID` preprocessor guard in the shared effective-screen-angle helper was corrected to `#if defined(__ANDROID__)`. The Android FTEQW renderer now ignores persisted non-zero `gl_screenangle` values and uses zero degrees; desktop builds retain the original CVar behavior. The exact helper is compiled and executed by the source regression test under both platform macro sets.

Only FTEQW ARM64 was rebuilt, in [isolated workflow #52574593677](https://github.com/Lacee5210/OAgin/actions/runs/52574593677). Its native Core is [oagin-engine-fteqw-52574593677](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-52574593677), archive SHA-256 `1e36f508f99babd703a8d696ebdce07214ceb75036bab2d528656f342ee79722`. Stable [OAgin 0.5.120](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.120) / versionCode 128 was assembled package-only in workflow #52575304329. The package restored FTEQW #52574593677 and reused every other verified ARM64 Core unchanged. The clean-source gate passed 658 tests (2 skipped), and the combined fourteen-engine ARM64 library inventory, SHA-256 provenance and 16 KB ELF/APK alignment checks passed.

APK SHA-256: `f34540a8591cf7a5e3d47982676645c8255058f2287af7d17c05ce9ef1125fe1`. Physical-device Quake 1 orientation acceptance remains pending until the 0.5.120 APK is installed and the game is cold-launched on the target phone. Do not equate CI success with device verification.
