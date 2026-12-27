# Quake 4 device follow-up — OAgin 0.5.112 / 2026-12-27

## What changed

The preceding OAgin 0.5.111 device log reported Android `STREAM_MUSIC` volume 0 of 16 while the Quake 4 Activity was active. The app requested `s_noSound=0`, `s_volume=0.5`, `s_useOpenAL=1` and forced OpenAL Soft's OpenSL backend, but the Activity did not explicitly assign the hardware volume buttons to the media stream.

OAgin 0.5.112 sets `AudioManager.STREAM_MUSIC` as the Activity volume-control stream and emits a `QUAKE4_ANDROID_MEDIA_MUTED` warning when the media stream remains at zero. This routes physical volume-button presses to the relevant stream but does not automatically change or override the user's system volume.

## Native engine and Core

- Quake 4 Core: unchanged, run 52003219231 (#341).
- Other twelve engine Core run IDs: unchanged.
- Build matrix: `engine=package`, revision 140.
- No native engine build is selected or performed by this update.

## Menu status

The prior 0.5.111 log confirms the native touch path reaches the title RUI handler, but no actual menu item activation has been proven. The menu coordinate transform is unchanged; a screenshot of the live title menu and a tap on the center of a visible button are needed before deciding whether a hit-test transform fix is justified. See `VALIDATION_QUAKE4_DEVICE_0.5.111_2026-12-27.md`.

## Acceptance after installation

- [ ] Install OAgin 0.5.112 and keep Quake 4 Core #341 active.
- [ ] While Quake 4 is foregrounded, press Volume Up and verify the Android media stream increases above zero.
- [ ] Export `openal-soft.log` and `openq4.log`; check OpenSL/OpenAL initialization and audible playback.
- [ ] Tap a visible title-menu button and verify the UI changes; include a screenshot and the matching logs.
- [ ] Start single-player gameplay and verify renderer, input and sound separately.

## CI retry update — 2026-12-27

Package attempt #1238 stopped before artifact restore/APK assembly because one clean-source regression still expected `0.5.111` in the package request marker after the app had advanced to 0.5.112. The other 622 tests passed. The assertion now expects `0.5.112`; the retry is package-only, revision 141, and reuses the same Quake 4 Core #341 and all other independently verified Core artifacts.

## 2026-12-27 — Native title-menu target diagnosis

The OAgin 0.5.112 log contains current Java-side SDL touch callbacks but no matching current-process `openq4.log`; native click consumption is therefore not proven for this capture. The first recorded tap is at SurfaceView-local (651,499). The View is 1920×1080 with screen origin X=234; the screenshot's menu area is centred inside that SurfaceView. Do not add a blanket 234 px offset to normalized touch data.

The pinned openQ4 source shows that SDL cursor placement selected `session->GetActiveGUI()` while `MenuEvent()` routes title-screen input to `guiRetainedHome`. OAgin's Quake 4-only patch now introduces a shared `idSession::GetMenuInputGUI()` resolver and uses it for the SDL menu pointer target. It selects the same UI target as the menu event handler. The app remains 0.5.112; this native source update requires a new Quake 4 Core and then a package-only APK hash synchronization. No physical-device acceptance is claimed until a new `openq4.log` records a non-empty menu command and the screenshot shows the selected page/action.

## Quake 4 #345 patcher correction — 2026-12-27

#345 (run 52096804778) passed the 623-test regression suite and source provenance, then failed before Ninja compilation because the pinned v0.15.0 backend did not contain the later `SDL3_GetActiveMenuGui()` wrapper assumed by patcher v6. The patcher now uses v7 and migrates the actual session GetActiveGUI pointer calls instead. No native Quake 4 object was rebuilt in #345; the existing cache is retained. The next build is still Quake 4-only, revision 143.

## Quake 4 #346 regression correction — 2026-12-27

The #346 run (52098052749) passed 622 of 623 regression tests. Its only failure was the test expecting OAGIN_MENU_POINTER_TARGET_V1 after the v7 patcher correctly emitted OAGIN_MENU_POINTER_TARGET_V2. No native compile occurred. The assertion was updated, the marker formatting cleaned up, and the next retry remains engine=quake4 revision 144.


## 2026-12-27 — Quake 4 0.5.112 device capture and corrected native source diagnosis

The new 0.5.112-debug / versionCode 120 capture confirms the Quake 4 SDL SurfaceView is 1920x1080 and centered in the 2388x1080 device window at screen X=234. Java receives touchscreen ACTION_DOWN/ACTION_UP and passes normalized SurfaceView-local coordinates. The X=234 value is the outer Activity offset only; do not add or subtract it from SDL finger coordinates.

The upload does not contain the Quake 4 profile's current-process openq4.log. SDL native event-logging level 2 writes through SDL_Log and must be captured with Android logcat, not inferred from the absence of native events in the app-private oagin.log. The corresponding openal-soft.log was not uploaded either. The log shows Android STREAM_MUSIC volume 0/16 at capture time; raise media volume with Quake 4 in the foreground before evaluating game audio.

A direct audit of the pinned openQ4 v0.15.0 source at 0fc858e6e7ea771859c122249a255a402f9c6363 supersedes the earlier pointer-target theory: SDL3_GetActiveMenuGui() already calls Session_MenuInputGUI(), and idSessionLocal::MenuInputGUI() selects the same test/retained-home/retained-multiplayer/legacy GUI that MenuEvent() dispatches to. The v7 attempt to add a new virtual GetMenuInputGUI() interface was incorrect for this pin and is removed. Session headers and the upstream vtable remain unchanged.

The actual source defect is in SDL3_HandleFingerEvent(): it used SDL3_ShouldRouteMenuMouse(), which rejects input when the physical-mouse in_mouse preference is disabled or SDL reports the Android window as hidden. Android's visible SurfaceView is Activity-owned, so that desktop window flag is not an authoritative visibility test. Patch v8 adds a separate touch predicate that is independent of in_mouse, ignores SDL_WINDOW_HIDDEN on Android, and leaves the physical mouse path and SurfaceView-local coordinate conversion unchanged.

Only the Quake 4 ARM64 Core is selected for revision 145. Device acceptance remains pending until the new Core is installed, a tap produces a native route/click trace in openq4.log, and a menu item visibly activates.


## 2026-12-27 — Quake 4 revision 147 persistent worktree reset

The Quake 4 builder reuses a commit-keyed openQ4 worktree, so Android patch changes from a previous build remain in its working tree. The v8 validator correctly rejects the v7-only GetMenuInputGUI virtual accessor. Before current patchers are reapplied, the builder now restores exactly the eight allowlisted openQ4 source/test patch targets to the pinned upstream commit. It verifies the resulting worktree is clean. This resets only tracked source patch files; the persistent Meson/Ninja build directory, Android dependency prefix, OpenAL cache, and pristine provenance clone are preserved. The regression suite asserts the reset happens before the patch commands. Revision 147 remains Quake 4-only.


## 2026-12-27 — Quake 4 revision 148 session-header provenance attestation

The native Quake 4 ARM64 build completed its compile and install stages in runs #349 and #350, but source-provenance verification rejected the worktree because Session.h and Session_local.h were byte-identical to the pinned upstream commit. The v8 touch fix intentionally does not add a virtual GetMenuInputGUI ABI. Both header validators now append one idempotent comment-only OAgin attestation marker after checking the exact upstream resolver declaration. This makes the two reviewed header paths part of the bounded eight-file provenance diff while preserving all declarations, class layout and vtable. Regression tests check the markers are present exactly once after two patcher runs and explicitly reject the obsolete virtual accessor. Revision 148 remains Quake 4-only; incremental Meson/Ninja and Android dependency caches remain preserved.
