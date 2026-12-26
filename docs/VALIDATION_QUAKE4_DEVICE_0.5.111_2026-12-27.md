# Quake 4 device validation — OAgin 0.5.111 / 2026-12-27

## Device and installed pair

- Device: HONOR CRT-NX1, Android SDK 35.
- App: OAgin 0.5.111-debug, versionCode 119.
- Active Quake 4 Core path: `engine-cores/quake4/52003219231` (isolated native build #341).
- Native libraries loaded by the APK: `OQ4Cxx`, `SDL3`, `quake4`; all three report successful load.
- Core content manifest: verified successfully.
- Surface: 1920×1080 SurfaceView, centered at screen origin X=234 on a 2388×1080 display.
- Package provenance: the #341 Core / 0.5.111 APK pair has passed package CI #1237 and the native runtime hash blocker is no longer present in this launch.

## Input trace

The exported `openq4.log` was captured from Quake 4 PID 8914 (native log lines 456–574).

| Boundary | Observed result |
|---|---:|
| Java SDL SurfaceView touch records | 36 action records |
| Native touch route records | 14 |
| Actual K_MOUSE1 queue-call records | 14 |
| K_MOUSE1 event-loop dequeues | 15 |
| MenuEvent entries | 15 |
| Retained-home dispatch/result records | 15 |

All native touch-route records report `predicate=1` and `routed=1`. The queue records use `path=event-loop`; EventLoop dequeue reports `current=1`. The session then selects `guiRetainedHome` and calls `guis/menu/title.rui` through the `home-dispatch` branch. Every result record reports `blocked=0` and `command=0`. No activation/navigation result is present.

The seven recorded mouse-down events yield cursor positions:

| Cursor X | Cursor Y |
|---:|---:|
| 78.3 | 364.8 |
| 73.4 | 282.5 |
| 105.9 | 242.0 |
| -57.8 | 449.3 |
| 190.4 | 244.7 |
| 142.8 | 188.2 |
| 179.3 | 266.5 |

The fitted transformation from native window points to the reported menu cursor is approximately `cursorX = 0.44465 × windowX − 106.76` and `cursorY = 0.44442 × windowY + 0.03`. This is consistent with a centered 640×480 menu coordinate region on the 1920×1080 game surface. Surface-local touch coordinates must not have the 234 px Android screen origin added again. The seven down events are all in the left 30% of the menu's 640-wide coordinate space; the log does not prove that a visible button was hit.

The official [openQ4 0.15.0 Android setup guide](https://github.com/DarkMatter-Productions/openQ4/blob/main/docs/user/android-setup.md) describes the phone menu arrangement as a single column of large buttons. The next controlled device check must tap the center of a visible title-menu button and capture that screen together with the exported logs. Until a visible button activates, menu touch remains unaccepted. Do not add a guessed offset or change the coordinate transform solely because negative X appeared for a touch in the left letterbox area.

## Audio trace

The app requests `s_noSound=0`, `s_volume=0.5`, `s_useOpenAL=1`, and forces OpenAL Soft's `opensl` backend. Android enumerates 48 kHz sink devices, but the snapshot reports `musicStreamVolume=0` / `musicStreamMax=16` and `musicActive=false`. The upload includes the path to `openal-soft.log`, not the file contents. Therefore actual OpenAL initialization/playback is unverified. Raise Android media volume while the Quake 4 Activity is foregrounded and include `openal-soft.log` in the next log export.

## Process exit

The process exit is recorded with reason `UNKNOWN`, reason code 10, status 0, and description `[REMOVE TASK] remove task`. No native crash is demonstrated by this log. This is not evidence that the game reached gameplay.

## Acceptance

- [x] OAgin 0.5.111 / versionCode 119 is running.
- [x] Q4 Core #341 content manifest is verified.
- [x] APK native libraries load.
- [x] Touch reaches SDL and the native K_MOUSE1 event queue.
- [x] K_MOUSE1 reaches the native menu event handler.
- [ ] A visible title-menu item activates.
- [ ] OpenAL playback is confirmed with non-zero Android media volume and `openal-soft.log`.
- [ ] Single-player gameplay starts and renders correctly.

## Superseding audio-control update — OAgin 0.5.112

The uploaded 0.5.111 log reports `musicStreamVolume=0` of 16. Quake 4 already requests OpenAL playback and the OpenSL backend, but its Activity did not explicitly bind the hardware volume keys to the media stream. OAgin 0.5.112 adds `setVolumeControlStream(AudioManager.STREAM_MUSIC)` and warns when the media stream remains muted. It does not change system volume automatically and does not change the Quake 4 touch/menu route. Version 0.5.112 / versionCode 120 is a package-only update with the same Quake 4 Core #341. Package CI and on-device retest are pending.
