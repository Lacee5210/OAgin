# OAgin 0.5.29 — OpenArena startup and Android FPS controls

## Fixed

- OpenArena now selects its standalone `baseoa` game base explicitly through `com_basegame baseoa`, while retaining the private `fs_basepath` and `fs_homepath` paths.
- OpenArena launch arguments now set protocol 71 and legacy protocol 71.
- ioquake3 receives explicit Android-safe memory budgets (`com_hunkMegs 256`, `com_zoneMegs 64`, `com_soundMegs 32`) and writes its engine console log (`logfile 2`) for future black-screen diagnosis.
- Replaced the W/A/S/D keyboard-button row with a translucent virtual movement stick, left-side directional movement, right-side relative-look area, and clustered Fire, Jump, Use, Crouch, Next Weapon, Score and Menu touch controls.
- The touch layer tracks multiple simultaneous pointers independently and releases held keys/mouse buttons on touch cancellation, pause and activity destruction.
- Corrected SDL mouse-button state handling: Fire sends button mask 1 on press and mask 0 on release instead of leaving the primary mouse button asserted.
- ioquake3 logs its validated launch arguments and the selected SDL main shared object to Android logcat.

## Verification boundary

- Host-JVM launch-plan regression tests verify OpenArena base selection, protocol, memory settings and console logging.
- Source regression tests verify the virtual stick, independent look pointer, multitouch roles and mouse-button release semantics.
- Physical Android testing is still needed to verify the renderer, OpenArena menu/map load, touch feel, audio and lifecycle on the target handset. The previous black-screen report is not claimed as resolved until that device test is completed.
- App version: `0.5.29` (`versionCode 37`).
