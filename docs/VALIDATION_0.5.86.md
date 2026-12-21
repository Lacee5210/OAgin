# OAgin 0.5.86 — Quake / Quake Enhanced FTEQW renderer orientation correction

Date: 2026-12-20

## Device evidence

Device: HONOR CRT-NX1, Android 15 / API 35. Uploaded screenshot `63211.jpg`; uploaded OAgin log `oagin.log`. The app version in the log is `0.5.85-debug`.

The relevant log events show:

- Launch preflight: `gameId=quake1`, `selectedProfileGameId=quake1`, `autoEnhanced=false`, primary package `id1/pak0.pak`, source root `Quake/`, 11 staged files and no basedir support files.
- Activity enforcement: `previousRequestedOrientation=0`, `enforcedOrientation=0`, `displayRotation=1`, `configOrientation=2`.
- Surface: `width=2388 height=1080`, frame `2388x1080`, Android configuration orientation 2.
- FTEQW reaches `FTEQW_LANDSCAPE_SURFACE_READY`, `OAGIN_FTEQW_NATIVE_START_RESULT started=true` and `OAGIN_FTEQW_NATIVE_READY initialSurface=2388x1080`.
- The native orientation callback requests `landscape`; the Activity continues to enforce landscape.
- The supplied screenshot still shows the 2D menu/text rotated by 90 degrees.

**Interpretation:** Android is already in landscape. The numeric value 0 is the Android constant `SCREEN_ORIENTATION_LANDSCAPE`; it is not an unspecified orientation. The FTEQW native runtime starts successfully on the correctly sized landscape Surface. The remaining failure is the renderer's 2D display orientation, not a missing Activity orientation lock or a transient portrait EGL Surface.

## Root cause

The [upstream FTEQW `GL_Set2D()` renderer](https://github.com/fte-team/fteqw/blob/master/engine/gl/gl_draw.c) reads `gl_screenangle` to transform the 2D projection. The [official FTEQW manifest documentation](https://github.com/fte-team/fteqw/blob/master/fteqw_readme.txt) states that `-` commands run before loading the game config, while `+` commands override values normally set by the game. The OAgin launch planner already wrote `-set gl_screenangle 0` into `default.fmf`. In an FTE manifest, a `-` prefixed command is evaluated before the game configuration is loaded. A previously saved game config can therefore override that value later with an old 90-degree setting.

The issue survived the earlier 0.5.81 Activity/CVar landscape lock and 0.5.82 delayed native startup because those changes correctly controlled the Android Activity and initial Surface, but did not make the renderer CVar win over the saved game config.

## OAgin 0.5.86 correction

- Keep `-set vid_fullscreen 1` in the initial manifest phase.
- Replace `-set gl_screenangle 0` with `+set gl_screenangle 0`, evaluated after the saved game config.
- Add `+set sys_orientation landscape` in the same late phase, ensuring FTE's orientation CVar also remains landscape after config loading.
- Preserve the existing Activity landscape lock, Surface geometry checks, deferred native startup, EGL Surface handoff, touch controls and all existing FTEQW launch/data validation.
- Add regression coverage proving both final `+set` directives exist, the obsolete early `-set gl_screenangle` is absent, and the override ordering is correct.

The generated `default.fmf` is recreated from `FteqwLaunchPlan.toManifest()` during every FTEQW launch, so the fix applies to existing installed game profiles without deleting or modifying the user's saved configuration files.

## Quake Enhanced profile boundary

The supplied log's `gameId=quake1` and `autoEnhanced=false` show that this specific attempt was launched as classic Quake. It staged `id1/pak0.pak` but no root-level `QuakeEX.kpf`. The screenshot is valid evidence of the FTEQW orientation defect, but it does not demonstrate that the KEX Enhanced profile was selected.

A distinct Quake Enhanced device acceptance run must use the complete original rerelease game-data layout, including `rerelease/id1/pak0.pak` and the matching `rerelease/QuakeEX.kpf`. Expected OAgin routing is `gameId=quake1-enhanced`, with the KPF staged at the FTE runtime base directory. Classic Quake continues to use `gameId=quake1`.

## Build isolation and validation

- Application version: OAgin 0.5.86 / versionCode 94.
- Change scope: Java launch-manifest generation, Android app packaging and regression tests.
- Reuse the existing FTEQW native Core #49090407738.
- Preserve the existing DOOM 3 BFG Core #50660928840 and all other engine artifact pins.
- Set `.oagin-build-engine-matrix` to `engine=package` so Actions restores and verifies already successful Core Releases; no engine builder is selected.
- Required CI gates: full Python regression suite, Android JVM unit tests, Java compilation, all existing ARM64 Core manifest/SHA-256/dependency/16 KB checks, APK assembly and APK verification.
- Physical-device acceptance after installing the new APK: the Quake title/menu must read normally in landscape; enter gameplay and verify the world view, HUD, touch movement/look and menu navigation are upright. Then repeat using the actual `quake1-enhanced` profile and confirm the KEX basedir file is staged. CI success alone is not device confirmation.

The FTEQW native Core must not be rebuilt for this app-side fix. A failed package/test stage must not cause Quake 4, GZDoom, DOOM 3 BFG or any other successful engine to be recompiled.

## Initial CI attempt and regression expectation repair

The first PR workflow, [#50663347979](https://github.com/Lacee5210/OAgin/actions/runs/50663347979), ran 534 Python tests: 533 passed and one failed. The only failure was unrelated to the FTEQW correction: `tests/test_doom3bfg_packaging.py` still hard-coded the superseded BFG artifact run `50529736283`, while the repository's current immutable BFG Core pin is `50660928840`. The app version bump does not change native artifact identity; the stale assertion was updated to the current BFG Core and its SDL JNI correction. Android JVM/Gradle steps were skipped because the Python gate failed. The workflow must be rerun and pass before this release candidate can be considered CI-verified.

The corrected PR workflow [#50667045808](https://github.com/Lacee5210/OAgin/actions/runs/50667045808) completed successfully. All 534 Python tests passed (the run's log includes two intentional skips); the FTEQW post-config orientation regression test and the updated current-BFG artifact expectation both passed. The Android `:app:testDebugUnitTest` task and Java/Kotlin compilation completed with `BUILD SUCCESSFUL`, and the repository shell scripts passed `bash -n`. This validates source/regression and Java build gates; package-only ARM64 Core restoration, APK assembly/verification and release publication remain separate downstream gates.

## Main-branch package workflow status — initial in-progress checkpoint (superseded below)

The fix was squash-merged through [PR #40](https://github.com/Lacee5210/OAgin/pull/40) at commit `7392e0a5bbac43b238a5d1409387c2c4b9a978f7`. Main-branch package workflow [#50669640155](https://github.com/Lacee5210/OAgin/actions/runs/50669640155) successfully validated the 12 previously built engine Core run IDs and selected the package-only path. The downstream `Assemble and verify combined ARM64 APK` job started, but at the latest status check its source checkout step was still running; Gradle assembly, APK verification and Release publication had not yet been reached. The paired isolated-engine selector [#50669641664](https://github.com/Lacee5210/OAgin/actions/runs/50669641664) completed with an overall `failure` after the `select-engines` job succeeded and returned an empty matrix for `engine=package`; no `Build <engine> (ARM64)` job was created and no native engine was compiled. The empty-matrix no-op path currently produces an undesirable workflow-level failure and should be hardened separately with an explicit skip condition. This does not block the independent package workflow.

At the time this initial status was recorded, package assembly had not yet completed. This is a historical checkpoint and is superseded by the successful completion and stable Release publication recorded in the 2026-12-21 follow-up below. The PR's 534 Python tests and Android JVM/Java compilation were already green.





## 2026-12-21 — device-log follow-up and package release confirmation

The newly supplied screenshot and `oagin.log` were correlated by their timestamps:

- The screenshot's Android status bar shows 19:17. The matching FTEQW launch in the log starts at 19:17:43 while OAgin is `0.5.85-debug`; the selected game is `gameId=quake1`, `autoEnhanced=false`, with source root `Quake/`, 11 staged files and no basedir support file. This is the pre-fix 0.5.85 attempt already described above, not a post-0.5.86 retest.
- The log later records `APP_UPDATE_INSTALL_SUCCESS version=0.5.86` at 22:43:07. No subsequent `GAME_LAUNCH_REQUEST` for Quake or FTEQW native-start/surface events appear after that update in the supplied log. Therefore this evidence does not establish whether the 0.5.86 renderer override resolves the orientation on the target device.
- Main-branch package workflow [#50669640155](https://github.com/Lacee5210/OAgin/actions/runs/50669640155) completed successfully on 2026-12-20. The package-only job restored the twelve previously verified engine artifacts, passed the full thirteen-engine ARM64/16 KB/hash verification, assembled and verified the APK, and published the stable [OAgin 0.5.86 release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.86).
- FTEQW native Core #49090407738 was restored and reused; the workflow did not compile FTEQW or any other engine. No native Core rebuild is indicated by this renderer-CVar issue.

For the remaining physical-device acceptance, launch Quake after installing 0.5.86 and capture a fresh screenshot/log. The expected launch manifest is regenerated from `FteqwLaunchPlan.toManifest()` and contains the late `+set gl_screenangle 0` and `+set sys_orientation landscape` overrides. Separately, a true KEX Enhanced acceptance run must log `gameId=quake1-enhanced` and stage the matching `QuakeEX.kpf`; the supplied 19:17 run used classic `quake1`.
