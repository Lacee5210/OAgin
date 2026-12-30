## Build #78 — final ARM64 Core and regression result

**Build and publication passed.** The Q2REPRO Android Java host, the Q2REPRO source tests and shared touch-controls tests all passed. The native build compiled the patched `src/client/wheel.c` object and linked the rerelease `game_arm64.so` module and `libq2repro.so`. The native verifier accepted ELF64/AArch64/ET_DYN, SONAME, DT_NEEDED, SDL_main and 16 KB `PT_LOAD` constraints.

- Release: [oagin-engine-q2repro-52737561639](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-52737561639).
- Core archive SHA-256: `81f407ee6be3394830f2d4c47b4ae8956bd1bad6720bc9c97b937b6758e82468`.
- Size: 2,792,541 bytes.
- The release contains the Core archive and SHA-256 sidecar.
- No other Engine Core native builder was selected.

The target-device verification of crouch, weapon wheel open/drag/release, visible circular fallback and absence of the checkerboard remains pending.
## Follow-up — OAgin 0.5.126 controls and build #78 queue status

The app-side controls are prepared for 0.5.126 / versionCode 134: the WHEEL button is profile-gated and sends F8 down/up, while a private `baseq2/oagin-mobile-controls.cfg` reasserts `C → +movedown` and `F8 → +wheel`. The app activity executes it before main menu startup. The exact source now uses Java newline escapes rather than literal backslash-n output.

The isolated Q2REPRO build #76 exposed the pointer identifier expectation and the bind-file newline escape; #77 verified the pointer patch but still failed the escaped newline test. The newline issue was fixed in the source commit that triggered #78.

**Current CI state:** [run #78](https://github.com/Lacee5210/OAgin/actions/runs/52737561639) is queued and has not been assigned a runner. No Q2REPRO native recompilation has started. Do not treat the procedural circle or the touch controls as shipped in an updated Core/APK until #78's native Release and the package-only APK release have succeeded.

The Q2REPRO workflow remains strictly Q2REPRO-ARM64-only; the main APK package workflow remains `engine=package`, with no native Engine Core builds selected.
## Follow-up — restore circular UI instead of hiding missing artwork

The 0.5.126 launcher update provides a dedicated press-and-hold WHEEL touch control bound to Q2REPRO `+wheel`; it also reasserts the C-to-`+movedown` crouch binding on launch. Build #68's previous missing-art fallback hid the wheel background, so the Q2REPRO Core is corrected to draw a procedural concentric circle when `weaponwheel.png` is unavailable and a cross-shaped pointer when `wheelbutton.png` is unavailable. The original artwork remains preferred when valid.

The native fix is Q2REPRO-only and is validated by the isolated ARM64 build. On-device confirmation still must verify that the WHEEL button opens the circular inventory, weapon selection commits on release, and CROUCH works while held and releases cleanly.

## Build #68 — native and release validation result

**Build and publication passed.**

- Actions: [run #68](https://github.com/Lacee5210/OAgin/actions/runs/52731899001) — all steps successful.
- Exact source commit: `261ecabf81460afbcc93f12833c4a7af8a9e4469`.
- Both Python regression suites passed: `test_q2repro_integration.py` and `test_touchcontrols_integration.py`.
- Full Android Java host/app compilation passed, including `:gzdoom-runtime:compileDebugJavaWithJavac`; this confirms the #67 shared touch-HUD API mismatch is corrected.
- Q2REPRO ARM64 client and rerelease game module compiled successfully. The build log explicitly records `src_client_wheel.c.o` compiled and `game_arm64.so` linked.
- Native verifier passed ELF64, AArch64, ET_DYN, 16 KB PT_LOAD, SONAME, DT_NEEDED and exported SDL_main checks.
- Strict USTAR Core package created and uploaded to the [Q2REPRO prerelease](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-52731899001).
- Archive size: 2,792,463 bytes.
- SHA-256: `443ca8e1e762828f4b29c738cd0df6d9b975320f1d4886038a9ed6a60df0410f`.
- All four Core libraries were recorded with individual SHA-256 values in the package manifest.

Native library SHA-256 values:

| Library | SHA-256 |
|---|---|
| `libOQ2SDL3.so` | `6f8ff499d56fb3d96eb7b3b8753a9bf8ae05bf2779b57fd45e54e4a632793b84` |
| `libOQ2Cxx.so` | `436e3afabd6114befcfed1be8277d5d859e109d68fb4d0fd4a872a7c0d627063` |
| `libq2repro.so` | `d29c797075763320444efbbccf3386500af9b83b4bbf1b55e9591228d10b6830` |
| `libOQ2Game.so` | `08f4e54ac32c640bc403db1f32435bbd557769bc7fe42ba5618789bf246b47c7` |

**Scope:** Q2REPRO ARM64 only. No other Engine Core native build and no OAgin APK rebuild.

**Device acceptance remains pending.** Install the published Core, open the weapon wheel and confirm the large magenta/black square is absent while weapon selection remains functional. If it remains, export a fresh `oagin.log` so the new `gfx/weaponwheel.png` / `gfx/wheelbutton.png` warnings can distinguish asset lookup from another rendering path.

# Quake II Enhanced weapon-wheel placeholder rendering — validation record

Date: 2026-12-30
Engine: Q2REPRO / Quake II Enhanced
Source branch: integrate/quake2-enhanced-q2repro
Pinned Q2REPRO source: d9b759715e798cdba37200998607152480231850
Target: standalone Android ARM64 Q2REPRO Engine Core only

## Follow-up — build #67 validation gate and shared touch API compatibility

Build #67 failed before native Q2REPRO compilation. Source checkout, SDK/NDK bootstrap, Q2REPRO Python regression tests and `:q2repro-runtime:compileDebugJavaWithJavac` passed. The full app Java task then exposed that this branch's common `OaginTouchControlsView` lacked two callbacks used by the imported GZDoom SDL Java bridge: `setRelativeMouseModeForActiveView(boolean)` and `setCursorVisibleForActiveView(boolean)`.

The shared HUD now keeps relative mode and cursor visibility independent and derives gameplay HUD visibility from `relativeMouseMode && !cursorVisible`. The legacy `setGameplayModeForActiveView(boolean)` entry point remains available and delegates to relative mode. This resolves the stale branch API mismatch without changing GZDoom native code, Q2REPRO game input or any other engine's native Core.

The next Q2REPRO-only workflow run must pass both `tests/test_q2repro_integration.py` and `tests/test_touchcontrols_integration.py`, followed by the Java compile, Q2REPRO ARM64 native build, native verifier, strict Core packager and Release checksum upload. Build #67 did not produce a Core artifact and must not be installed as a fix.

## User-visible symptom

The user supplied a screenshot showing normal level geometry, weapon model and touch controls, but a large 2×2 magenta/black square at the right side while the weapon inventory/selection UI is active.

The square is approximately 512×512 and centered around three-quarters of the viewport width. That position and size match the Q2REPRO weapon-wheel background draw.

## Source diagnosis

Pinned upstream src/client/wheel.c registers:
- /gfx/weaponwheel.png — weapon-wheel background.
- /gfx/wheelbutton.png — wheel's pointer/button image.

At precache, the original code registered both images and immediately queried their dimensions without checking whether registration succeeded.

Pinned upstream src/refresh/images.c returns R_NOTEXTURE when an image cannot be found or loaded. The renderer's R_NOTEXTURE is a 32×32 magenta/black checkerboard (see src/refresh/texture.c).

The original get_wheel_draw_size() subtracts 74 pixels of transparent padding from the source image size. With the 32-pixel missing-texture placeholder:
- wheel_content_size = 32 - 74 = -42;
- for a 695px HUD height, integer division gives wheel_size_mul = 695 / -42 = -16;
- wheel_draw_size = 32 * -16 = -512.

The draw command then submits negative width and height, which flips the 32×32 placeholder into a roughly 512×512 screen-space checker. Its computed center is hud_width / 2 + hud_width / 4, matching the screenshot's right-side position. This is a direct source-level explanation for the visible artifact.

This establishes that the wheel artwork is unavailable or invalid to the engine at registration time. It does not yet distinguish whether the two source assets are absent from the user's Enhanced PAK, fail to load for another filesystem reason, or contain invalid image data. The new startup warnings will identify the resource on the next device log.

## Implemented correction

The deterministic Android source-preparation script patches the pinned upstream src/client/wheel.c:
1. Check the weapon-wheel image handle before querying dimensions.
2. If the image is missing or its dimensions are 74px or smaller, suppress its background draw, log the exact issue and set a safe 512px logical wheel size.
3. Check the wheel-button image handle and suppress its draw if unavailable or invalid.
4. Calculate wheel geometry from a positive safe size so a missing 32×32 placeholder can never produce a negative scale or oversized screen-space rectangle.
5. Keep weapon icons, selected weapon name, ammo count, wheel input and selection logic intact.

No proprietary artwork is bundled, unpacked or redistributed. The fix is resilient when the game data does not expose the optional wheel artwork. If the device log confirms the rerelease files are missing from the data search path, that separate data-discovery issue can be fixed later using the user's own game files.

## Regression coverage

tests/test_q2repro_integration.py adds a fixture that applies the patch to an upstream-shaped wheel.c and verifies:
- background and button handle guards;
- fallback dimensions;
- positive-size calculation;
- guarded draw calls;
- safe division/multiplication inputs;
- idempotent application on a cached source tree.

## Build isolation

- Build only the Q2REPRO ARM64 Core with the dedicated build-q2repro-core.yml workflow.
- Existing Q2REPRO source/submodule pins remain unchanged.
- OAgin 0.5.125 and its corrected touch-control profile are reused unchanged.
- All other Engine Cores are reused unchanged and are not rebuilt.
- Native device acceptance is pending until the new Core is installed and the weapon wheel is opened on the target device.

## Device acceptance checklist

- [ ] Opening weapon inventory/wheel no longer shows a magenta/black checkerboard.
- [ ] The circular wheel background is shown when its texture is available; if unavailable, the background is omitted cleanly.
- [ ] Weapon icons, names, ammo counts and selection continue to work.
- [ ] The centre wheel-button indicator appears when its texture is available and is omitted cleanly otherwise.
- [ ] Closing the wheel restores the normal gameplay scene.
- [ ] Fresh oagin.log includes no full-screen R_NOTEXTURE wheel draw; if an artwork file is missing, the log reports its exact name.

