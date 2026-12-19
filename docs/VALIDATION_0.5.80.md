# OAgin 0.5.80 — FTEQW startup crash and BFG early-abort diagnostics

Date: 2026-12-19

## Device evidence

The supplied HONOR CRT-NX1 / Android 15 log is from OAgin 0.5.79-debug (versionCode 87).

### Quake 1 / FTEQW

The exact sequence is:

1. Main process receives `GAME_LAUNCH_REQUEST gameId=quake1 engineId=fteqw`.
2. Staging completes and OAgin records `ENGINE_ACTIVITY_HANDOFF`.
3. The isolated `:fteqw` process begins `FTENativeActivity.onCreate()`.
4. Before `System.loadLibrary("ftedroid")`, the Activity calls `touchControls.setGameplayMode(false)`.
5. That calls `OaginTouchControlsView.releaseAll()`, which invokes the input sink's `movement(0, 0)`.
6. The input sink calls the native `axis(int,int,float)` method before its JNI implementation has been loaded. The file log records an uncaught `UnsatisfiedLinkError: No implementation found for void com.fteqw.FTENativeActivity.axis(int,int,float)`.

This is a confirmed Java/JNI ordering defect in the Android host, not a PAK validation or FTEQW native-library build failure. It explains why the game launch kills its isolated Activity and why Android returns the user to the launcher.

The same log's Quake attempt was routed through the stored `gameId=quake1` profile, with `sourceRoot=Quake/` and no basedir files. Therefore the attempt did not prove that the dedicated KEX rerelease profile had been selected.

## Quake/FTEQW changes

- Guard the touch input sink's key, mouse and movement callbacks until `nativeStarted && !nativeShutdown`.
- Guard hardware key and pointer event forwarding with the same native-ready state.
- For an existing `quake1` profile, prefer `quake1-enhanced` only when the current scan result explicitly detects a KEX rerelease PAK or its matching `QuakeEX.kpf`. Classic Quake data remains on the classic profile.
- Log the stored game ID, actual launch game ID, auto-upgrade decision, source prefix, required basedir files and completed staging.
- Add regressions for the pre-JNI touch reset crash and legacy-profile auto-upgrade condition.

## DOOM 3 BFG evidence

The earlier launch on this log reached:

- Core load: `50234604313`
- callback registration: 37 methods
- JNI pre-initialization completed
- complete 394-file game-data staging
- valid Surface and readable `base/_common.resources`
- BFG `Q3EJNI.init()` request

Android then recorded the isolated `:doom3bfg` process exit as `reason=SIGNALED`, `reasonCode=2`, `status=6` (SIGABRT). The prior post-exit collector did not find recent `stdout.txt` / `stderr.txt`, so the native aborting function is not proven. The final BFG attempt in the supplied file ends after staging and contains no adapter hand-off; this leaves its last failure stage unresolved.

## BFG changes

- Add main-process breadcrumbs around the BFG staging completion and adapter hand-off.
- Add adapter-side launch, plan validation, runtime installation, Activity request and exception events.
- Safely remove only the two known private BFG native output files from the exact profile base directory before a new launch, so an old run cannot be mistaken for new native output.
- Start the bounded stdout/stderr monitor before `Q3EJNI.init()`, not after it returns.
- After an isolated process exit, log each candidate private base directory and its output file timestamps/lengths; select the most recent staged base even when native output files were not created, and report missing/stale output explicitly.
- Keep BFG device validation false. Do not select a BFG native rebuild until a captured new output/tombstone identifies a source-level defect.

## Native build isolation

- Reuse the existing FTEQW ARM64 native build `49090407738`.
- Reuse the existing DOOM 3 BFG Core `50234604313`.
- Reuse every other engine artifact unchanged.
- The application workflow must remain `engine=package`; only Java/Kotlin, tests, documentation, APK assembly and package verification are in scope.

## Validation gates

The next package run must pass clean-source Python tests, Android JVM tests, Java compilation, full 13-engine native manifest/checksum checks, FTEQW APK verification and 16 KB APK alignment. A CI pass does not prove gameplay. After installing 0.5.80:
- Retry the existing Quake profile once; confirm `FTEQW_PROFILE_AUTO_UPGRADED`, `gameId=quake1-enhanced`, `basedirFiles=[QuakeEX.kpf]`, and later `OAGIN_FTEQW_NATIVE_READY`.
- Retry DOOM 3 BFG once; inspect `BFG_NATIVE_STDOUT`, `BFG_NATIVE_STDERR`, `BFG_PROCESS_EXIT_CAPTURED` and `BFG_POST_EXIT_NATIVE_OUTPUT_*`.
