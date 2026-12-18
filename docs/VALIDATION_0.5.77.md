# OAgin 0.5.77 — Quake II Enhanced launch routing fix

Date: 2026-12-18

## Scope

Application-only correction for the Quake II Enhanced / Q2REPRO game-details PLAY button. VersionCode 85 / versionName 0.5.77. This does not rebuild, replace or modify any native engine.

## Reported device behavior

The submitted screenshots show:

- Quake II Enhanced is detected from the user's `baseq2/pak0.pak`.
- Q2REPRO Core build `50375427361` is installed and its native package is verified.
- The game-details dialog enables PLAY.
- Tapping PLAY displays `Direct launch is not implemented for this engine yet.`

## Root cause and correction

`MainActivity.launchGameFromDetails()` selects the correct `Q2ReproRuntimeAdapter`, but its engine-type dispatch did not include that adapter. It therefore reached the generic unsupported-engine toast even though the Core and dedicated launch method were ready.

The dispatcher now routes `Q2ReproRuntimeAdapter` to `launchQ2ReproProfile(game.id, profileId)`. This reuses the already existing validation, game-data staging and Activity handoff path instead of adding a second launch implementation.

## Launch contract

- Game ID: `quake2-enhanced`.
- Engine ID: `q2repro`.
- Required user game data: exactly `baseq2/pak0.pak` (the import path may be under `rerelease/baseq2/`).
- The original PAK is staged unchanged to app-private `game-incoming/baseq2/pak0.pak`.
- The isolated `:q2repro` process loads the four verified native libraries from the separately installed Core Release.
- Classic Yamagi Quake II and its PAK requirements are kept separate.

## Automated validation

The package-only workflow must run the full Python regression suite, Android JVM tests/Java compilation, assemble the APK, verify the existing 13/13 native runtime matrix and per-library hashes, and pass APK provenance and 16 KB alignment checks. The first run [#50389651199](https://github.com/Lacee5210/OAgin/actions/runs/50389651199) confirmed that the new Q2REPRO details-PLAY routing regression passed, but two older tests still pinned the previously released 0.5.76 / versionCode 84. Those release-version assertions are updated to 0.5.77 / versionCode 85; no production launch logic changed in this follow-up.

The new regression verifies that the game-details PLAY dispatch selects `Q2ReproRuntimeAdapter` before the generic Core Host adapter and uses the existing Q2REPRO single-PAK launch method.

Workflow result, APK size, SHA-256 and release URL will be recorded here only after a successful package/release run. The follow-up package attempt must rerun the complete suite; do not treat run #50389651199 as an APK build or release.

## Engine build isolation

The existing Q2REPRO Core Release from workflow [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361) is reused unchanged. The package workflow restores the existing engine releases and uses the `engine=package` selector. No native engine build is selected or repeated.

## Physical-device validation

Not yet verified. After installing OAgin 0.5.77 and confirming the Q2REPRO Core remains installed, test the game-details PLAY button, Q2REPRO process handoff, title screen, GLES3 rendering, audio, touch/controller input, pause/resume and save/load. A Java Activity handoff alone does not prove gameplay.
