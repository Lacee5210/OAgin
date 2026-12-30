## 2026-12-30 — Q2REPRO ARM64 Core build #78 published successfully

- Actions: [run #78 — success](https://github.com/Lacee5210/OAgin/actions/runs/52737561639).
- Source commit: `0ed833b74787c4b0569c4033119a6103422e416b`.
- Core Release: [oagin-engine-q2repro-52737561639](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-52737561639) (published prerelease).
- Archive: `OAgin-ARM64-q2repro-52737561639.tar.gz`, 2,792,541 bytes.
- Archive SHA-256: `81f407ee6be3394830f2d4c47b4ae8956bd1bad6720bc9c97b937b6758e82468`; checksum sidecar uploaded.
- The build log confirms `src_client_wheel.c.o` compiled and `game_arm64.so` linked.
- All four ARM64 shared objects passed the native verifier (ELF64, AArch64, ET_DYN, SONAME, DT_NEEDED, exported `SDL_main`, 16 KB `PT_LOAD`).
- Q2REPRO and shared touch-controls regression suites passed. Full Android Java host compile passed.
- The build is isolated: only Q2REPRO ARM64 native code compiled; no other Engine Core was rebuilt.

The new Core is not yet device-accepted. Install it alongside OAgin 0.5.126, open the press-and-hold WHEEL button, verify the circular inventory and pointer, choose a weapon and release; separately hold CROUCH and release it. Record a fresh `oagin.log` if either control remains inactive or the fallback UI appears incorrectly.

## 2026-12-30 — OAgin 0.5.126 crouch and weapon-wheel controls; isolated Core build #78

The APK source on `main` is prepared as OAgin 0.5.126 / versionCode 134:
- The shared FPS HUD has an opt-in `WHEEL` control. Q2REPRO maps it to F8; other engines retain the button's hidden default (`weaponWheelKey=0`).
- The Q2REPRO Activity writes `oagin-mobile-controls.cfg` under the private user's `baseq2` directory. The file contains `bind c +movedown` and `bind F8 +wheel`, and the Activity executes it before opening the main menu.
- Config paths are canonicalized and kept within the private `baseq2` directory; symlink paths are rejected.
- The forward stick still does not inject Shift.

The matching isolated Q2REPRO Core branch contains the procedural circular wheel background/pointer fallback for missing KEX artwork. The renderer uses the existing `R_DrawFill32(int x, int y, int w, int h, color_t color)` primitive; the pinned upstream interface and implementation were verified. The fallback is drawn only when the original wheel art resolves to the 32×32 `R_NOTEXTURE` placeholder; real art is still used when present.

### Regression/build history

- #76 failed two source tests: wheel pointer identifier mismatch and the mobile bind config was emitted with literal backslash-n text.
- The wheel fallback patcher was aligned with its pointer regression.
- #77 passed the wheel asset/fallback regression and isolated the remaining newline escaping error.
- The Q2REPRO Activity config strings were corrected to Java newline escapes; the exact Java source now writes three separate config lines.
- #78 was created from the corrected Q2REPRO source commit and currently remains **queued without a runner assignment**. It has not yet started SDK/bootstrap, tests, Java compile or native ARM64 compilation.

Run: [Q2REPRO Core build #78](https://github.com/Lacee5210/OAgin/actions/runs/52737561639).

The Q2REPRO-only build must pass both `tests/test_q2repro_integration.py` and `tests/test_touchcontrols_integration.py`, followed by full Java host compilation, the Q2REPRO ARM64 native build, ELF/16 KB verification, strict Core packaging and SHA-256 Release publication. No other Engine Core is selected.

The independent OAgin 0.5.126 APK package selector is `engine=package` and must run only after the Q2REPRO Core artifact is published, so the Core Store and app release can be tested together. It reuses already verified Core artifacts and does not compile another engine.

### Physical-device acceptance still pending

After installing OAgin 0.5.126 and the new Q2REPRO Core:
- Hold CROUCH: player ducks; release: player stands.
- Hold WHEEL: circular inventory appears.
- Move the pointer while held; selected weapon highlights.
- Release WHEEL: weapon is equipped and wheel closes.
- Verify no magenta/black checkerboard; verify normal game scene and touch controls.
## 2026-12-30 — follow-up: restore visible circular weapon wheel when KEX art is absent

The user reported that the latest Core removed the magenta checkerboard but also removed the circular weapon inventory background. This was an over-aggressive visual fallback in build #68: it skipped the wheel background entirely whenever the optional KEX `weaponwheel.png` asset was unavailable.

The Android patch now supplies a procedural circular plate using Q2REPRO's existing `R_DrawFill32` renderer primitive: a light rim, dark outer ring and inset centre, with opacity following the native wheel animation. The weapon-slot icons, selection, names and ammo remain on the original code path. If `wheelbutton.png` is missing, a small cross pointer is drawn at the live wheel-selection position. The original KEX artwork is still used whenever it loads correctly; no commercial artwork is embedded or redistributed.

The separate touch-side weapon-wheel opener and crouch binding are provided by the OAgin 0.5.126 main-branch APK update. The native fallback is built only into the Q2REPRO ARM64 Core.

## 2026-12-30 — Q2REPRO weapon-wheel Core build #68 published

The isolated ARM64 build completed successfully after the shared touch-HUD API compatibility correction.

- GitHub Actions run: [#68 — success](https://github.com/Lacee5210/OAgin/actions/runs/52731899001).
- Core Release: [oagin-engine-q2repro-52731899001](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-52731899001) (published, prerelease).
- Archive: `OAgin-ARM64-q2repro-52731899001.tar.gz`, 2,792,463 bytes.
- Archive SHA-256: `443ca8e1e762828f4b29c738cd0df6d9b975320f1d4886038a9ed6a60df0410f`.
- SHA-256 sidecar uploaded; publisher validated the archive and sidecar pair before publication.
- Native source: Q2REPRO `d9b759715e798cdba37200998607152480231850`; rerelease game `e4e233a5f38bd0a7c2c143916723386051241091`; SDL3 3.4.14; Android NDK 28.2.13676358 / API 29 / ARM64.
- Verified native inventory: `libOQ2SDL3.so`, `libOQ2Cxx.so`, `libq2repro.so`, `libOQ2Game.so`.
- All four libraries passed ELF64/AArch64/ET_DYN, SONAME, DT_NEEDED, exported `SDL_main`, and 16 KB `PT_LOAD` checks.
- The build log confirms the patched `src/client/wheel.c` compiled and the rerelease `game_arm64.so` linked.
- Both Q2REPRO source regressions and the shared touch-controls integration suite passed. The full Android Java host/app compile also passed.
- Only Q2REPRO ARM64 native code was rebuilt. No other Engine Core and no OAgin APK was rebuilt.

The source-level missing-texture fallback is now in a published Core, but the original visual symptom is not yet device-accepted. Install this Q2REPRO Core through OAgin's Core Store, reopen Quake II Enhanced, and open the weapon inventory/wheel. Record a fresh `oagin.log` if the checkerboard remains; the new startup warnings name a missing or invalid wheel asset. Until that device retest, `androidDeviceSmokeTested` remains false.

## 2026-12-30 — #67 Java validation failure: shared SDL gameplay/cursor API compatibility

Q2REPRO run #67 completed the exact-source checkout, Android SDK/NDK validation, Python source regressions and `:q2repro-runtime:compileDebugJavaWithJavac`. It then failed during the app's transitive Java compilation at `:gzdoom-runtime:compileDebugJavaWithJavac`; the Q2REPRO native build was skipped.

The compiler found that the imported GZDoom SDL bridge called `OaginTouchControlsView.setRelativeMouseModeForActiveView(boolean)` and `setCursorVisibleForActiveView(boolean)`, while this integration branch's older shared HUD exposed only `setGameplayModeForActiveView(boolean)`. This was a Java API compatibility failure, not a Q2REPRO native compiler or weapon-wheel patch failure.

The shared HUD now tracks relative mouse mode and cursor visibility as independent state. It displays the gameplay HUD only when relative mode is enabled and the engine cursor is hidden. Existing engine calls to `setGameplayMode()` and `setGameplayModeForActiveView()` remain source-compatible; the latter delegates to the relative-mode callback. This preserves engines that report explicit gameplay state and supports SDL bridges that report cursor transitions independently.

A targeted source regression checks both new callbacks, the combined state predicate and the backwards-compatible entrypoint. The Q2REPRO-only ARM64 retry is superseded by successful build #68: the shared touch-controls regression, full Android Java compile, Q2REPRO native build, native verifier and Core publication all passed. Device weapon-wheel acceptance remains pending.

## 2026-12-30 — self-hosted Q2REPRO workflow network hardening

The isolated Q2REPRO build workflow no longer downloads actions/checkout or actions/upload-artifact from codeload.github.com. The self-hosted runner checks out the exact GITHUB_SHA directly through authenticated Git transport and publishes the checksum-verified standalone Core archive and SHA-256 sidecar through the existing GitHub REST Release publisher. The publisher now assigns application/gzip to .tar.gz assets.

The checkout intentionally does not run git clean: Q2REPRO's pinned source, SDL3 source archive, Meson cache and native build cache under .cache/.build are preserved. The workflow still selects only Q2REPRO ARM64; it does not compile another Engine Core. The legacy manual artifact-transfer workflow remains available separately.

## 2026-12-30 — weapon-wheel magenta/black placeholder protection

The screenshot's roughly 512×512 checkerboard exactly matches the pinned Q2REPRO wheel path when /gfx/weaponwheel.png cannot be registered: R_NOTEXTURE is 32×32, while the wheel sizing subtracts 74 pixels of transparent padding, yielding a negative scale and a flipped full-size draw. The wheel is centered at three-quarters HUD width, matching the right-side location in the screenshot.

OAgin now patches the pinned Q2REPRO src/client/wheel.c during its dedicated Android source preparation. It checks both wheel image handles, logs missing/invalid assets, skips their draw calls, and uses a safe 512px logical wheel size to protect the weapon-slot layout. Weapon icons, selection, names, ammo and touch controls remain enabled. No commercial artwork is copied into OAgin.

The focused source regression covers missing-image handling, safe geometry, draw guards and idempotence. The new source is built only by the Q2REPRO ARM64 workflow; all other Engine Cores and the OAgin 0.5.125 APK are reused. Physical-device validation remains pending.

See [the full weapon-wheel validation record](VALIDATION_QUAKE2_ENHANCED_WEAPON_WHEEL_2026-12-30.md).

## 2026-12-30 — weapon-wheel magenta/black placeholder protection

The user supplied a gameplay screenshot with a large 2×2 magenta/black square on the right side while the weapon inventory/selection UI is active. The world geometry, weapon model and touch controls otherwise render normally.

### Source-level diagnosis

The pinned Q2REPRO renderer uses the following rerelease UI resources in `src/client/wheel.c`:
- `/gfx/weaponwheel.png` — weapon-wheel background.
- `/gfx/wheelbutton.png` — wheel's pointer/button image.

At precache, the original code registered both images and immediately queried their dimensions without checking whether registration succeeded. In Q2REPRO's image loader, a failed `R_RegisterPic` resolves to the 32×32 `R_NOTEXTURE` magenta/black checker. The original `get_wheel_draw_size()` subtracts 74 pixels of transparent padding from the image width. With the 32px missing-image placeholder this produces a negative content size; the subsequent integer scale calculation can turn it into a roughly 512px draw rectangle. This matches the location, colors and size of the user's screenshot. The weapon wheel is placed at three-quarters of the HUD width, which also matches the observed right-side location.

This identifies the rendering failure mechanism. It does not yet prove whether the two source assets are absent from the user's Enhanced PAK, fail to load for another filesystem reason, or contain invalid image data. The new startup warnings will identify the missing resource on the next device log.

### Q2REPRO-only native correction

The Android source preparer now patches the pinned upstream `src/client/wheel.c`:
- Check the weapon-wheel image handle before reading dimensions.
- If the image is missing or has invalid dimensions, suppress the background draw, set a safe 512px logical wheel size, and emit a specific warning.
- Check the wheel-button image handle and suppress its draw if unavailable.
- Use the safe wheel size throughout the scale calculation so a 32px placeholder can never generate a negative scale or giant checkerboard.
- Keep the weapon icons, names, ammo counts, wheel input and selection logic intact.

The fallback does not bundle or extract any commercial game artwork. It avoids rendering the engine's missing-texture placeholder while retaining the functional wheel contents. If the device log confirms the rerelease files are missing from the data search path, that asset discovery/staging problem can be addressed separately without redistributing proprietary files.

### Build isolation and validation

- Target: Q2REPRO ARM64 Core only.
- Pinned Q2REPRO source and rerelease game submodule remain unchanged.
- The fix is applied deterministically by `tools/prepare_q2repro_android.py` during the existing Q2REPRO-only build.
- Other Engine Cores and the OAgin 0.5.125 app are not rebuilt.
- Focused regression covers missing/invalid asset guards, safe sizing, both draw guards and patch idempotence.
- Physical-device acceptance remains pending until the new standalone Q2REPRO Core is installed and the weapon wheel is opened again.

# Quake II Enhanced Android runtime — Q2REPRO Core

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
