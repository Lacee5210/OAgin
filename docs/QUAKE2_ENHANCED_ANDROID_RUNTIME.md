## 2026-12-30 — OAgin 0.5.126 and Q2REPRO Core #78 published

The APK-owned touch-control correction and the separate Q2REPRO native wheel fallback are both built and published.

- [OAgin 0.5.126 stable APK](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.126) — versionCode 134, 211,864,389 bytes, SHA-256 `8cc780908101aee8f53701cdefec48560368911135512724d9166802af696e62`.
- [Q2REPRO Core #78](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-52737561639) — ARM64 standalone Core, SHA-256 `81f407ee6be3394830f2d4c47b4ae8956bd1bad6720bc9c97b937b6758e82468`.

The APK package run #1411 passed the 665-test source regression suite (2 skipped), Quake 4 host tests, all fourteen runtime manifest/native hash checks, APK contents checks and 16 KB ZIP/native alignment. It used the `engine=package` selector and rebuilt zero Engine Cores. Q2REPRO native Core #78 was built in its own one-engine workflow; no other engine was recompiled.

On-device acceptance remains open: install both releases, test the Crouch button's press/release behavior and the new WHEEL button's open/drag/select/release behavior, then report any remaining visual or input regression.
## 2026-12-30 — OAgin 0.5.126: crouch and weapon-wheel touch control

The previous device report identified two controls that were not usable: crouch did not activate and the circular weapon inventory was not visible/available from the touch HUD.

The APK-owned correction is:
- `CROUCH` sends Android `KEYCODE_C`; the Q2REPRO profile reasserts the engine binding `bind c +movedown` in an app-private `baseq2/oagin-mobile-controls.cfg`.
- A new profile-gated `WHEEL` HUD button sends `KEYCODE_F8` while pressed and releases it on touch-up; the same config binds `F8` to Q2REPRO's native `+wheel` command.
- The private config is written inside the canonicalized app-private `baseq2` directory and executed after the game directory is configured and before the main menu is opened.
- The Q2REPRO joystick retains `sprintOnFullForward=false` and `sprintKey=0`.

The touch layout change is in the OAgin APK and does not compile any native Core. The native Q2REPRO follow-up separately adds a procedural circular wheel background and pointer when the optional KEX wheel artwork resolves to the 32×32 `R_NOTEXTURE` placeholder; this preserves the wheel icons, ammo and selection logic without shipping proprietary artwork.

Build/device acceptance is pending. The acceptance check must confirm crouch while C is held and release on touch-up; WHEEL while held, visible circular slots, drag-to-select, and weapon commit on release; and no missing-texture checkerboard.

## 2026-12-30 — Quake II Enhanced forward-stick slow/crouch-like movement correction (OAgin 0.5.125)

The user confirmed that the 0.5.124 renderer now displays the Quake II Enhanced level correctly, but pushing the left stick straight forward made the player move slowly in a crouch-like state.

### Root cause in the touch-input path

The shared `OaginTouchControlsView.updateStick()` sends the configured forward key while the stick is pushed upward. It also has a generic auto-sprint feature: once `ny < -0.78`, it additionally presses `config.sprintKey` (left Shift by default) when `sprintOnFullForward` is enabled. The supplied screenshot shows the stick knob at the upper edge, i.e. the exact full-forward region that activates this extra Shift event.

Q2REPRO's pinned upstream `src/client/input.c` initializes `cl_run` to `1`. Its movement code uses `(in_speed.state & 1) ^ cl_run->integer` to decide whether to double movement speed. Consequently, with the default `cl_run=1`, holding the `+speed` key (Shift in the normal Q2 keyboard configuration) switches the movement multiplier from run to normal walking speed. The generic "sprint on full forward" behavior is therefore inverted for Q2REPRO and explains the unexpectedly slow forward motion.

This does not mean the Crouch HUD button was pressed: the configured crouch key is a separate `C` key. The correction removes the extra Shift event from joystick movement and leaves the explicit Crouch button independent. Whether the reported lowered stance is also tied to the user's remaster key binding must be confirmed on-device; the source evidence directly proves the unwanted speed-modifier injection and slow-walk effect.

Upstream source references, pinned revisions:
- [Q2REPRO input speed calculation and cl_run default](https://github.com/Paril/q2repro/blob/d9b759715e798cdba37200998607152480231850/src/client/input.c)
- [Shared OAgin stick mapping](../oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java)

### Android host correction

Only the Q2REPRO profile is changed:
- Keep forward/back/strafe mapped to W/S/A/D.
- Keep the explicit Crouch action mapped to C.
- Set `sprintOnFullForward=false`.
- Set `sprintKey=0` so no automatic Shift key can be injected by this profile.
- Add an Activity log marker stating `autoSprint=false shiftInjection=disabled`.

The shared touch-control component and all other engine profiles retain their existing behavior.

### Build isolation and validation

- App target: OAgin 0.5.125 / versionCode 133.
- Change type: Q2REPRO Android Java host configuration, source tests and documentation.
- Q2REPRO native Core: reuse the existing verified Core unchanged.
- All other Engine Cores: reuse unchanged.
- Native build selector: `engine=package`; no engine compilation is requested.
- Target-device acceptance: pending. Push the stick fully forward and verify that the player runs/moves normally without an unwanted crouch/slow-walk transition; verify that the separate CROUCH button still crouches and releases cleanly.

## 2026-12-30 — package workflow #1386 retry: stale package metadata assertions

The first #1386 attempt stopped during runner checkout because the self-hosted runner temporarily could not connect to GitHub. Retrying only the failed packaging job succeeded through checkout and source preparation, then the clean-source regression suite ran 662 tests: 660 passed, 2 failed and 2 were skipped.

Both failures were stale package-request metadata expectations, not Q2REPRO renderer source failures:
- `test_package_restores_q4_and_bfg_releases_without_running_native_builders` correctly required the manifest's current Quake 4 Core run ID to appear in `package_request`; the new package request omitted it.
- `test_quake4_apk_and_installed_core_native_hashes_are_synchronized_package_only` still expected app version 0.5.123 even though this package targets 0.5.124.

Corrective retry:
- Artifact manifest `package_request` now records OAgin 0.5.124, Quake 4 Core #52516427322 and the Q2REPRO GLES compatibility change.
- The Quake 4 package-only regression now expects 0.5.124.
- Build selector revision advances to 213; the artifact manifest revision advances to 73.
- The package workflow remains `engine=package`. Q2REPRO and every other verified Engine Core are reused unchanged; no native engine builder is selected.

The next workflow must pass the full clean-source regression gate before Android SDK setup, artifact restoration, Gradle/DEX work and APK assembly. This correction does not itself prove the visual renderer issue resolved; the target-device retest remains outstanding.

# Quake II Enhanced Android runtime — Q2REPRO Core

## 2026-12-30 — Android GLES3 shader compatibility for incomplete world rendering

The user supplied three Quake II Enhanced gameplay captures showing repeated fragment-shader compiler messages:

```
S0001: Type Mismatch in arithmetic operation between 'float' and 'int'
Error compiling fragment shader
```

The same captures show the weapon, crosshair, touch HUD and parts of the skybox rendering, while large world surfaces/geometry are black or missing. This is a renderer/shader-path symptom, not a touch-control or game-data import symptom.

### Evidence and likely cause

The Q2REPRO upstream project documents `gl_per_pixel_lighting` as enabled by default, requiring `gl_shaders`, and explicitly labels the feature as work in progress. That makes this experimental shader feature the first targeted compatibility suspect for the GLES3 fragment compiler failure. It is not yet possible to identify the exact GLSL expression from the uploaded files alone.

The supplied `oagin.log` is not a Q2REPRO trace: it records a Quake 4 launch (`engineId=quake4`, `gameId=quake4`). It contains no Q2REPRO renderer/shader diagnostics. Therefore this entry does not attribute the exact compiler line to a specific upstream shader file.

### Android compatibility change — OAgin 0.5.124

The Q2REPRO Android Activity now adds the launch argument:

```
+set gl_per_pixel_lighting 0
```

It is applied before opening the built-in main menu. This disables only the WIP per-pixel-lighting effect on Android. The GLES 3.0 context and normal GLSL shader renderer remain enabled; OAgin does not set `gl_shaders 0`, does not switch to GLES1, and does not change the pinned Q2REPRO Core source or binaries.

A startup diagnostic records the compatibility profile and intended CVar value. A regression test verifies the setting is present, is ordered before the menu command, and does not disable `gl_shaders`.

### Build and verification scope

- Application target: OAgin 0.5.124 / versionCode 132.
- Change type: Android Java/launch configuration and source regressions only.
- Q2REPRO Core: existing separately installed, hash-verified Core reused unchanged.
- All other Engine Cores: reused unchanged.
- Native engine builds: none selected; package mode remains `engine=package`.
- Device acceptance: pending. After installing the new APK, verify the S0001 messages disappear, world walls/floors/doors and map props render, the weapon and sky remain correct while looking/moving, and the touch/menu controls still work.

The compatibility fallback is a targeted first-stage fix for the observed shader failure. If S0001 persists or geometry remains absent, collect a fresh Q2REPRO-specific `oagin.log` plus the native Q2REPRO log and then patch the exact pinned shader expression rather than disabling more renderer features.

Upstream reference: [Q2REPRO README](https://github.com/Paril/q2repro) — documents `gl_per_pixel_lighting` as enabled by default, dependent on `gl_shaders`, and work in progress.


## Device game-data finding — 2026-12-18

The target device uses **Quake II Enhanced / the KEX rerelease**, not the original Quake II retail data layout. The user confirmed that the installed Enhanced game has a single base-game archive:

- The target device currently exposes it as \`Quake II/baseq2/pak0.pak\`.
- Other distributions may keep the same game directory beneath \`rerelease/baseq2/pak0.pak\`.
- Neither layout requires classic \`pak1.pak\` or \`pak2.pak\`.
- OAgin accepts either original source path and copies only that one file unchanged into the app-private normalized layout \`game-incoming/baseq2/pak0.pak\`.
- OAgin never extracts or rewrites the commercial PAK, and never bundles game data inside the Core.

The earlier Yamagi launch plan incorrectly applied the classic Quake II retail three-PAK contract to this Enhanced installation.

## Why the installed Yamagi Core is not the Enhanced engine

The installed \`yamagi\` Core is built from upstream Yamagi Quake II 8.70, based on the classic Quake II 3.21 client. It is not a Quake II Enhanced runtime.

The upstream Yamagi remaster-asset issue records that the Enhanced PAK cannot be launched by the classic Yamagi client: the engine reports a missing classic resource such as \`pics/conchars.pcx\`. The rerelease changes both assets and game code, so simply removing OAgin's \`pak1.pak\` / \`pak2.pak\` preflight checks would only defer the failure into the engine.

References:

- [Yamagi remaster-asset issue](https://github.com/yquake2/yquake2remaster/issues/3)
- [Experimental Yamagi Remaster fork](https://github.com/yquake2/yquake2remaster)
- [Q2REPRO source repository](https://github.com/Paril/q2repro)
- [Quake II rerelease game DLL source](https://github.com/Paril/quake2-rerelease-dll)

## Selected Android port target: Q2REPRO

Q2REPRO is a Q2PRO fork intended as a drop-in replacement for the KEX Quake II rerelease engine, with the goal of full rerelease content and single-player support. The reviewed source is pinned to:

- Q2REPRO: \`d9b759715e798cdba37200998607152480231850\`
- rerelease game submodule: \`e4e233a5f38bd0a7c2c143916723386051241091\`
- q2proto submodule: \`17cdce41baa1032dee9e79cfe2f110a90f7b13e8\`
- SDL3 3.4.14 source archive SHA-256: \`30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb\`

Q2REPRO uses SDL3, not SDL2. Its upstream Meson project requires Meson 1.10.0 or newer. The SDL3 3.4.14 WrapDB Meson backend does not provide an Android subsystem backend, so OAgin builds the exact same pinned SDL3 source through SDL's upstream Android-aware CMake project and exposes the installed \`sdl3.pc\` to Q2REPRO's Meson build.

## Current implementation state — dedicated branch

All Q2REPRO changes are isolated on \`integrate/quake2-enhanced-q2repro\`; they are not yet merged into \`main\`.

Implemented in the branch:

1. \`tools/prepare_q2repro_android.py\` verifies the exact upstream and submodule commits, adds the exported Android \`SDL_main\` entrypoint, pins the Android GLES3 context to ES 3.0, and patches the game loader to accept only the verified absolute path in \`OAGIN_Q2REPRO_GAME_LIBRARY\`.
2. \`scripts/build_q2repro_android_arm64.sh\` builds SDL3 3.4.14 with its Android CMake project, then builds only the Q2REPRO client and rerelease game module with Meson 1.10+ and Android NDK \`28.2.13676358\` / API 29 / \`arm64-v8a\`.
   `tools/build_q2repro_targets.py` verifies that the Android default build graph includes only `q2repro` and `copy_game_dll` at the top level, while excluding `q2reproded` and the classic `game_arm64` module.
3. SDL3's 3.4.14 Android Java bridge is vendored as source under \`q2repro-runtime/src/main/java/com/oagin/q2repro/sdl/\`. Both its Java package and its native JNI prefix use the Q2REPRO-specific namespace \`com.oagin.q2repro.sdl\` / \`com_oagin_q2repro_sdl\`; it does not depend on Quake 4's SDL3 3.4.18 Java sources. The pinned and vendored \`SDLActivity.java\` copies are patched so \`setRelativeMouseEnabled()\` reports changes to \`OaginTouchControlsView.setGameplayModeForActiveView()\`, showing the FPS HUD during gameplay and hiding it in menus. The SDL surface uses explicit match-parent layout parameters so the HUD can overlay the full render area.
4. The Android Java library module \`:q2repro-runtime\` owns the non-exported \`:q2repro\` SDL Activity, touch overlay and fail-closed Core loader.
5. The Core's intended native inventory has four private SONAMEs: \`libOQ2Cxx.so\`, \`libOQ2SDL3.so\`, \`libq2repro.so\` and \`libOQ2Game.so\`. SDL3 and libc++ dependencies are renamed to avoid collisions with other engine processes.
6. The loader verifies the active Core pointer, runtime provenance, exact library inventory, per-library SHA-256, ELF64/AArch64 identity and 16 KB \`PT_LOAD\` alignment before loading the native client. It loads the client before the rerelease game DLL so the latter can resolve engine symbols.
7. The app has a separate \`quake2-enhanced\` game definition and \`q2repro\` adapter. The classic \`quake2\` / Yamagi definition and its original three-PAK validation are unchanged.
8. The Enhanced launch path stages exactly one file, \`game-incoming/baseq2/pak0.pak\`, in a private persistent session. The Activity passes that directory as \`basedir\`, a separate profile directory as \`homedir\`, and explicitly sets \`com_rerelease=1\`.
9. \`tools/verify_q2repro_native.py\` checks the native ARM64/16 KB contract, unique SONAMEs, allowed dependencies, exported \`SDL_main\` and rerelease \`GetGameAPI\`.
10. \`scripts/package_q2repro_core.py\` emits POSIX USTAR only, rejects links/path traversal/PAX entries, reopens and validates the completed archive, records each native library's SHA-256 and includes the Q2REPRO, rerelease-game and SDL3 license notices. It contains no commercial game data.

The focused Python tests cover the source pins, Android hooks, CMake-built SDL3 route, strict USTAR archive, path traversal rejection, Enhanced single-PAK contract and native verifier requirements. The dedicated Actions workflow also compiles the Java host and app classes before the isolated native build. They also verify that the vendored SDL3 Java bridge is byte-identical to the namespaced, pinned SDL3 3.4.14 Java sources, and guard against reintroducing a global `forcefallback` option that would select the incompatible SDL3 WrapDB Meson backend.

**Build and release boundary:** workflow #50365966641 passed the SDK/NDK bootstrap, focused Python regressions and Android Java compilation for both `:q2repro-runtime` and `:app`, but its native setup selected the unsupported SDL3 WrapDB backend because of a global `--wrap-mode=forcefallback`. Workflow #50366902469 confirmed the correction: Meson resolved SDL3 from the pinned Android CMake install, downloaded the pinned fallback dependencies, configured the rerelease-game C++ subproject for `aarch64-linux-android29`, and completed Q2REPRO Meson configuration. Its build then stopped before compilation because Meson/Ninja was invoked with `game_arm64.so`, the custom target output basename, which is not an accepted top-level Ninja target. The same issue was seen in #50368747500. The Android preparation now wraps the unused desktop dedicated server (`q2reproded`) and classic game module (`game_arm64`) in `if host_machine.system() != 'android'`, so neither is declared in Android's Meson target graph. This replaces the earlier `build_by_default=false` approach: isolated run #50369585325 still reported `q2reproded` as `build_by_default=True` during Meson introspection, so the build must enforce target absence instead of trusting that flag. `tools/build_q2repro_targets.py` now requires only the Q2REPRO client and rerelease game-copy target at the top level and rejects either desktop target if it reappears. A regression verifies the Meson patch is idempotent and the rerelease subproject's own `game_arm64` target remains allowed. The corrective source change has not yet been built; no native output, Core Release or device launch is confirmed. Do not publish partial output.

## Build and verification contract

- Target: Android NDK \`28.2.13676358\`, API 29, \`arm64-v8a\`.
- Rendering: OpenGL ES 3.0 / GLES3 only.
- Page alignment: every native library must pass 16 KB \`PT_LOAD\` alignment checks.
- Native libraries: exact four-file inventory listed above; no APK-bundled copy of the Q2REPRO Core libraries.
- Game data: only user-provided \`baseq2/pak0.pak\`; no classic \`pak1.pak\` / \`pak2.pak\` requirement.
- Mods and external downloads: disabled until explicitly verified in the Android rerelease runtime.
- Core package: standalone versioned Release with a SHA-256 sidecar; no personal access token or game data is needed to download the public Core.

## Remaining release gates

- The Q2REPRO ARM64 native build, native ELF verifier and strict USTAR Core packager **passed** in workflow [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361). Its Core archive and SHA-256 sidecar are available as a 30-day Actions artifact.
- The focused Q2REPRO Python regression suite passed all 14 tests, and Gradle compilation passed for both `:q2repro-runtime` and `:app` in the same workflow.
- A separately assembled OAgin APK must still be verified to ensure it does not embed the Q2REPRO Core libraries.
- On the HONOR Android device, test Core installation, isolated process start, title screen, GLES3 rendering, audio, touch input, save/load, suspend/resume and process recreation.
- Only after those tests pass may the Q2REPRO Core be marked playable or published as the latest stable Core.

The current state is a **verified native Core build artifact**, not yet a device-verified game integration. The classic Yamagi Core must remain separate and must not be represented as compatible with Quake II Enhanced.


## Android NDK compile fix — bionic directory entry mode mapping

The first full ARM64 Q2REPRO build reached native compilation and compiled 290+ translation units before Clang stopped in `src/unix/system.c`: Android bionic exposes `DT_*` directory-entry constants but does not provide glibc's `DTTOIF()` macro. The Android preparation now supplies a guarded `DTTOIF` compatibility mapping from `DT_REG`, `DT_DIR`, `DT_LNK`, `DT_FIFO`, `DT_SOCK`, `DT_CHR` and `DT_BLK` to their `S_IF*` mode values. The compatibility is compiled only for Android and only when the platform does not already define `DTTOIF`; other host platforms keep their native definition. The exported `SDL_main` entry point also now has an explicit prototype to remove the `-Wmissing-prototypes` warning. A focused regression checks the mapping and patch idempotence. The failed compile is documented in `BUILD_STATUS.md`; the Q2REPRO-only workflow must be rerun before claiming native build success.


## Android Meson feature-flag compile fix — disabled MVD client

The Q2REPRO-only ARM64 build after the bionic `DTTOIF` fix successfully compiled `src/unix/system.c`, then stopped in pinned upstream `src/server/entities.c:781`. The Android cross-build correctly passes `-Dmvd-client=false`, but upstream Meson only emits `USE_MVD_CLIENT` into generated `config.h` inside the enabled-only branch. `entities.c` also references this flag in a normal C boolean expression (`!USE_MVD_CLIENT`), where an omitted macro is an undeclared identifier rather than a preprocessor value of zero.

The Android source-preparation step now makes the Meson configuration emit `config.set10('USE_MVD_CLIENT', get_option('mvd-client'))` unconditionally, before the optional MVD source-file block. The disabled Android feature is therefore explicitly `0`; MVD client source files remain excluded. This is applied only to the pinned source tree prepared for the isolated Android Core build. A focused regression checks the generated-config rule and patch idempotence.


## Verified ARM64 Core build — workflow #62 (2026-12-18)

The dedicated Q2REPRO workflow [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361) completed successfully for commit `77720ce7a0e35c2cd148cce2c897bc1046b8f626`.

- All workflow steps passed: pinned Android SDK/NDK validation, 14 focused Python regressions, Java compilation for `:q2repro-runtime` and `:app`, the isolated Q2REPRO ARM64 native build, native verification, Core archive packaging and artifact upload.
- Ninja completed all **367/367** build tasks, including the Q2REPRO client and the pinned rerelease game module. The classic desktop server target and classic desktop game module were excluded.
- Target: `arm64-v8a`, Android API 29, NDK `28.2.13676358`, SDL3 3.4.14, GLES3.
- Native verifier result: `passed=true`; all four libraries passed ELF64 / AArch64 / ET_DYN, 16 KB `PT_LOAD` alignment, SONAME, dependency allowlist and exported `SDL_main` checks.
- Exact native library inventory: `libOQ2Cxx.so`, `libOQ2SDL3.so`, `libq2repro.so`, `libOQ2Game.so`.
- Core archive: `OAgin-ARM64-q2repro-50375427361.tar.gz`; size **2,791,880 bytes**; SHA-256 `01b009037a1aa9a8f1b1b652d72592e67ae6c576aa0e47143b722ca0a0a3954a`.
- The archive and checksum sidecar were uploaded as Actions artifact `OAgin-ARM64-q2repro-50375427361`, artifact ID `17261751925` (ZIP size 2,773,455 bytes; 30-day retention).
- The archive contains native runtime binaries and license notices only; proprietary game data is not bundled. The app launch contract continues to require only the user's `baseq2/pak0.pak` file, not classic `pak1.pak` / `pak2.pak`.

This is a successful native build and package verification, **not** evidence of successful gameplay on the target Android device. The Core is not yet a latest stable Core release; device installation, first launch, rendering, audio and input smoke tests remain mandatory.



## Core Store release integration

The Q2REPRO Android adapter and isolated SDL3 Activity are registered in the Q2REPRO-enabled OAgin source branch. The application's existing CORES screen reads public GitHub Releases from `Lacee5210/OAgin`, accepts the numeric `oagin-engine-q2repro-<build>` tag, and downloads the exactly named archive plus SHA-256 sidecar without a GitHub token.

The standalone publisher reuses the already successful native build artifact from workflow [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361); it does not rebuild Q2REPRO or any other engine. Before creating the Core Release it validates the strict USTAR contents, source/submodule/SDL pins, manifest contract, four library hashes, no-commercial-data declaration, and native ARM64/16 KB ELF properties. The release remains a prerelease and is not promoted to GitHub Latest. OAgin's Core Store still sees it as a numeric Core build.

After installation, OAgin should report Q2REPRO ready only when the installed Core's archive/library hashes and manifest pass app-side checks and the Q2REPRO SDL Activity is present. The game launch path stages only the user's original `baseq2/pak0.pak`; classic `pak1.pak` / `pak2.pak` are not requested. Physical-device launch, title screen, GLES3, audio, input, save/load and lifecycle checks remain outstanding.


### Core Store publisher environment correction

The artifact-only publication job must export the same Android SDK root used to find the pinned NDK as both `ANDROID_HOME` and `ANDROID_SDK_ROOT` before invoking Gradle. This is a Java host/app compile dependency only; it does not rebuild the Q2REPRO native engine.


## OAgin 0.5.77 — Quake II Enhanced details-screen PLAY dispatch — 2026-12-18

The target-device screenshot showed the Q2REPRO Core installed and verified and the Enhanced pak0 signature detected, but pressing PLAY on the game-details dialog produced "Direct launch is not implemented for this engine yet." The Core loader and dedicated launch routine were already present. The defect was the central `launchGameFromDetails()` dispatch: it handled the other legacy adapters and the generic Core Host plugin, but omitted `Q2ReproRuntimeAdapter`.

The dispatcher now routes Q2REPRO to `launchQ2ReproProfile(game.id, profileId)`, the same fail-closed staging/launch path already used by the MODS profile button. That path validates the Enhanced profile and installed Core, confirms the indexed source is `baseq2/pak0.pak`, stages only that file into the app-private `game-incoming/baseq2/` directory, then hands off to the isolated `:q2repro` SDL3 Activity. Classic Yamagi and its separate three-PAK profile are unchanged.

A regression test asserts that the game-details PLAY dispatcher contains this Q2REPRO branch before the generic Core Host fallback and that the branch targets the existing single-PAK launcher. App version is bumped to 0.5.77 / versionCode 85. This is an application-only correction: the already published Q2REPRO Core is reused and no native engine is rebuilt. Native gameplay still requires a successful launch test on the target device.

## 2026-12-19 — Q2REPRO built-in main menu startup

The uploaded target-device log confirms that OAgin finds the user's Enhanced `baseq2/pak0.pak`, stages the single 1,709,196,700-byte file into the private profile, and requests the isolated `:q2repro` Activity. The accompanying native startup screen reaches filesystem, GLES and AAudio initialization but remains at the console prompt.

The pinned Q2REPRO UI initializes with `ui_open=0`; its default-menu path therefore does not automatically open the main menu. The upstream UI registers the `pushmenu` command, and its built-in menu script defines the `main` menu. The Android Activity now appends `+pushmenu main` after the startup cvar arguments so the main menu is explicitly opened after client initialization.

The `default.cfg` warnings for unrecognized controller names are separate input-mapping warnings and are not treated as the cause of the console-only startup. They remain a follow-up controller-configuration task.

This is an Android host/application-only correction. It reuses Q2REPRO Core build `50375427361`; no Q2REPRO native library, Yamagi Core, or other engine is rebuilt. The new APK is version 0.5.78 / versionCode 86. Main-menu visibility, starting a single-player game, rendering, sound, touch input and lifecycle behavior still require confirmation on the target device.

Upstream references: [Q2REPRO UI implementation](https://github.com/Paril/q2repro/blob/rerelease-game/src/client/ui/ui.c) and [Q2REPRO built-in menu script](https://github.com/Paril/q2repro/blob/rerelease-game/src/client/ui/q2pro.menu).

## Device test — successful Quake II Enhanced launch confirmed (2026-12-19)

**Result: PASS — launch tested on the target Android device (user-confirmed).**

The user confirmed that Quake II Enhanced now starts successfully through OAgin and the Q2REPRO runtime. This supersedes the earlier console-only startup observation and the prior "device launch outstanding" status. The report was provided on 2026-12-19 after the application-side startup-menu correction and the OAgin 0.5.78 package publication.

Test scope recorded:

- Game/runtime: Quake II Enhanced / KEX rerelease, engine ID `q2repro`.
- Android host: OAgin dedicated Q2REPRO SDL3 Activity and separately installed Q2REPRO Core.
- Game data contract: the user's original `baseq2/pak0.pak` only; no classic `pak1.pak` / `pak2.pak` requirement.
- Observed result: successful game launch on the Android device, as directly reported by the user.
- Evidence provenance: user-confirmed device result; no automated device instrumentation or independent video capture was supplied for this test entry.

**Validation boundary:** this entry certifies successful launch/startup only. It does not claim that every campaign level, GLES rendering quality, audio, touch/gamepad mapping, pause/resume, Activity recreation, save/load or long-session stability has been individually tested. Track those as follow-up tests rather than blocking the launch-tested status.

The Q2REPRO Core's native build and four-library ARM64/16 KB verification remain the previously recorded build [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361); this device test required no native engine rebuild.
