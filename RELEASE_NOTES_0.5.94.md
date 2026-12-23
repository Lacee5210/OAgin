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
- Package-only workflow [#51326952472](https://github.com/Lacee5210/OAgin/actions/runs/51326952472) passed the full 570-test regression suite, restored all 13 immutable Core releases without native recompilation, verified the 14/14 ARM64 matrix, unified C++ runtime, attested native SHA-256 inventories, assembled the APK and passed DEX/native payload and 16 KB ZIP-alignment verification.
- Published stable [OAgin 0.5.94](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.94) as the repository's **Latest** release. APK size: 212,246,828 bytes. APK SHA-256: `f821cf4b17830d5557a58a2f63e52b5cd7255c331700c6700a4091e54ca49123`; the matching `.sha256` sidecar is included.

Physical-device retesting of Jedi Knight II and DOOM 3 BFG menu selection, HUD visibility and gameplay controls remains required after installing the APK. CI packaging success does not claim that menu interactions have been confirmed on the user's device.
