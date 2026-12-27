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
