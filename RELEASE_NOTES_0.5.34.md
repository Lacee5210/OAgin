# OAgin 0.5.34 — input and game-data detection corrections

## Included changes

- Preserve the selected Storage Access Framework tree's display name as separate game-identity context. The original relative file path remains unchanged so private staging paths are not nested one level deeper.
- Jedi Outcast and Jedi Academy can now be distinguished when the user selected the title's own root folder and the document provider omitted that folder name from child-relative paths.
- Add a preliminary Return to Castle Wolfenstein signature for `main/pak0.pk3`. Its `iortcw` engine entry is metadata-only; no PLAY action is enabled until an isolated Android ARM64 runtime is built and verified.
- Place the SDL mouse pointer at the first look-touch coordinate, then continue with relative deltas while dragging. Existing multi-pointer button ownership and lifecycle release logic remain in place.
- Add synthetic game-data catalog fixtures and focused touch-input contract tests to the Android packaging workflow.

## Explicitly not claimed as fixed

- **OpenArena:** cursor initialization is improved, but `BAD CGAME SYSTEM TRAP: 9/1` is a separate engine/game-module compatibility failure. OAgin currently routes OpenArena through generic ioquake3. A matching OpenArena engine and gamecode/QVM pair still requires integration and physical-device validation.
- **Quake 4:** the screenshot proves filename-level data detection only. The OpenQ4 Android runtime is not integrated; the available dependency-source snapshot does not contain a complete game-engine checkout.
- **DOOM:** the GZDoom Activity already runs in an isolated Android process. A native crash cannot be reliably repaired from the launcher code without the device's `adb logcat` tombstone / SDL crash details.
- **Physical-device controls:** automated source-contract tests do not replace testing menu navigation, mouse-look, audio, pause/resume and gameplay on the target handset.
