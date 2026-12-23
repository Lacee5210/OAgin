# OAgin 0.5.94

## Android menu and touch input corrections

- OpenJK/Jedi Knight II now treats the native `KEYCATCH_UI` state as a full-screen menu cursor mode instead of repeatedly forcing relative gameplay mouse capture.
- OpenJK's native SDL event pump now forwards absolute cursor movement while the UI catcher is active, and switches the cursor visibility correctly between menus and gameplay.
- DOOM 3 BFG menu cursor movement now uses the supported Q3E native motion callback. The pinned engine interface does not provide a mouse-position callback, so the previous Java mouse-position call had no native consumer.
- DOOM 3 BFG touch clicks continue to use native mouse-button key transitions; gameplay relative look input uses the same supported motion callback.
- Added regression coverage for OpenJK menu-mode source preparation and DOOM 3 BFG's supported Q3E input route.

## ARM64 engine and APK packaging

- Rebuilt only the OpenJK ARM64 Engine Core in isolated workflow [#51317776322](https://github.com/Lacee5210/OAgin/actions/runs/51317776322); the build, native verification and durable Core archive/checksum preparation passed.
- Published prerelease Core [oagin-engine-openjk-51317776322](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-51317776322). Archive size: 42,353,080 bytes; SHA-256: `4c9238289ea7e589297a29882ab66c08c6a0c11659ef9fc0bb0f37d9fc843b2c`.
- Reuse the already verified DOOM 3 BFG Core and every other immutable engine Core without recompilation. Only the OpenJK entry in the artifact-run manifest was updated.
- The build matrix is now in package-only mode. The pending APK workflow must restore the new OpenJK Core and all other pinned Core Releases, then verify APK contents, SHA-256 provenance and 16 KB alignment before publishing `v0.5.94` as Latest.

Physical-device retesting of Jedi Knight II and DOOM 3 BFG menu selection, HUD visibility and gameplay controls remains required after installing the new Core/APK.
