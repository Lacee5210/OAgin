# OAgin 0.5.78 — Q2REPRO main-menu startup correction

Date: 2026-12-19

## Scope

Application/Android-host-only correction for Quake II Enhanced / Q2REPRO. App versionCode 86 / versionName 0.5.78. The existing separately installed Q2REPRO Core is reused unchanged; no native engine is rebuilt.

## Device evidence

The supplied `oagin.log` records:

- Q2REPRO Core build `50375427361` was installed and verified previously.
- The Enhanced source file `Quake II/baseq2/pak0.pak` was detected.
- OAgin staged exactly one file, with a reported size of 1,709,196,700 bytes, into the app-private `game-incoming/baseq2/pak0.pak` path.
- OAgin requested `com.oagin.q2repro.Q2ReproActivity` in the isolated `:q2repro` process and the Android activity handoff returned.
- The accompanying native screen reaches FS, GLES and AAudio initialization and displays the Q2REPRO build banner, then remains at the console prompt.

The app-side log records the activity handoff as `nativeStartup=unconfirmed`; that is intentional and is not proof of a native crash. Native diagnostics should be collected with Android logcat if the next device run still fails.

## Root cause

The Activity's SDL argument list set `basedir`, `homedir`, `com_rerelease` and video cvars, but did not request a startup menu. In the pinned Q2REPRO UI, `ui_open` defaults to `0`; consequently the default-menu path does not open the main menu automatically. The upstream UI registers `pushmenu`, and the built-in menu script contains a `main` menu.

## Correction

The Activity now appends `+pushmenu main` after its startup cvar arguments. It also writes `startupMenu=main` in its Android log diagnostic. The native Core libraries and archive remain unchanged.

The invalid controller key warnings from `default.cfg` are treated as a separate controller-input mapping issue; they do not prevent filesystem, renderer or audio initialization and are not changed by this correction.

## Regression coverage

A Q2REPRO integration test now asserts that `+pushmenu main` is present and ordered after the launch cvars. Existing app-version regression expectations are updated to 0.5.78 / versionCode 86.

## Engine isolation

The Core archive `OAgin-ARM64-q2repro-50375427361.tar.gz` and its verified four-library ARM64/16 KB payload are reused. The Yamagi Core and every other engine artifact remain untouched. This change must use the app-only package path (`engine=package`) and must not start any native engine build.

## Device validation result — launch passed, extended tests remain

**PASS — successful Quake II Enhanced launch on the target Android device was confirmed by the user on 2026-12-19.** This supersedes the earlier log/screenshot state where Q2REPRO remained at the console prompt. The device report did not separately identify the exact installed APK build; OAgin 0.5.78 was the published Latest release at the time this documentation was updated.

The engine is now classified as **device launch-tested**. The following broader checks are not yet independently recorded as passed:

1. Entering a single-player level and progressing through gameplay.
2. GLES3 rendering quality and stability across gameplay scenes.
3. Audio playback and touch-control behavior.
4. Physical controller mapping, including the trigger/button names previously warned about in `default.cfg`.
5. Pause/resume, Activity recreation, save/load and long-session stability.

Do not interpret the successful launch report as a complete certification of every game mode or subsystem.
