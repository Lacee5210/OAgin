# OAgin 0.5.48 — SDL 16:9 viewport / no-stretch correction

Date: 2026-12-13
Android package target: versionName=0.5.48, versionCode=56

## User-visible issue

The user's HONOR/Samsung landscape screenshots show Jedi Outcast, Jedi Academy and OpenArena rendering across the complete approximately 2.21:1 display area. The screenshots are 1536x695 pixels. This makes the game image and menu layout too wide for a conventional 16:9 game viewport.

## Root cause

The OpenJK and ioquake3 SDL Activities attach their SurfaceView at MATCH_PARENT in an unbounded landscape RelativeLayout. SDL forwards the full physical SurfaceView size to its Android video backend, and the native renderer therefore receives the extra-wide aspect ratio. OAgin's touch HUD is also attached to the same full-width layout.

## Implemented correction

- Add shared `OaginViewportGeometry` pure-Java geometry with a 16:9 default. Its contain calculation never exceeds the available bounds and never crops the render area.
- Add `OaginGameViewport`, a full-window black FrameLayout with one centered, exactly measured 16:9 child. The child's own view is the SDL RelativeLayout, so both the native SurfaceView and OAgin touch overlay have identical letterboxed bounds.
- Wrap only the OpenJK and ioquake3 SDLActivity roots with `new OaginGameViewport(this, mLayout)`. This covers Jedi Outcast SP, Jedi Academy SP/MP and OpenArena while leaving other SDL engine profiles unchanged.
- Add `tools/patch_sdl_aspect_viewport.py`, an idempotent and fail-closed clean-import patch.
- Reapply that patch after OpenJK's checksum-pinned SDL Java import and after ioquake3's pinned SDL source preparation.
- Keep the SDL SurfaceView MATCH_PARENT within the centered viewport; SDL native surface dimensions and the renderer's drawable area therefore inherit 16:9 rather than the phone's ultra-wide display ratio.
- Add Java geometry compilation/run coverage and clean-import patcher tests.
- Increment the application to 0.5.48 / versionCode 56.

## Expected geometry

- 1536x695 display area -> 1236x695 centered viewport (approximately 150 px black pillarbox on each side).
- 1920x1080 -> 1920x1080 (no bars).
- 1440x900 -> 1440x810 (top/bottom bars).
- 800x600 -> 800x450 (top/bottom bars).
- 695x1536 -> 695x391 (the helper remains correct if Android is not in landscape).

The UI/HUD is a child of the same SDL RelativeLayout and therefore stays inside the rendered game area; no touch coordinates need a second scale transform.

## Native build policy

This change modifies only the shared Java viewport helper, the OpenJK/ioquake3 SDL Java host wrappers and source-preparation/test/documentation code. It does not modify any C/C++ source, native library, runtime manifest, SONAME or native checksum. The combined APK workflow must restore all eleven previously attested native runtimes. **Do not run any native engine rebuild for this change.**

## Validation status

- [x] Pure-Java viewport geometry harness: ultra-wide 1536x695, 16:9, 16:10, 4:3 and portrait cases, plus invalid-aspect rejection.
- [x] SDL viewport patcher: clean input, repeat/idempotency and fail-closed behavior.
- [x] Full Python regression suite: **325 tests passed, 2 skipped** (workflow [49148484999](https://github.com/Lacee5210/OAgin/actions/runs/49148484999)); Bash syntax checks passed.
- [x] Gradle `:app:testDebugUnitTest` and `:app:assembleDebug` completed successfully (package workflow [49148484969](https://github.com/Lacee5210/OAgin/actions/runs/49148484969)).
- [x] All eleven native runtime inventories and SHA-256 provenance remain unchanged; package selection confirmed 11/11 runtimes.
- [x] APK ELF/AArch64/dependency, native 16 KB PT_LOAD and APK ZIP 16 KB checks passed.
- [x] Versioned GitHub Release published successfully: [OAgin 0.5.48](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.48).
- [ ] Physical-device screenshots confirm undistorted Jedi Outcast SP, Jedi Academy SP/MP and OpenArena rendering; verify the touch HUD remains within the viewport.

## Published APK

- Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.48
- APK: https://github.com/Lacee5210/OAgin/releases/download/v0.5.48/OAgin-v0.5.48-Android-ARM64-debug.apk
- SHA-256 sidecar: https://github.com/Lacee5210/OAgin/releases/download/v0.5.48/OAgin-v0.5.48-Android-ARM64-debug.apk.sha256
- Version: 0.5.48 / versionCode 56.
- APK size: 483,630,997 bytes.
- APK SHA-256 (publisher log and GitHub asset digest): `589e4f538117f1164f972cd378876457312550ff2670e9a1b861bb286394aaaa`.
- Packaging workflow: [49148484969](https://github.com/Lacee5210/OAgin/actions/runs/49148484969), completed successfully.
- No native engine was rebuilt for this Java/UI correction; the packaging workflow restored all eleven existing verified runtime artefacts.

A successful CI build verifies the contain geometry and APK packaging but cannot visually attest the target device. The device smoke test remains pending until the 0.5.48 APK is installed and screenshots are reviewed.
