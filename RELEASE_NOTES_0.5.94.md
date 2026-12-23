# OAgin 0.5.94

## Android menu and touch input corrections

- OpenJK/Jedi Knight II now treats the native `KEYCATCH_UI` state as a full-screen menu cursor mode instead of repeatedly forcing relative gameplay mouse capture.
- OpenJK's native SDL event pump now forwards absolute cursor movement while the UI catcher is active, and switches the cursor visibility correctly between menus and gameplay.
- DOOM 3 BFG menu cursor movement now uses the supported Q3E native motion callback. The pinned engine interface does not provide a mouse-position callback, so the previous Java mouse-position call had no native consumer.
- DOOM 3 BFG touch clicks continue to use native mouse-button key transitions; gameplay relative look input uses the same supported motion callback.
- Added regression coverage for OpenJK menu-mode source preparation and DOOM 3 BFG's supported Q3E input route.

## ARM64 engine and APK packaging

- Rebuild only the OpenJK ARM64 Engine Core because its native SDL input source changed.
- Reuse the already verified DOOM 3 BFG Core and every other immutable engine Core without recompilation.
- Package the new verified OpenJK Core into the OAgin application update and verify APK contents, SHA-256 provenance and 16 KB alignment.

Physical-device retesting of Jedi Knight II and DOOM 3 BFG menu selection, HUD visibility and gameplay controls remains required after installing the new Core/APK.
