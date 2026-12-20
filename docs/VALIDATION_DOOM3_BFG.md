# DOOM 3 BFG Edition — OAgin Android ARM64 validation record

## 2026-12-19 — 0.5.81 early Q3E diagnostics and loader guard Core published

- Isolated BFG-only workflow [#50504228365](https://github.com/Lacee5210/OAgin/actions/runs/50504228365) selected only `doom3bfg`. The full project regression suite passed (510 tests; 2 skipped), pinned source preparation/verifier passed, and the Android ARM64 native build completed all 1101/1101 steps.
- The verifier confirmed Q3E redirects stdout/stderr to the private BFG `base/` before environment setup, backtrace initialization, engine `dlopen/dlsym` and SDL initialization. It also checked the `GetIDTechAPI` result and every required interface callback before use.
- The three resulting ARM64 native libraries passed ELF64/AArch64, dependency-closure, required dynamic-export and 16 KB `PT_LOAD` alignment checks.
- Published immutable Core: [oagin-engine-doom3bfg-50504228365](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50504228365). Archive: `OAgin-ARM64-doom3bfg-50504228365.tar.gz` (34,344,410 bytes). Archive SHA-256: `3427f5e320ecdd8bcdf4dde4a07f8099dd6059381d3516c6259beb6bcf51fda2`.
- **Isolation:** only DOOM 3 BFG was recompiled. FTEQW #49090407738, Quake 4, GZDoom and every other verified engine artifact remain unchanged.
- This successful native build/Core release does not prove that BFG launches on the device. Install the new Core from CORES after the matching OAgin 0.5.81 APK is available; confirm the first native phase markers, renderer/title menu, audio and input before updating physical-device validation.


## 2026-12-18 — BFG fixed Core build and device confirmation

- Isolated native workflow [#183 / 50234604313](https://github.com/Lacee5210/OAgin/actions/runs/50234604313) selected only `doom3bfg` and completed successfully. The source verifier passed the JNI version check, the native build completed all 1101 steps, and the final verification passed for three ARM64/ELF64 libraries, dependency closure, required defined dynamic symbols and 16 KB segment alignment.
- Published immutable Core: [oagin-engine-doom3bfg-50234604313](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50234604313). Archive SHA-256: `470df603fb5fc2ec02947f12337270d6a2158204613248bb39bb989fa2ba0def`.
- **Device result:** the user reports that DOOM 3 BFG Edition now starts and works. Record this as user-confirmed device validation, not as CI gameplay emulation. Audio/input details were not separately itemized in the report.
- The previous Core `oagin-engine-doom3bfg-50082097988` is superseded because its statically linked SDL2 returned an invalid JNI version (`0`).
- The repository artifact pin now points to `50234604313`. Quake 4 remains `49219816681`; all other engine pins are unchanged. The Android package build was skipped in the BFG-only workflow; no other native engine was rebuilt.


## 2026-12-18 — SDL JNI_OnLoad returns an invalid version in the published Core

The uploaded `oagin.log` is from OAgin on HONOR CRT-NX1 / Android 15 (API 35):

- `FILE_STAGING_COMPLETE files=394 bytes=8107693409` confirms the complete user-provided game-data tree is staged.
- `BFG_ACTIVITY_CREATED` confirms the dedicated BFG Activity is reached.
- The first native load fails at `Doom3BfgCoreLoader.load()`: Android reports `Bad JNI version returned from JNI_OnLoad ... libRBDoom3BFG.so: 0`. The next attempt reports `JNI_OnLoad failed on a previous attempt to load`, confirming the failed library load is cached in that process.
- The path in the exception identifies installed Core build `50082097988`. This is a native JNI contract failure, not a missing `base/` directory, bad .resources file, Core download or staging failure.

The pinned upstream source at commit `413a7b318078286ce5c4f2c4c1923491586999c1` shows `Q3E/src/main/jni/deplibs/SDL2/src/core/android/SDL_android.c` returning 0 from `JNI_OnLoad(JavaVM *, void *)`. Because OAgin links SDL2 statically into `libRBDoom3BFG.so`, Android invokes this function when the BFG engine library is loaded. Zero is not a valid JNI version.

**Source fix committed:** `scripts/prepare_doom3bfg_source.py` now changes only this pinned BFG SDL callback to return `JNI_VERSION_1_6`; it also rejects an absent or changed patch anchor. `scripts/verify_doom3bfg_source.py` validates the exact JNI_OnLoad body before compilation, and `tests/test_doom3bfg_build.py` adds a regression assertion for the fix.

**Build/validation boundary:** only the DOOM 3 BFG ARM64 native Core is to be rebuilt using NDK `28.2.13676358`. The successful Quake 4, GZDoom and all other per-engine artifacts remain immutable and are not rebuilt. The old Core `50082097988` is known defective. A new successful CI build must publish a new Core release; then the new Core must be installed from CORES and tested on the physical HONOR device. This source diagnosis and CI build are not yet proof that gameplay works. Keep `androidDeviceSmokeTested=false`.


## 2026-12-19 — repeated BFG SIGABRT; 0.5.80 improves early native-output capture

The latest HONOR CRT-NX1 / Android 15 log shows a BFG attempt using the previously successful Core build `50234604313`. The Activity loads that Core, registers 37 Q3E callbacks, completes pre-init, validates the full staged `base/_common.resources` file and receives a valid render Surface. It then calls `Q3EJNI.init()`. Android's historical process record reports `reason=SIGNALED`, `reasonCode=2`, `status=6` for `:doom3bfg`, i.e. SIGABRT. The old exit reporter could not find a recent `stdout.txt` or `stderr.txt`, so the aborting native function remains unknown.

The final BFG attempt in the supplied log ends immediately after the 394-file staging operation; there is no `ENGINE_ACTIVITY_HANDOFF` for that final attempt. This does not prove a second native abort and is why 0.5.80 adds Java-side breadcrumbs before and after each staging/adapter/runtime/Activity phase.

OAgin 0.5.80:
- clears only the two known output files in the exact private BFG base directory before a launch;
- starts the native stdout/stderr monitor before `Q3EJNI.init()`, so early initialization output is observable;
- logs output-file target readiness and native redirect readiness;
- adds main-process adapter/staging phase events;
- logs each safe private BFG base candidate, file sizes and modification times after a process exit, then captures fresh output or emits explicit missing/stale diagnostics.

The immutable BFG Core `50234604313` remains unchanged. This is an APK/Java diagnostics correction only. Do not start a BFG-native rebuild until the new output/tombstone identifies a reproducible engine-side defect. BFG remains unverified on this latest attempt; the next device log must confirm renderer/title menu and gameplay before any working status is recorded.

## 2026-12-19 — 0.5.81 moves native output before Q3E loader/backtrace setup

The 0.5.80 device log confirms BFG Core #50234604313 loads, callback registration and `Q3EJNI.PreInit()` complete, the full `base/_common.resources` is readable and the Activity receives a valid 2388 × 1080 Surface. The native process exits with SIGABRT/status 6 during `Q3EJNI.init()`. No `stdout.txt` / `stderr.txt` files were created.

Inspection of pinned Q3E source commit `413a7b318078286ce5c4f2c4c1923491586999c1` shows native output redirection previously occurred after `loadLib()` and `INIT_SDL()`. `loadLib()` first calls `dlopen()`, resolves `GetIDTechAPI` using `dlsym()`, and invokes the returned pointer without a null/error guard. That makes the old collector blind to an abort in the loader/backtrace boundary, and a missing API export could become an unlabelled null-pointer call.

OAgin 0.5.81 source preparation:
- adds an absolute-path Q3E output redirect that creates `stdout.txt` and `stderr.txt` inside the already validated private BFG `base/` before environment setup or backtrace registration;
- emits native phase markers before/after environment setup, backtrace initialization, engine `dlopen/dlsym`, `GetIDTechAPI`, callback-table validation and SDL setup;
- checks `dlerror()`, the `GetIDTechAPI` pointer and all required Q3E callback pointers before invoking them, returning a controlled initialization failure if the interface is incomplete;
- adds source-verifier checks and regression coverage for output timing and dynamic API validation.

Only `doom3bfg` should be rebuilt with NDK `28.2.13676358`. The existing FTEQW #49090407738 and all other native artifacts are reused. The new Core still requires a device retest. Keep BFG device validation false until it reaches the menu/renderer and verifies audio/input.

## Scope and historical status snapshot

This record tracks the standalone RBDoom3BFG 1.4.0 runtime. It is separate from :dhewm3-runtime (original DOOM 3 / Resurrection of Evil) and from the Quake 4 / openQ4 runtime.

**Historical status snapshot (2026-12-18):** the invalid SDL JNI version was corrected and the BFG-only ARM64 Core [50234604313](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50234604313) was built, verified and published. The user confirms DOOM 3 BFG now starts and works on the target device. The prior Core `50082097988` is superseded. The CI manifest still records the build-time device flag as false because CI cannot attest physical gameplay; this validation record separately captures the user's device confirmation. The embedded GLES shader regeneration remains included in the successful build.


## 2026-12-17 — OAgin 0.5.66 device log: stale embedded GLES shader resources

The uploaded `oagin.log` is from OAgin 0.5.66-debug on HONOR CRT-NX1 / Android 15 (API 35):

- BFG stages all 394 game-data files (8,107,693,409 bytes), and `base/_common.resources` is readable (80,383,351 bytes). The BFG Activity binds, JNI callback registration completes, `Q3EJNI.init` returns `ready=true`, a valid Surface is attached, and the native thread receives a non-zero handle.
- `libRBDoom3BFG.so` is present and readable (95,114,744 bytes). The renderer creates an OpenGL ES 3.0 context, then the `builtin/lighting/ambient_lightgrid_IBL` fragment shader fails to compile/link: `0:162: S0001: Type mismatch in arithmetic operation between 'float' and 'int'`. The missing fragment shader makes render-program linking fail and the isolated process exits with SIGABRT/status=6.
- The pinned upstream `base/renderprogs/builtin/lighting/ambient_lightgrid_IBL.ps.hlsl` already contains explicit conversions for the light-grid bounds and grid-size arithmetic. The runtime does not compile these loose HLSL files directly: `RenderProgs_GLSL.cpp` resolves the embedded `cg_renderprogs[]` resources from `neo/renderer/RenderProgs_embedded.h`.
- The committed `RenderProgs_embedded.h` is stale and still contains the uncast integer expressions. Upstream `neo/premake4.lua` explicitly requires `premake4 embed` before release builds; the OAgin source-preparation pipeline had not regenerated this file after the HLSL corrections. This source/embedded-resource mismatch explains why the previous native build passed while the device's GLES compiler rejected the shader.
- The fix branch adds `scripts/embed_doom3bfg_renderprogs.py`, a deterministic generator driven by the upstream `_manifest.lua`. `prepare_doom3bfg_source.py` now runs it before native compilation and records the generated header SHA-256 in the BFG manifest. `verify_doom3bfg_source.py` rejects stale light-grid expressions and checks the embedded shader lines and manifest checksum. Regression tests cover generation, idempotency, and regeneration after an HLSL edit.
- The next native run must select **only `doom3bfg`** using the isolated BFG build workflow and pinned NDK 28.2.13676358. Do not rebuild Quake 4, GZDoom, GZDoom's runtime or any other engine. Package-only work should reuse their existing immutable engine artifacts.

The fix is source-level and regression-gated. It is not yet a device-tested game launch: after the BFG-only native build and APK packaging, confirm successful shader linking, first frame/title menu, audio, input and sustained gameplay on HONOR CRT-NX1 before changing `androidDeviceSmokeTested` from false.


## 2026-12-16 — OAgin 0.5.66: startup command discarded its first filesystem cvar

- The pinned Q3E `ParseCommandLine()` creates the argument array exactly from the command string, while RBDoom3BFG's Android `main()` drops `argv[0]` by calling `common->Init(argc - 1, &argv[1], NULL)`.
- The old OAgin command started with `+set fs_basepath`, so that option was removed as though it were the executable name. Q3E had changed CWD to the staged `base/` directory. The BFG-specific `Sys_DefaultBasePath()` checks for a `base/` child under CWD (which would become `gameRoot/base/base`) and, if absent, falls back to `/sdcard/diii4a/doom3bfg` from `Licensee.h`. `FileSystem.cpp` then calls `FatalError("Couldn't load default.cfg")` if the staged game data is not reached.
- OAgin 0.5.66 now prefixes `doom3bfg` as argv[0], preserving all startup filesystem cvars. A dedicated regression test asserts the program token and the order of the four important `+set` options.
- Package-only correction. Reuse BFG #130, Quake 4 #120, GZDoom #49753493713 and every other verified immutable engine artifact unchanged. No native engine was rebuilt.
- The fix is not yet device-validated. Keep `androidDeviceSmokeTested=false`; confirm the BFG GLES renderer and title/menu on HONOR CRT-NX1 before marking the motor as working.

## 2026-12-16 — OAgin 0.5.64 device result: signal handler active; post-exit native output not yet collected

- The uploaded log is from 0.5.64-debug on HONOR CRT-NX1 / Android 15 (API 35).
- It confirms one complete 394-file stage, readable base/_common.resources, valid Surface, ready=true and a non-zero native thread handle.
- The Activity records signalHandler=2. The isolated process still exits with reason=SIGNALED, reasonCode=2, status=6; there is no BFG_NATIVE_BACKTRACE, and Android provides no retained tombstone stream.
- The BFG output tailer is hosted in the process that receives SIGABRT. It may be killed before its next poll; the main process previously recorded the OS exit but did not recover the final private native output files.
- Version 0.5.65 adds bounded, symlink-checked, post-exit recovery of base/stdout.txt and base/stderr.txt from the most recent BFG profile session, correlated against the process exit timestamp. No native engine source or binary is modified.
- The actual aborting function is still undetermined. Do not mark BFG playable or alter the immutable native engine until the new post-exit output identifies the next failing startup stage.

## 2026-12-16 — OAgin 0.5.63 device result: SIGABRT; 0.5.64 enables Q3E backtrace capture

- The uploaded OAgin 0.5.63 log records `reason=SIGNALED`, `reasonCode=2`, `status=6` for the isolated `:doom3bfg` process. Signal 6 is `SIGABRT`; the system did not retain a process trace in this attempt.
- The log also confirms the duplicate-launch fix, complete 394-file staging, readable `base/_common.resources`, valid Surface, `Q3EJNI.init(ready=true)` and a non-zero native thread handle. The failure occurs after native-thread startup, before a confirmed renderer/menu/game-state.
- The pinned Q3E bridge only activates `setup_backtrace()` when `signalsHandler=2`; OAgin 0.5.63 passed 0. Version 0.5.64 now passes the named `SIGNAL_HANDLER_BACKTRACE=2` value.
- The Java callback parameter names/log labels are aligned to the native call contract: signal number, PID, TID, unwind-solution mask and frame list.
- This change is package-only. Reuse BFG #130 and all other immutable engine artifacts unchanged. It neither fixes nor claims to fix the actual SIGABRT. BFG remains `androidDeviceSmokeTested=false` pending a device run with a usable native backtrace and subsequent menu/gameplay validation.

## 2026-12-16 — OAgin 0.5.62 device log: staging fixed, native thread stops after AudioTrack callback listing

The uploaded log is from OAgin 0.5.62-debug on HONOR CRT-NX1 / Android 15 (API 35):

- The duplicate Play request is correctly rejected with `BFG_DUPLICATE_LAUNCH_IGNORED`; only one 394-file staging pass is observed.
- `BFG_GAME_DATA_READY` confirms `base/_common.resources` exists and is readable (80,383,351 bytes). The isolated Activity and valid 1080x1755 Surface are created.
- `libRBDoom3BFG.so` is present/readable (95,114,744 bytes). `Q3EJNI.init` returns `ready=true`, and the native thread receives a non-zero handle.
- Native stdout proceeds through the library path, game-data path, native event queue, pthread, game command and Q3E callback listing, then ends at `AudioTrack:`.
- No later BFG stdout/stderr, Activity heartbeat, output-file heartbeat, GLES renderer, first frame/menu, audio-ready or game-state callback is recorded. The main OAgin process remains alive and continues its library scan.

The log localizes the failure to the native thread's early startup after the Q3E callback listing begins, but it does not prove whether the process crashed, became unresponsive or remained alive with a blocked native thread. The last line is not sufficient evidence to blame the Android audio implementation.

## 2026-12-16 — OAgin 0.5.63 process-exit and tombstone diagnostics

- `BfgProcessExitReporter` runs in the main app process when MainActivity resumes; it does not depend on the isolated BFG process remaining alive.
- On API 30+, it queries `ActivityManager.getHistoricalProcessExitReasons` and filters the exact `<package>:doom3bfg` process. It logs reason code/name, status (including signal when signalled), PID, timestamp, importance, PSS/RSS and the system description.
- It also records whether the isolated BFG process is currently listed as running. This distinguishes a dead process from one still present when OAgin returns to the foreground, but is not by itself proof of a hang.
- When Android provides a trace stream, it is saved atomically to `OAgin/Logs/bfg-exit-trace-<timestamp>-<pid>.pb` (or app-private fallback) with byte length and SHA-256. API 31+ can provide a protobuf tombstone for a native crash; trace availability is not guaranteed because Android may have no retained trace.
- The reporter is diagnostic only. Use its captured reason/status and any trace before selecting a native/JNI/audio/renderer code correction. The immutable BFG #130 runtime is not rebuilt by 0.5.63.

## 2026-12-16 — OAgin 0.5.61 device log: BFG staging collision before native startup

The newly uploaded log is from OAgin 0.5.61-debug on HONOR CRT-NX1 / Android 15 (API 35). This attempt does **not** reach BFG JNI/native initialization:

- The app records two `GAME_LAUNCH_REQUEST` events for the same BFG profile.
- The first transfer reports 394 files / 8,107,693,409 bytes staged.
- The BFG Activity is handed off and starts, but immediately reports `BFG_GAME_DATA_INVALID`: `game-incoming/base/_common.resources` is missing/unreadable.
- The Activity exits before Surface creation, `Q3EJNI.init`, native thread startup, renderer, audio or game-state callbacks.
- A second `FILE_STAGING_START` and later `FILE_STAGING_COMPLETE` for the same profile appear around the Activity failure.

**Likely cause:** every BFG launch reuses the same persistent profile directory and unconditionally clears `game-incoming` before copying it again. Since the staging executor is single-threaded, a rapid second Play request can queue behind the first. The first request can start the isolated Activity, then the queued request clears the same directory while that Activity is validating its data. The log sequence is consistent with that race; it does not point to a BFG native engine failure.

OAgin 0.5.62 adds a main-process launch-in-progress guard before queueing BFG staging. Repeated Play requests for BFG are ignored while the shared profile staging directory is being prepared and handed to the Activity. The guard is released when the launch attempt fails or when the Activity request has been accepted. A regression test asserts that the guard runs before the executor can queue another clear/copy operation.

This is a Java-side staging/launch correction only. The immutable BFG native Release #130, GZDoom native Release 49753493713 and all other per-engine artifacts remain unchanged. BFG is still **not device-validated**; `androidDeviceSmokeTested=false`. The updated main-branch source also triggers a package-only 0.5.62 validation; that workflow must restore the immutable engine Releases without invoking native builders.

## Pinned source and native build evidence

- Android reference repository: glKarin/com.n0n3m4.diii4a
- Immutable source commit: 413a7b318078286ce5c4f2c4c1923491586999c1
- Engine line: RBDoom3BFG 1.4.0
- Source root: Q3E/src/main/jni/doom3bfg
- JNI/Android bridge: Q3E/src/main/jni/q3e
- Renderer: OpenGL ES 3 / Android EGL
- ABI / API: arm64-v8a / Android API 29
- NDK: 28.2.13676358
- Successful isolated build #125: https://github.com/Lacee5210/OAgin/actions/runs/49277208672
- Immutable native bundle: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49277208672
- Native inventory: libRBDoom3BFG.so, libq3eloader.so, libc++_shared.so

## 2026-12-16 — OAgin 0.5.60 device attempt: native thread starts, renderer not confirmed

The uploaded `oagin.log` for `0.5.60-debug` on HONOR CRT-NX1 / Android 15 (API 35) records:

- 394 game-data files staged, 8,107,693,409 bytes total.
- `BFG_GAME_DATA_READY`: `base/_common.resources` exists/readable, 80,383,351 bytes.
- `BFG_ACTIVITY_CREATED`, `BFG_Q3E_ACTIVITY_BOUND` and JNI callback registration completed with 37 methods.
- `BFG_NATIVE_PREINIT_COMPLETE`; valid 2388x1080 Surface.
- `BFG_NATIVE_INITIALIZATION_RESULT ready=true`.
- `BFG_NATIVE_OUTPUT_MONITOR_STARTED`, `BFG_NATIVE_THREAD_STARTED` with a non-zero handle.
- Native stdout contains only: `Load library`, the idTech4A++ data path, `using native event queue`, and `using pthread thread`.

The log then shows GZDoom's successful Activity preflight/hand-off but no later BFG lines. It does not record a renderer/GLES initialization result, first-frame/menu state, BFG audio callback, native backtrace, explicit native failure or BFG Activity destruction. This means the failure has moved beyond the former resource validator and JNI thread-creation stages, but the exact native startup failure remains undetermined. Do not label BFG working or rebuild the immutable native engine from this evidence alone.

The 0.5.61 diagnostic candidate adds:
- 10-second `stdout.txt`/`stderr.txt` existence, byte-size, modification-time and read-offset heartbeats.
- 10-second Activity/native-thread/surface/window-focus/lifecycle heartbeats and explicit window-focus transitions.
- Q3E game-state and audio callback status records.
- Forwarding of the Q3E `Backtrace` callback into `oagin.log`.

The next BFG run should remain on the Activity for at least 30 seconds before testing another engine. If it still stops, collect the new `oagin.log` and Android logcat for PID/tag `OAgin.DOOMBFG`, `OAgin-BFG`, `DEBUG` and `libc`. The app log alone cannot prove or rule out an Android native signal crash.

The native ARM64 bundle remains immutable BFG #130: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653. No BFG engine rebuild is part of 0.5.61.

## 2026-12-16 — BFG VFS-key semantics correction for 0.5.60

- The user's 0.5.59-debug log records a complete 394-file / 8,107,693,409-byte staging pass, then `BFG resource path contains an unsafe component` before the BFG Activity hand-off. No BFG native Activity was started on this attempt.
- The prior validator treated every index key as a host filesystem destination. This was the wrong abstraction: the pinned reader stores a key in `idStrStatic<256>`, converts backslashes to slashes and lowercases it; OAgin does not extract index entries to the host filesystem.
- The Java and Python validators now preserve the engine's VFS key bytes/normalization (including empty, non-UTF-8, traversal-looking and absolute-looking inert names). They still validate index/table size, record truncation, payload offsets/lengths and table overlap. Physical `base/` staging remains private, canonical-path confined and symlink rejecting; the engine's VFS rejects unsafe file read requests before table lookup.
- Added metadata-only regression cases for the VFS key semantics. No engine binary, native source or NDK configuration changes are involved.

## 2026-12-16 — false-positive BFG resource-table duplicate rejection (0.5.59)

## 2026-12-16 — false-positive BFG resource-table duplicate rejection

- The uploaded OAgin 0.5.58-debug device log shows that all 394 files (8,107,693,409 bytes) were staged successfully, then launch stopped before the BFG Activity hand-off with `Duplicate or case-colliding BFG resource path: newfonts/microgrammadbolext/48.dat`. This is a Java-side validation failure, not evidence of a native engine crash.
- Reviewed the exact pinned source at `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1`: `idResourceContainer::Init` normalizes names to lowercase and does not reject repeated keys; the old duplicate-search loop is commented out. The filesystem lookup resolves matching names from the container hash chain.
- Corrected `Doom3BfgResourceInspector` and `tools/doom3bfg_resources.py` to preserve duplicate/case-fold-equivalent resource keys; the 0.5.60 follow-up separates those in-memory keys from physical staging paths. Physical symlinks, truncated indexes, offset/length bounds and payload/table overlap checks remain enforced.
- Replaced the prior duplicate-rejection test with exact-duplicate and case-fold-equivalent acceptance tests, and added a packaging source-contract regression for the Java/Python inspectors. The resource-parser suite now has 14 metadata-only tests.
- Bumped the Android package to versionCode 67 / versionName 0.5.59. The package workflow restores the existing BFG #130 and Quake 4 #120 artefacts; it must not invoke either native engine builder. APK/DEX CI and the physical-device launch test are still pending.

## 2026-12-15 combined package run #589 — host-attestation check correction

- Package workflow [#589 / 49651494211](https://github.com/Lacee5210/OAgin/actions/runs/49651494211) restored all twelve immutable ARM64 runtime Releases plus the retained Xash3D payload and passed the full 13/13 native runtime matrix.
- The BFG native bundle passed its three-library ARM64/ELF64, JNI export, dependency closure and 16 KB PT_LOAD checks; all thirteen native manifests passed SHA-256 inventory attestation. The BFG #130 and Quake 4 #120 binaries were restored unchanged.
- The only failure was the package-time Java source contract expecting a non-synchronized audio callback signature. The actual host declares `public synchronized void init(int bufferBytes)`; the source attestation now checks that exact signature and the Python regression suite pins it.
- A package-only retry is queued as [#592 / 49653673251](https://github.com/Lacee5210/OAgin/actions/runs/49653673251). APK assembly, final DEX/ZIP alignment verification and release publication remain unconfirmed until that workflow completes.

## 2026-12-15 package-only run #593 — Java compile correction

- Package workflow [#593 / 49653789481](https://github.com/Lacee5210/OAgin/actions/runs/49653789481) restored all twelve immutable runtime Releases and passed the full 13/13 ARM64 native matrix, including the three BFG shared libraries, all native SHA-256 inventories, and BFG package-time host manifest promotion.
- Gradle failed at `:app:compileDebugJavaWithJavac` with two unresolved-symbol errors for `Doom3BfgRuntimeStatus` in `MainActivity.java`. The implementation class was present and the adapter import was already present; the launcher was missing only the status-class import.
- Added the missing `com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeStatus` import and extended `test_doom3bfg_packaging.py` to require the import and both call-site declarations.
- This is an app Java compilation failure, not a BFG native build failure. APK/DEX verification and Release publication were skipped. The next package-only workflow must prove the Java fix before APK readiness can be reported.

## 2026-12-15 source correction after package run #593 — missing status-class import

- The exact Gradle failure in package run [#593 / 49653789481](https://github.com/Lacee5210/OAgin/actions/runs/49653789481) was limited to two unresolved references to `Doom3BfgRuntimeStatus` in `MainActivity.java`. The app runtime-status class itself was present; only its import was missing.
- Added `import com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeStatus;` next to the BFG adapter import.
- Extended `tests/test_doom3bfg_packaging.py` to assert that the import exists and that the two expected status declarations remain in the launcher.
- Post-fix Python regression workflow [#734 / 49657799163](https://github.com/Lacee5210/OAgin/actions/runs/49657799163) passed all 377 tests (2 skipped) and shell syntax validation.
- The package attempt [#595 / 49657799267](https://github.com/Lacee5210/OAgin/actions/runs/49657799267) was cancelled by a subsequent source/documentation commit before Gradle could provide a result. It is not evidence that the import correction failed.
- The next package-only workflow must compile the corrected Java host, verify DEX/native/APK content and 16 KB ZIP alignment, then publish the versioned APK. No native engine needs rebuilding.

## Combined-branch native build and Release publication

- Integration-branch run [#128 / 49338246095](https://github.com/Lacee5210/OAgin/actions/runs/49338246095) compiled and verified the current native target but Release creation was blocked by HTTP 403 on the non-main branch.
- Main-branch isolated run [#129 / 49343089018](https://github.com/Lacee5210/OAgin/actions/runs/49343089018) repeated native compilation, verification and archive packaging, but the optional Actions artifact handoff exhausted the repository storage quota.
- **Final successful native handoff:** main-branch isolated run [#130 / 49367346653](https://github.com/Lacee5210/OAgin/actions/runs/49367346653) passed all steps, including native compilation, ELF/dependency/JNI-export/16 KB checks, legal-notice archive packaging and immutable Release publication.
- The current engine Release is [oagin-engine-doom3bfg-49367346653](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653). The uploaded archive is 34,339,809 bytes and GitHub reports digest `sha256:a1c36b44db0a73f4b708405bcf1c864d2edd16368baf2777efc8131ab3ec041e`.
- The per-engine workflow no longer depends on Actions artifact storage; the immutable main-branch Release is the durable handoff. The older Actions-artifact fallback remains only for historical runs.
- The artifact manifest now selects BFG run #130 / 49367346653 and retains Quake 4 run #120 / 49219816681. The package-only workflow must restore both Release assets without running either native builder.
- Package selector run [#445 / 49367290809](https://github.com/Lacee5210/OAgin/actions/runs/49367290809) ran before the manifest pin was added and skipped APK assembly. Python regression run [#475 / 49367273616](https://github.com/Lacee5210/OAgin/actions/runs/49367273616) passed 368 tests and shell syntax validation.
- `scripts/verify_doom3bfg_native.py` requires all three legal notices in the Android asset tree and validates their SHA-256 values before a native bundle can be attested or restored.
- The package workflow reinitializes Git metadata in the persistent self-hosted checkout, explicitly fetches `$GITHUB_SHA`, and verifies its tree object before sparse checkout.


The previous #125 run was executed from the BFG source branch, before the combined branch received the new importer/license-asset changes. The combined branch must run its own BFG-only workflow and publish a fresh immutable asset before its new build pipeline is considered validated. The earlier #125 result remains valid evidence for the pinned native source/build design; it is not evidence that the copied pipeline has run successfully on the combined branch.

## Combined branch source integration

- [x] Preserve Quake 4 / openQ4 from the Quake 4 development line.
- [x] Add the doom3bfg-runtime module and its manifest/Gradle configuration.
- [x] Add the OAgin-owned Doom3BfgActivity and Q3E Java host source in the com.oagin.doom3bfg.runtime namespace.
- [x] Add app-side BFG adapter, launch plan, resource inspector, installer and fail-closed runtime status classes.
- [x] Pin the upstream BFG source import and separate it from the native compile step.
- [x] Add an isolated doom3bfg selector to the per-engine workflow; packaging is not selected by this single-engine job.
- [x] Register BFG in the one-engine build dispatcher with its own NDK 28.2.13676358; Quake 4 remains on its independent NDK 30 configuration.
- [x] Relocate Q3E JNI export names and SDL Java lookup package paths to OAgin namespaces in the pinned-source preparation step.
- [x] Add source checks for the pinned commit, SDL static linkage/export, OpenAL/Oboe static linkage and OAgin JNI namespace.
- [x] Copy LICENSE.md, LICENSE_EXCEPTIONS.md and README.md into the BFG Android asset tree and checksum those assets in the manifest.
- [x] Register the BFG adapter and connect the catalogue/profile Play path on `main`.
- [x] Stage the complete BFG `base/` tree into private profile storage and validate the `.resources` containers.
- [x] Capture Activity/JNI/surface milestones and forward native stdout/stderr into the OAgin log.
- [ ] Pass the new combined package-only Gradle/DEX/APK verification with package-time host manifest attestation.
- [ ] Run a real ARM64 Android smoke test covering GLES context creation, title/menu, audio, touch/keyboard input, pause/resume, campaign start and save/load.
- [ ] Keep `androidDeviceSmokeTested` false until that physical-device test is recorded.

## CI findings and corrections

- Previous combined package snapshot [49295336755](https://github.com/Lacee5210/OAgin/actions/runs/49295336755) passed the 13-runtime ARM64 package matrix before the latest Activity/JNI source update. It restored Quake 4 #120 and BFG #125 assets without rebuilding those native engines.
- Workflow [49337057762](https://github.com/Lacee5210/OAgin/actions/runs/49337057762) stopped in the clean-source Python regression gate. The missing executable NDK readelf helper, Gradle packaging assertion and obsolete publisher CLI expectation were corrected. A later suite [49340035489](https://github.com/Lacee5210/OAgin/actions/runs/49340035489) then caught one stale assertion that expected clone --no-checkout; the package workflow had deliberately moved to clean Git metadata plus exact-SHA fetch/tree verification. The corresponding test was updated to assert the safer approach. The latest PR regression run is required before merge.
- Main-branch isolated run #130 has now published the refreshed BFG Release, and `.oagin-engine-artifact-runs.json` pins that successful run ID. The package-only workflow restores BFG #130 plus Quake 4 #120 and the other pinned engine artifacts; it must not invoke any native builder.


### 2026-12-14 package workflow #447 regression correction

- Package workflow [#447 / 49376352144](https://github.com/Lacee5210/OAgin/actions/runs/49376352144) successfully validated the 12 pinned isolated engine run IDs, including Quake 4 #120 and BFG #130.
- The packaging job then stopped at `Run clean-source regression suite before restoring native artifacts`, before SDK installation, artifact restoration, Gradle/DEX work or APK assembly. The suite ran 368 tests: 367 passed, 1 failed, 2 were skipped.
- The sole failure was `test_package_restores_q4_and_bfg_releases_without_running_native_builders`: its old assertion expected `doom3bfg` to remain null. That assertion was obsolete after the successful immutable BFG Release #130 was added to `.oagin-engine-artifact-runs.json`; the observed manifest value `49367346653` was correct.
- Corrected the package regression test to require `quake4=49219816681` and `doom3bfg=49367346653`. This is a test expectation correction only; no native engine source, binary, NDK configuration or build cache is changed.
- The next package-only workflow must pass the clean-source regression gate before restoring the two existing Release assets and performing Gradle/DEX/APK verification. Neither Quake 4 nor BFG should be rebuilt.


### 2026-12-14 Gradle Java-host compile failure #448

- Package workflow [#448 / 49377363052](https://github.com/Lacee5210/OAgin/actions/runs/49377363052) passed artifact selection, the clean-source regression suite, Android SDK/NDK installation, restoration of all 12 engine bundles, the complete 13-engine native matrix, SHA-256 attestation and GZDoom asset verification.
- APK assembly then failed in `:doom3bfg-runtime:compileDebugJavaWithJavac` before DEX/APK output. Javac reported 26 diagnostics, all explained by five source issues: wrong `KeyCodesD3BFG` package import; missing `Doom3BfgActivity` import in `Q3ECallbackObj`; wrong `InputMethodManager` package; using `AudioTrack.AUDIO_SESSION_ID_GENERATE` instead of `AudioManager.AUDIO_SESSION_ID_GENERATE`; and an undeclared `mouseButtons` state in `Doom3BfgActivity.EngineInputSink`.
- Corrected the keycode import to `com.oagin.doom3bfg.runtime.keycode`, imported the BFG Activity into the callback class, corrected the Android API imports/constant, and moved mouse-button transition state into the input sink that uses it. Removed the unused duplicate mouse-button field from `Q3ECallbackObj`.
- Added a targeted Python source-contract regression test for these Java package/API/state declarations. No native `.so`, engine artifact, NDK configuration or engine run ID was changed. Quake 4 remains #120 and BFG remains #130.
- A fresh package-only run must now repeat the Java compile, merge DEX, verify the final APK native inventory/hashes and 16 KB ZIP alignment, and publish the versioned APK. The failed #448 run did not produce an APK.

### 2026-12-14 package run #449 — self-hosted disk exhaustion

- Package workflow [#449 / 49379628231](https://github.com/Lacee5210/OAgin/actions/runs/49379628231) passed the clean-source regression suite, Android SDK/NDK setup, restoration of all 12 independently built engine artefacts, the complete 13-engine ARM64 matrix, SHA-256 attestation and GZDoom asset verification.
- Gradle reached `:app:compressDebugAssets` and failed while packing its task output: `java.io.IOException: Nincs több hely a lemezen` (no space left on device). The same log shows 9.9 GiB free at job start with 98% filesystem utilisation, falling to 70 MiB free at job end.
- The #449 host failure is not a native compiler, BFG Java/JNI, Quake 4 or artifact-verification failure. The Java-host fixes from commit `ee5a2680ea230814c9a7c46ab729ae71c2d456b9` compiled far enough for Gradle to reach asset compression; the APK was not completed or verified.
- The package workflow now cleans only upstream source/staging directories after their last use and before Gradle; it enforces a 4 GiB free-space floor and invokes Gradle with `--no-build-cache`. Android SDK/NDK, Gradle dependency caches, native runtime payloads, and all per-engine CMake/Ninja caches remain intact.
- Neither Quake 4 #120 nor BFG #130 is rebuilt during the retry. Once packaging passes, the remaining mandatory gates are APK/DEX, native hash inventory, 16 KB ZIP alignment and Release upload.


## Native verification record

- [x] Pin the exact RBDoom3BFG source commit.
- [x] Verify the Android GLES-only CMake path with Vulkan excluded.
- [x] Configure static/PIC SDL2 and link SDL2-static; force-retain the SDL_Android_GetAPI dynamic export required by Q3E.
- [x] Configure static OpenAL Soft, Oboe and Q3E backtrace helper.
- [x] Disable unrelated game families for the dedicated BFG build.
- [x] Build the BFG engine and Q3E loader for arm64-v8a in the previous isolated run.
- [x] Verify ELF64, little-endian AArch64, ET_DYN, expected SONAME inventory and dependency closure.
- [x] Verify required defined dynamic symbols and 16 KB PT_LOAD alignment in the previous isolated run.
- [x] Re-run the BFG-only native build from the combined main branch in run #130 and publish the license-complete immutable Release.
- [x] Re-verify the copied importer, preparation and native verifier in main-branch isolated CI run #130.
- [x] Pin `doom3bfg=49367346653` in `.oagin-engine-artifact-runs.json`; preserve Quake 4 run #120 unchanged.
- [ ] Complete the package-only APK/DEX verification using both immutable engine Releases.

## Game-data and resource-format gates

- [x] Inspect the BFG resource format in the pinned C++ reader: RESOURCE_FILE_MAGIC = 0xD000000D.
- [x] Add the read-only developer validator at tools/doom3bfg_resources.py.
- [x] Add synthetic metadata-only test coverage for endian layout, corrupt/truncated headers and tables, path traversal, duplicate/case-fold-equivalent records (accepted to match the pinned reader), invalid payload ranges and symlink input.
- [ ] Re-run the 14 resource-parser regression cases and the complete package regression suite on the current combined branch and record the successful CI run.
- [ ] Confirm the mandatory BFG retail archive set against a legitimately owned installation and the engine startup path.
- [ ] Validate an entire base/ directory regardless of parent directory name and distinguish BFG .resources from original DOOM 3 .pk4 data.
- [ ] Verify runtime staging preserves the full required base/ tree, including nested maps/ resources, and uses separate writable save/config/log directories.
- [ ] Keep all commercial BFG game data out of source, native Release assets and APKs.

## Android host, APK and device gates

- [x] Add OAgin-owned Activity and Q3E Java host source with an isolated :doom3bfg process declaration.
- [x] Add the touch-control view connection in the Activity source.
- [ ] Compile doom3bfg-runtime together with the app on the current combined branch.
- [ ] Verify final DEX contains the relocated OAgin Q3E/SDL classes and no stale com.n0n3m4.q3e classes.
- [ ] Compare every native Q3E GetMethodID lookup with the Java callback surface and verify all native exports after the combined-branch build.
- [ ] Assemble and validate a fresh combined APK containing Quake 4 and the current BFG artifact; check DEX, native hashes, DT_NEEDED closure, APK compression/extraction and 16 KB ZIP alignment.
- [ ] Record a real ARM64 Android device test: Activity startup, GLES3 renderer, sound, touch input, keyboard, pause/resume, title/menu, campaign load and save/load.
- [ ] Keep multiplayer, external mods and the playable launcher entry disabled until separately implemented and tested.

## Release rule

The BFG catalogue entry must remain fail-closed until the native artifact, Java/JNI host, complete game-data contract, APK and target-device gates all pass. Original DOOM 3 / RoE continues to use :dhewm3-runtime; neither it nor Quake 4 is rebuilt as part of BFG-only work.


## 2026-12-19 — latest Core #50529736283 installed; process activation pending

- Isolated BFG-only workflow #50529736283 succeeded and published the immutable ARM64 Core oagin-engine-doom3bfg-50529736283.
- The new device log records ENGINE_CORE_INSTALL_COMPLETE for build 50529736283 at 20:51:20. The next launches at 20:53:19 and 20:55:39 were rejected by Doom3BfgCoreLoader with: A newer DOOM 3 BFG Core is installed. Restart OAgin to activate it.
- These attempts still referenced the cached older Core #50504228365 because OAgin's main process had not been restarted after installation. They are not a device test of Core #50529736283. The app-only artifact manifest now points doom3bfg to run #50529736283.
- No further BFG native build is needed for the 0.5.82 package. Restart OAgin after installing the app/Core, then retest title/menu, renderer, audio, input and pause/resume.

## 2026-12-20 — SDL Java initializer JNI return-type correction

The supplied HONOR CRT-NX1 / Android 15 log for installed BFG Core #50529736283 confirms that the game-data stage (394 files), BFG Core verification/loading, JNI callback registration, Q3E PreInit, render Surface, early stdout/stderr redirection and `GetIDTechAPI` interface validation all complete. The native process exits with `SIGABRT` / status 6 after `OAGIN_BFG_INIT_PHASE=SDL_INIT_BEGIN` and the SDL log line `SDL2 API found!`; `SDL_INIT_COMPLETE` is never reached.

The pinned Q3E source at commit `413a7b318078286ce5c4f2c4c1923491586999c1` was traced through `q3esdl2.c::Q3E_InitSDL()`. The Java method `Q3ESDL.InitSDL()` has JNI signature `()V`, but upstream invoked it using `CallStaticObjectMethod`, which is the wrong JNI return-type entry point. This is a concrete JNI contract defect at the exact failing initialization boundary and is the leading explanation for the Android abort. The same function previously had no checks for a missing Java class/method or a pending Java exception.

The BFG-only source-preparation patch now:

- invokes `Q3ESDL.InitSDL()` with `CallStaticVoidMethod`, matching its `()V` signature;
- validates the Java class, method ID and pending-exception state before/after the call, logging and returning an error instead of continuing with an invalid SDL bridge;
- validates the required SDL Android interface callbacks and reports distinct API-table, native-JNI and Java-bridge milestones;
- changes `Q3E_InitSDL` to return a status and makes `Q3EJNI.init` fail cleanly if SDL setup fails;
- extends the source verifier and `tests/test_doom3bfg_build.py` so the incorrect object-return call cannot regress.

The new immutable native bundle must be produced by the isolated workflow with `engine=doom3bfg` and NDK `28.2.13676358`. **No Quake 4, GZDoom or other Core is selected or rebuilt.** The current #50529736283 Core remains immutable and is not modified in place. The missing `libxunwind.so` message explains why the native backtrace is unavailable; because execution proceeds past backtrace setup and reaches SDL initialization, it is not treated as the proven SIGABRT cause.

This source/CI correction is not physical-device confirmation. Keep `androidDeviceSmokeTested=false` until the replacement Core is installed, OAgin is fully restarted, and BFG reaches the title/menu with GLES rendering, audio, touch/controller input and pause/resume verified.

## 2026-12-20 — SDL JNI correction regression gate passed

- Pull request [#39](https://github.com/Lacee5210/OAgin/pull/39) merged as commit `08108bbe2572e7be4648d6594a75a7d43af871be`.
- PR regression workflow [#1129 / 50658777686](https://github.com/Lacee5210/OAgin/actions/runs/50658777686) passed on the self-hosted Linux runner. The complete Python regression suite, Android app JVM unit tests / Java-Kotlin compile and shell syntax checks all completed successfully.
- The follow-up isolated workflow [#50660202311](https://github.com/Lacee5210/OAgin/actions/runs/50660202311) selected exactly one build target: `doom3bfg`, ARM64, NDK `28.2.13676358`; its build job is queued behind the merge-triggered package workflow. The package marker is now `engine=doom3bfg`, so no other native engine is selected.
- No native build success or device launch result is asserted here. The BFG-only run must pass source preparation, native compile, ELF/dependency/16 KB verification, archive checksum and immutable Core Release publication before the new Core can be installed and tested.

## 2026-12-20 — first SDL JNI Core retry stopped at source patch preparation

- Isolated BFG-only workflow [#50660202311](https://github.com/Lacee5210/OAgin/actions/runs/50660202311) passed repository checkout, Git LFS materialization, host/JDK/NDK setup and the complete project regression gate.
- The build stopped in `scripts/prepare_doom3bfg_source.py` before CMake/Ninja compilation. The exact upstream `q3esdl2.c::Q3E_InitSDL()` patch anchor omitted an inert `Q3E_SDL_SetHint` comment and a whitespace-only line present in the pinned source, so the idempotent preparer correctly refused to apply an incomplete match.
- No native engine compiler ran and no replacement Core Release was created. The previous BFG Core, Quake 4, GZDoom and every other engine artifact remain unchanged.
- Corrected the BFG-only patch anchor to include the pinned comment and whitespace-only source line, and extended `test_q3e_sdl_init_uses_matching_void_jni_dispatch_and_reports_failures` to guard the anchor. The next retry still selects only `doom3bfg` with NDK `28.2.13676358`.

## 2026-12-20 — corrected SDL JNI Core built and published

- The isolated BFG-only workflow [#50660928840](https://github.com/Lacee5210/OAgin/actions/runs/50660928840) completed successfully on the self-hosted ARM64 build pipeline. The selected engine matrix contained only `doom3bfg`; NDK `28.2.13676358`, ABI `arm64-v8a`.
- The build-before-compile project regression gate passed. Pinned upstream source preparation and the BFG source verifier passed, including the corrected `Q3ESDL.InitSDL()V` JNI dispatch using `CallStaticVoidMethod`, JNI exception checks and explicit SDL initialization status propagation.
- Ninja completed all **1101/1101** native build steps. The native verifier accepted all three BFG ARM64 shared libraries and confirmed ELF64/AArch64, dependency closure, required defined dynamic symbols and **16 KB PT_LOAD alignment**.
- The strict release archive and SHA-256 sidecar were verified and published as the immutable Core [`oagin-engine-doom3bfg-50660928840`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50660928840). Archive: `OAgin-ARM64-doom3bfg-50660928840.tar.gz`, 34,347,007 bytes; GitHub asset digest: `sha256:2c0588b0ad2e552a0fdfa44e420f18881d857c0f156253e78408719fa3c69229`. The matching `.sha256` sidecar is included in the Release.
- `.oagin-engine-artifact-runs.json` now pins `doom3bfg=50660928840`; all other engine run IDs were preserved. No other native engine was rebuilt. The merged APK was not rebuilt in this isolated workflow, and no APK publication is claimed.
- **Status at publication time:** physical-device validation was still pending. This was superseded by the user's 2026-12-20 working confirmation, recorded in the final section below.

## 2026-12-20 — user-confirmed physical-device operation (Core #50660928840)

**Current status: WORKING — user-confirmed on a physical Android device.**

On 2026-12-20 the user confirmed that DOOM 3 BFG Edition now launches and works in OAgin. This is a physical-device result reported by the user; it is distinct from the successful CI build and Core publication. It supersedes the earlier "device validation pending" status recorded when Core #50660928840 was first published. The current immutable Core is [oagin-engine-doom3bfg-50660928840](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50660928840); earlier BFG Core builds, including #50234604313 and #50529736283, are historical and must not be used as the current validation reference.

The released Core contains the isolated ARM64 RBDoom3BFG 1.4.0 runtime. Its SDL startup correction now calls the Java Q3ESDL.InitSDL() method with the matching JNI CallStaticVoidMethod API because the Java method returns void (()V). The native bridge also checks JNI class/method resolution and exceptions, validates SDL callbacks and propagates controlled initialization failure. The BFG-only build used NDK 28.2.13676358, completed all 1101 Ninja steps, and passed the three-library ELF64/AArch64, dependency-closure, dynamic-export and 16 KB PT_LOAD alignment checks. The immutable archive SHA-256 is 2c0588b0ad2e552a0fdfa44e420f18881d857c0f156253e78408719fa3c69229.

**Scope of the device confirmation:** the user reports that the game now works. No separate itemized result was supplied for audio quality, every touch/controller mapping, pause/resume, campaign completion, save/load or long-duration stability. Those should remain separate follow-up coverage items rather than being inferred from the general working confirmation.

**Build isolation:** the correction rebuilt and published only doom3bfg. Quake 4, GZDoom and every other engine artifact remained pinned to their existing successful builds. The BFG workflow was Core-only; it did not rebuild or publish a new APK. An already compatible OAgin APK obtains the engine payload through the CORES store.

**Manifest note:** the Core's CI-generated provenance manifest records build/package facts. Its androidDeviceSmokeTested field is not updated retroactively by a user report, because the CI workflow cannot attest an external device session. The user-confirmed device result is recorded in this validation document and must be treated as the current device status.
