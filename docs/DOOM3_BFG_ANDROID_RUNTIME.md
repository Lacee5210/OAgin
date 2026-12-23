> **OAgin 0.5.94 menu pointer routing correction — 2026-12-23:** the pinned RBDoom3BFG native `GetIDTechAPI` deliberately leaves `mouseEvent = NULL`; consequently, Java `Q3EJNI.PushMouseEvent()` menu coordinates had no native callback to consume them. The Activity input sink now maps the touch overlay's absolute coordinates into the render-surface coordinate space, tracks a virtual cursor and forwards movement deltas through the implemented `Q3EJNI.PushMotionEvent()` / `motionEvent` callback. Click transitions remain native `K_MOUSE1`/`K_MOUSE2` key events. This is a Java-host-only correction: the already verified DOOM 3 BFG Core is reused without a native rebuild. Physical-device menu click verification remains pending.

# DOOM 3 BFG Edition Android runtime — OAgin integration design

## 2026-12-19 — BFG 0.5.81 native early-init Core built and published

The isolated workflow [#50504228365](https://github.com/Lacee5210/OAgin/actions/runs/50504228365) selected only the `doom3bfg` engine. Its 510-test project regression gate passed (2 skipped); the pinned Q3E source-preparation and source-verifier checks passed; the NDK 28.2.13676358 native build linked all 1101/1101 steps; all three resulting ARM64 libraries passed ELF64/AArch64, dependency closure, defined dynamic-symbol and 16 KB `PT_LOAD` checks.

Published immutable Core: [oagin-engine-doom3bfg-50504228365](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50504228365). Archive SHA-256: `3427f5e320ecdd8bcdf4dde4a07f8099dd6059381d3516c6259beb6bcf51fda2`.

This Core moves Q3E stdout/stderr output creation before environment/backtrace/engine loading and checks the `GetIDTechAPI` dynamic symbol and required engine callbacks. It is intended to expose the next native initialization boundary and to turn a missing interface into a controlled initialization error. The latest failing device log used previous Core #50234604313; there is no device test yet for #50504228365. Keep BFG gameplay unverified until the updated Core is installed with OAgin 0.5.81 and the game reaches the renderer/title screen with working audio and input.

Only BFG was rebuilt. Existing FTEQW #49090407738 and every other native engine artifact remain unchanged.


## 2026-12-18 — JNI load fix released; user confirms DOOM 3 BFG works

The isolated BFG-only ARM64 build [#183 / 50234604313](https://github.com/Lacee5210/OAgin/actions/runs/50234604313) completed successfully. Its source verifier explicitly passed `SDL JNI_OnLoad returns the Android-supported JNI_VERSION_1_6`; the native linker completed all 1101 build steps and the final verifier accepted all three ARM64 libraries, their dependency closure, defined dynamic exports and 16 KB PT_LOAD alignment. The immutable Core was published as [oagin-engine-doom3bfg-50234604313](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50234604313), archive SHA-256 `470df603fb5fc2ec02947f12337270d6a2158204613248bb39bb989fa2ba0def`.

The user subsequently confirmed that DOOM 3 BFG Edition now starts and works on the target device. This is a user-reported physical-device result; CI independently verifies the native build and Core packaging, but does not emulate gameplay. The previous Core `50082097988` remains the known defective JNI build and should not be installed.

The repository's combined-package artifact pin now selects BFG run `50234604313`; Quake 4 remains pinned to `49219816681` and all other engines retain their existing immutable run IDs. This was an isolated BFG native rebuild; the APK package job was deliberately skipped and no other engine was recompiled.


## 2026-12-18 — SDL JNI_OnLoad rejection fixed in the BFG source pipeline

The latest HONOR CRT-NX1 / Android 15 device log proves the current Core fails before the engine starts: all 394 user game-data files (8,107,693,409 bytes) are staged, the BFG Activity is created, then Android rejects `libRBDoom3BFG.so` with `Bad JNI version returned from JNI_OnLoad ...: 0`. Repeated Play attempts are poisoned by Android's prior failed native-load record; they do not represent separate engine failures.

The pinned upstream SDL2 source at `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1` defines `SDL_android.c::JNI_OnLoad()` as `return 0;`. OAgin statically links SDL2 into `libRBDoom3BFG.so`, so that upstream function becomes the engine library's JNI load callback. Android requires a supported `JNI_VERSION_*` value; zero is invalid.

The BFG-only source-preparation script now patches that exact pinned function to return `JNI_VERSION_1_6`, explicitly marks unused parameters, and fails if the SDL Android source file is absent or the expected patch anchor changes. The BFG source verifier parses the function body and rejects both a missing `JNI_VERSION_1_6` return and the old `return 0;`. A dedicated regression test covers the new source-preparation/verifier contract.

The defective immutable Core `oagin-engine-doom3bfg-50082097988` cannot be repaired on an already-installed device; a new **BFG-only ARM64 Core build** is required. The build remains isolated to `doom3bfg` with NDK `28.2.13676358`; no other engine artifact is selected or rebuilt. CI success will establish source/build/package integrity only. Keep `androidDeviceSmokeTested=false` until the new Core loads on the HONOR device, reaches the title/menu and confirms renderer, audio and input.


## 2026-12-19 — OAgin 0.5.80 early-init diagnostics after SIGABRT

The latest HONOR CRT-NX1 / Android 15 log again shows the installed BFG Core `50234604313` loading successfully and the Java host completing callback registration, Q3E pre-init, game-data validation and Surface creation. The native initializer is then invoked; Android records an isolated `:doom3bfg` process exit with `reason=SIGNALED`, `status=6` (SIGABRT). The old output collector found no recent `stdout.txt` / `stderr.txt`, so the failing native component is not established.

The OAgin 0.5.80 app-side diagnostic correction now removes stale output files before each attempt, starts the monitor before `Q3EJNI.init()`, logs BFG staging/adapter/runtime/Activity phases and improves main-process post-exit candidate selection. If Q3E creates output files before aborting, their final lines should now be preserved. The final BFG attempt in the supplied log only shows staging completion and lacks an Activity hand-off; this remains a separate unresolved Java launch boundary.

No BFG native source or Core was rebuilt. Reuse build #50234604313. Only select a BFG-only native rebuild after the new device output/backtrace identifies a native source defect.

## 2026-12-19 — 0.5.81 Q3E early-abort capture and loader guard

The latest device log from OAgin 0.5.80 shows that the BFG Core #50234604313, Activity, Q3E callback registration, PreInit, game-data validator and Surface all succeed. The process then exits with SIGABRT/status 6 during `Q3EJNI.init()`, before native `stdout.txt` or `stderr.txt` exist.

The pinned Q3E JNI implementation was inspected: it called `loadLib()` and `INIT_SDL()` before `Q3E_RedirectOutput()`. Therefore, the previous Java monitor started early but the files it watched were not created until after the most failure-prone loader stages. The loader also used `dlsym("GetIDTechAPI")` without checking `dlerror()` or the returned function pointer before calling it.

The OAgin 0.5.81 BFG source preparation adds `Q3E_RedirectOutputAt(game_data_dir)` before `Q3E_InitEnvKey()`, signal/backtrace setup and engine loading. It records each startup boundary to the early files and Android logcat. `loadLib()` now validates the `GetIDTechAPI` function pointer and all required API callbacks before calling or storing them. A missing interface is reported as a controlled initialization failure, not an unchecked function-pointer call.

The existing BFG Core is immutable; only the BFG ARM64 native build is selected for this source change. No FTEQW or other engine is rebuilt. This is a startup diagnostic/loader-safety correction, not yet a claim that the game renders. Device verification remains pending.

## Status

## OAgin 0.5.70 — Core activation cache and corrected BFG shader payload

The user-reported 0.5.69 screen showed a detected `DOOM 3/base/_common.resources` signature but still displayed “DOOM 3 BFG Engine Core is not installed”. The launcher caches engine readiness once at application startup. Core installation updates the app-private active Core pointer while MainActivity can remain alive; the in-memory readiness snapshot was not invalidated. A scan already in flight could also complete after activation and write back the older “not installed” status.

OAgin 0.5.70 invalidates the engine-status cache after the Core installer returns a successfully activated `InstalledCore`, forces a background status inspection, and uses a monotonically increasing generation number to discard a pre-install scan that finishes later. Install success/failure, cache invalidation, superseded scans and the refreshed cache generation are recorded in `oagin.log`. Launch remains fail-closed until the new inspection returns.

The uploaded 0.5.69 log independently proves a native GLES shader failure after BFG staged its game data and initialized JNI. Linking `builtin/lighting/ambient_lightgrid_IBL` failed with a float/int arithmetic mismatch. The renderer uses the generated `cg_renderprogs[]` array in `RenderProgs_embedded.h`, so correcting loose HLSL alone did not update the shader text shipped in the old BFG Core.

The BFG-only preparation now regenerates the embedded header from the pinned HLSL manifest. Two source-encoding safeguards are required because some pinned legacy inputs contain Windows-1252 bytes: HLSL files are decoded as UTF-8 with a deterministic Windows-1252 fallback, and the previous generated header is compared/replaced as raw bytes instead of being decoded before overwrite. Generated output is always UTF-8. Regression tests cover both the raw `0xB7` legacy source byte and replacement of a legacy-encoded existing header, plus the generated C++ escaped newline format.

Only the DOOM 3 BFG ARM64 Core was selected for native recompilation. [BFG-only workflow #50082097988](https://github.com/Lacee5210/OAgin/actions/runs/50082097988) passed and published [Core release oagin-engine-doom3bfg-50082097988](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50082097988). The non-BFG engine run IDs remain unchanged.

OAgin [0.5.70 stable Final Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.70) is published. Its [ARM64 APK](https://github.com/Lacee5210/OAgin/releases/download/v0.5.70/OAgin-v0.5.70-Android-ARM64-debug.apk) passed the application regression suite and combined APK/native manifest/checksum/16 KB verification workflows. MainActivity now invalidates its runtime readiness cache after Core activation and rejects pre-install scan results.

The new Core and app package are CI-verified, but they are not yet physical-device smoke-tested. Do not mark BFG gameplay as device-confirmed until the game reaches the menu and renders on the target device; audio and touch/input must also be checked.

## Core Store distribution boundary — 2026-12-17

**New shader-corrected Core published:** [oagin-engine-doom3bfg-50082097988](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50082097988). The ARM64 build passed three-library AArch64/ELF64, dependency, required symbol-export and 16 KB alignment checks. Archive SHA-256: `dd6e1c638f44ba15ede40af0979ae946d7834a4ed23a91c08eb9081a9436693b`. Only this engine's artifact was rebuilt.

The DOOM 3 BFG ARM64 engine is distributed only as the `doom3bfg` Engine Core through OAgin's existing CORES tab. The base APK retains the Java Activity/JNI host and touch/input integration, but its BFG module contributes no `jniLibs` or `assets`. In particular, `libRBDoom3BFG.so`, `libq3eloader.so` and the BFG native provenance manifest must not appear in the APK.

The Core Store installs the versioned Core under app-private `files/oagin/engine-cores/doom3bfg/` storage. The separate `:doom3bfg` process validates the active Core metadata and native SHA-256 inventory, loads the packaged libraries in dependency order, and only then initializes Q3E JNI. The Q3EJNI Java declaration intentionally has no `System.loadLibrary()` static initializer; the engine is not shipped with the launcher.

When no valid BFG Core is installed, OAgin must keep the game launch disabled and direct the user to the CORES tab. User-provided commercial game data continues to be staged separately into the profile's private `base/` directory and is never part of a Core archive. Native packaging success is not physical-device gameplay validation.


## 0.5.67 BFG-only shader resource correction — regenerate the embedded GLES programs

The 2026-12-17 OAgin 0.5.66 device log confirms that game-data staging, JNI initialization, the native thread and GLES 3.0 context all succeed. Startup then fails while linking `builtin/lighting/ambient_lightgrid_IBL`: the GLES compiler reports `0:162: S0001: Type mismatch in arithmetic operation between 'float' and 'int'`, followed by the missing-fragment-shader error and SIGABRT/status=6.

The pinned upstream HLSL source `base/renderprogs/builtin/lighting/ambient_lightgrid_IBL.ps.hlsl` already has explicit float casts for the relevant light-grid arithmetic. The runtime renderer does not load that loose file as its built-in resource. `RenderProgs_GLSL.cpp` resolves the shader from the static `cg_renderprogs[]` array generated into `neo/renderer/RenderProgs_embedded.h`. That generated header still contained older, uncast expressions.

Upstream `neo/premake4.lua` documents `premake4 embed` as a required pre-release step. OAgin's import/build preparation had not run this step after the source HLSL was corrected, so the prior successful ARM64 native build still embedded stale shader code.

The isolated fix adds `scripts/embed_doom3bfg_renderprogs.py`, which reads the upstream `base/renderprogs/_manifest.lua` and deterministically regenerates the embedded header from every listed HLSL source. `scripts/prepare_doom3bfg_source.py` runs the generator before CMake/Ninja starts, then records the output SHA-256 and generator identity in the BFG runtime manifest. `scripts/verify_doom3bfg_source.py` checks the corrected light-grid expressions in both the HLSL source and generated header, rejects the stale forms, and verifies the manifest checksum. Regression tests exercise the generator, idempotency, and source-change regeneration.

The follow-up build is **BFG-only** on the pinned NDK 28.2.13676358 / arm64-v8a toolchain. Reuse Quake 4 #120, GZDoom and every other immutable engine build unchanged. A successful native compile still does not equal a successful game launch: keep `androidDeviceSmokeTested=false` until the new APK reaches the BFG renderer/title menu and demonstrates audio, input and sustained gameplay on the target device.


## 0.5.66 Q3E argv[0] correction — preserve fs_basepath at startup

The pinned Q3E `ParseCommandLine()` routine copies tokens from the Java command string directly into `argv`; it does not synthesize an executable-name element. The RBDoom3BFG Android entry point in `neo/sys/android/android_main.cpp` uses the conventional C/C++ `argv[0]` contract and calls `common->Init(argc - 1, &argv[1], NULL)`. Thus the first command token is intentionally discarded by the engine entry point.

Before 0.5.66, OAgin's command began with `+set fs_basepath "<gameRoot>"`. The engine therefore lost both that first `+set` and its path. Q3E also sets its current working directory to the supplied game subdirectory (`gameRoot/base`). The BFG-specific `neo/sys/posix/posix_main.cpp` implementation of `Sys_DefaultBasePath()` checks the executable directory for a `base/` child, then checks the current working directory for a `base/` child. In OAgin's layout the latter would be `gameRoot/base/base`; if it is absent, `neo/framework/Licensee.h` returns the Android hard-coded fallback `/sdcard/diii4a/doom3bfg`. `neo/framework/FileSystem.cpp` then loads `default.cfg` and calls `common->FatalError("Couldn't load default.cfg")` if the file cannot be found. The discarded `fs_basepath` therefore left BFG pointed away from the staged game data.

OAgin 0.5.66 starts the command string with the harmless token `doom3bfg`, then emits the existing startup cvars. Once RBDoom3BFG discards `argv[0]`, the complete `+set fs_basepath`, `fs_savepath`, `fs_cdpath` and `fs_game` settings remain. The app-side regression suite now checks that ordering.

No BFG native source/library or other engine artifact changes in this package-only correction. The fix is source-verified but not yet confirmed on the physical device; do not mark BFG as device-tested until it reaches the renderer/title menu and sustains gameplay.

## 0.5.65 post-exit recovery — preserve native output after the isolated process is killed

The 0.5.64 HONOR CRT-NX1 / Android 15 log proves the Activity passes signalHandler=2, but the isolated process still exits with SIGNALED/status=6. The shared log has no BFG_NATIVE_BACKTRACE. A key diagnostic gap is that BfgDiagnostics.NativeOutputMonitor runs inside :doom3bfg; an abrupt signal death stops the monitor before its next 1-second poll can forward the final native output files.

OAgin 0.5.65 extends the main-process BfgProcessExitReporter. After Android reports a new BFG process exit, it locates the latest profile session under the fixed private root files/oagin/runtime-staging/doom3bfg_doom3bfg/<profile>/game-incoming/base, rejects symbolic-link or out-of-root paths, and copies a bounded tail of stdout.txt and stderr.txt into OAgin/Logs/oagin.log. Each stream is limited to 96 KiB and 120 lines with a per-line length cap. The selection is constrained to files modified close to the OS-reported process exit time.

The next device run should show BFG_POST_EXIT_NATIVE_STDOUT and/or BFG_POST_EXIT_NATIVE_STDERR. Their final Q3E/renderer lines should narrow the SIGABRT location even when the JNI backtrace callback never completes. This patch does not change or rebuild native engine libraries and does not claim that gameplay is fixed.

## 0.5.64 SIGABRT follow-up — enable the pinned Q3E native backtrace handler

The 0.5.63 HONOR CRT-NX1 / Android 15 log records the isolated `:doom3bfg` process exit as `reason=SIGNALED`, `reasonCode=2`, `status=6`. Status 6 is signal `SIGABRT`. Android returned no retained process trace in this attempt, so the exact aborting native function remains unknown.

The pinned Q3E JNI bridge at `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1` defines `SIGNAL_HANDLER_BT=2` and calls `setup_backtrace()` only when the `signalsHandler` argument has that value. OAgin 0.5.63 passed 0, leaving the built-in Q3E handler disabled despite already having a Java `Backtrace` callback.

OAgin 0.5.64 passes the named `SIGNAL_HANDLER_BACKTRACE=2` value. The callback now reports the native bridge's real parameter order — signal number, process ID, thread ID, unwind-solution mask and frame strings — rather than incorrectly labelling PID/TID as a code/address. The next device log should contain `BFG_NATIVE_BACKTRACE` with frames if the pinned handler catches the abort.

This is a package-only Java/host diagnostic change. It does not change the RBDoom3BFG native source or rebuild BFG/GZDoom/Quake 4/any other engine. A captured backtrace may identify the next native fix; this candidate does not itself establish that the game starts.

## 0.5.62 device-log follow-up — staging is fixed; native thread stops early

The 0.5.62 HONOR CRT-NX1 / Android 15 log confirms the previous duplicate-launch guard works: the second Play request is rejected, the single 394-file staging pass completes, `base/_common.resources` is available, the isolated Activity and Surface are created, `Q3EJNI.init` returns `ready=true` and `StartThread()` returns a non-zero handle. Native stdout then stops at the Q3E callback-listing line `AudioTrack:`; no later renderer/menu/audio/game-state or 10-second BFG heartbeat is recorded. The main OAgin process continues running.

This localizes the next failure to early native-thread startup but does not identify a native crash, ANR or hang. It is not sufficient evidence to change the audio callback or rebuild the native engine.

## 0.5.63 process-exit diagnostics

The main-process `BfgProcessExitReporter` queries Android's historical exit records for the exact `:doom3bfg` process on API 30+. It records the system reason, exit status/signal, PID, timestamp, process importance and sampled memory values. On API 31+, Android can provide a protobuf tombstone for a native crash through `ApplicationExitInfo.getTraceInputStream()`; ANR traces may also be available. The reporter saves an available stream under `/storage/emulated/0/OAgin/Logs/bfg-exit-trace-<timestamp>-<pid>.pb` and records its SHA-256. The system may return no trace if none was retained or the global trace buffer has overwritten it.

This is diagnostic instrumentation, not a BFG gameplay fix. No native engine build is selected. Use the exit record and any tombstone to determine whether the next correction belongs in JNI callbacks, native audio startup, EGL/renderer initialization, or process/lifecycle handling.

## 0.5.61 device-log follow-up — duplicate launch clears the shared staging tree

The latest HONOR CRT-NX1 / Android 15 log shows a pre-native failure: the BFG Activity finds no readable `game-incoming/base/_common.resources`. The app records two BFG launch requests for the same profile, a completed 394-file stage, an Activity hand-off and then a second stage of that same profile.

The launcher was reusing one persistent `game-incoming` directory and called `clearStagingSubdirectory(..., "game-incoming")` for every request. Because the executor serializes requests, a second Play tap can be queued during the first request's resource inspection/Activity hand-off. The queued request can then clear the exact tree the newly started Activity is opening. This log sequence strongly indicates that shared-path race; it contains no evidence of a BFG native startup attempt in this run.

OAgin 0.5.62 adds a main-Activity boolean launch guard before submitting BFG work to the single-thread executor. A second request is rejected and logged as `BFG_DUPLICATE_LAUNCH_IGNORED` while the first attempt is preparing/staging/handoffing the profile. The flag is reset on the main-thread completion callback. A source-contract regression test verifies that the guard is before the executor call. The native engine remains immutable Release #130; this correction does not rebuild BFG or GZDoom.

## Latest device finding — OAgin 0.5.60 / 2026-12-16

The 0.5.60 log shows that BFG now gets past the old resource-path rejection and reaches the native thread on the HONOR CRT-NX1 (Android 15/API 35). It stages all 394 files (8,107,693,409 bytes), validates `base/_common.resources` (80,383,351 bytes), creates the OAgin BFG Activity, registers 37 JNI callback methods, completes Q3E pre-init, receives a valid 2388x1080 Surface, returns `ready=true` from native initialization and receives a non-zero native thread handle. Q3E stdout then emits only the library load, game-data path, native-event-queue and pthread startup lines. The log contains no renderer/GLES-ready, menu/game-state, audio-init, native backtrace, explicit BFG failure or Activity-destroy event after that point. It therefore proves native thread creation, **not** successful game rendering or launch.

The next package-only candidate (0.5.61) adds periodic native-output-file size/mtime/offset heartbeats, Activity/surface/focus/thread-state heartbeats, Q3E game-state and audio callback records, and BFG native backtrace forwarding. The purpose is to identify whether the next failure is an early native hang, missing output files, EGL/renderer initialization, audio callback or a native crash. The native BFG bundle remains immutable run #130; do not rebuild it based only on the current Java-side log.

GZDoom has separately been confirmed working by the user in OAgin 0.5.60 on the same HONOR device. Its runtime and immutable native Release are recorded in [the GZDoom validation record](VALIDATION_GZDOOM.md); this does not change BFG's status.

 and carries a separate **DOOM 3 BFG Edition** source, native-build and Android-host implementation. The BFG ARM64 native engine was successfully built and published from `main` in isolated workflow [#130 / 49367346653](https://github.com/Lacee5210/OAgin/actions/runs/49367346653). Its immutable, license-complete native bundle is available at [oagin-engine-doom3bfg-49367346653](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653).

The #130 run compiled only `doom3bfg`, passed the native ELF64/AArch64, dependency closure, JNI/SDL export and 16 KB PT_LOAD checks, packaged the manifest and three upstream legal notices, and uploaded the archive plus SHA-256 sidecar. Quake 4 remains independently pinned to successful isolated run #120 / 49219816681. The package manifest now selects BFG #130 and Q4 #120; the package-only workflow is expected to restore those existing artifacts without invoking any native engine compiler.

The OAgin `main` branch now contains the separate BFG catalogue profile, registered adapter, profile launch path, private full-`base/` staging and isolated Activity/JNI host. The BFG host also records Activity/surface/JNI lifecycle and forwards the Q3E native `stdout.txt`/`stderr.txt` files into `OAgin/Logs/oagin.log`. The package-time manifest step attests source integration only after restoring and re-verifying the immutable native bundle; `androidDeviceSmokeTested` remains false until a real ARM64 device launch confirms GLES, audio, input and gameplay. A source change or successful native bundle alone is not device evidence.

The published stable OAgin 0.5.48 release remains unchanged. The earlier 0.5.51 combined package [49295336755](https://github.com/Lacee5210/OAgin/actions/runs/49295336755) predates the latest BFG host-source updates. Python regression run [#475 / 49367273616](https://github.com/Lacee5210/OAgin/actions/runs/49367273616) passed 368 tests and shell syntax checks. The earlier package selector #445 ran before the BFG #130 manifest pin was added and therefore skipped APK assembly; the package run triggered from the updated manifest is the next required validation.

### 2026-12-14 isolated-build handoff correction

- BFG-only run [#128 / 49338246095](https://github.com/Lacee5210/OAgin/actions/runs/49338246095) completed the native compile, ELF/dependency/JNI-export/16 KB checks and legal-notice archive packaging. Release publication returned HTTP 403 because that run was on the integration branch; the source compilation did not fail.
- Main-branch run [#129 / 49343089018](https://github.com/Lacee5210/OAgin/actions/runs/49343089018) again completed the native build, verifier, tar archive and SHA-256 sidecar. It then failed only at the optional `actions/upload-artifact@v4` handoff because the repository's Actions storage quota was exhausted; the Release step was consequently skipped.
- The isolated workflow no longer uploads a redundant Actions artifact. The main-only immutable Release publication is now the sole durable artifact handoff consumed by the package-only workflow. The legacy Actions-download fallback remains only for already-existing historical runs.
- Package selector run [#441 / 49343088945](https://github.com/Lacee5210/OAgin/actions/runs/49343088945) validated its manifest selection, but skipped APK assembly because `doom3bfg` was still null. It did not produce or validate a new APK. Python regression run [#474 / 49343088918](https://github.com/Lacee5210/OAgin/actions/runs/49343088918) passed; this is source regression evidence, not APK evidence.
- Quake 4 remains pinned to isolated run [#120 / 49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681). A BFG-only retry does not select or rebuild Quake 4.

### 2026-12-14 successful isolated BFG build #130

- Main-branch BFG-only workflow [#130 / 49367346653](https://github.com/Lacee5210/OAgin/actions/runs/49367346653) completed all steps successfully: project regression gate, NDK setup, native build, native verification, archive packaging and immutable Release publication.
- Published Release: [oagin-engine-doom3bfg-49367346653](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653). The archive contains the three expected ARM64 shared libraries, the BFG runtime manifest, `LICENSE.md`, `LICENSE_EXCEPTIONS.md`, `README.md` and a matching SHA-256 sidecar.
- GitHub reported archive digest `sha256:a1c36b44db0a73f4b708405bcf1c864d2edd16368baf2777efc8131ab3ec041e` and size 34,339,809 bytes.
- The artifact map is updated to `doom3bfg=49367346653`; Quake 4 stays `quake4=49219816681`. The package-only workflow uses those immutable Release assets and does not rebuild Quake 4 or BFG.
- The APK is not confirmed by the isolated workflow. Wait for the package-only job's `Assemble and verify combined ARM64 APK`, APK verifier, 16 KB ZIP alignment and Release publication steps to complete successfully before reporting an updated APK.

### 2026-12-14 package-only validation failure #447

- Package run [#447 / 49376352144](https://github.com/Lacee5210/OAgin/actions/runs/49376352144) successfully selected the current 12-engine artifact manifest, including the verified Q4 #120 and BFG #130 bundles.
- The Android packaging job failed before SDK/NDK installation because one Python regression still asserted that `doom3bfg` was null. The current manifest correctly pins it to `49367346653`; the failing assertion was stale, not a Release download or native build failure.
- Updated `tests/test_doom3bfg_packaging.py` to assert the current immutable BFG run ID alongside the unchanged Quake 4 #120 ID. No engine build is needed for this correction.
- APK assembly and on-device readiness remain unverified until a fresh package-only run passes the source regression gate, restores both Release assets, completes Gradle/DEX and APK verification, and publishes the APK.

### 2026-12-14 Java-host compile corrections after package run #448

- Run [#448 / 49377363052](https://github.com/Lacee5210/OAgin/actions/runs/49377363052) restored and verified the full native artifact matrix, including current BFG #130 and Quake 4 #120, then failed at BFG Java compilation before DEX/APK assembly.
- Compiler diagnostics reduced to five root causes: keycode package mismatch (`runtime.keycode`); missing import for `com.oagin.doom3bfg.Doom3BfgActivity`; `InputMethodManager` belongs to `android.view.inputmethod`; the generated audio session ID constant is `AudioManager.AUDIO_SESSION_ID_GENERATE`; and `EngineInputSink` needed its own `mouseButtons` field.
- Fixed all five source issues and added a regression assertion that pins the package names, Android API references and input-state ownership. The native engine artifacts are unchanged and must be restored again rather than rebuilt.
- The next package-only workflow is the required proof of Java compilation, DEX class hierarchy, combined APK verification and publication. BFG remains fail-closed in the launcher until the separate data and device gates pass.

### 2026-12-14 package run #449 — packaging-host storage correction

- Package run [#449 / 49379628231](https://github.com/Lacee5210/OAgin/actions/runs/49379628231) passed engine artifact restoration and all native verification stages, then failed in Gradle `:app:compressDebugAssets` with `No space left on device`. The runner began with 9.9 GiB free (98% used) and ended with 70 MiB free.
- This is a persistent self-hosted disk-capacity failure. It does not invalidate the independent BFG #130 or Quake 4 #120 native bundles and does not require either engine to be rebuilt.
- The package-only workflow now removes only the GZDoom upstream checkout, `.cache/openjk` download scratch and the copied Xash3D restore directory after those inputs have been consumed. The cleaner refuses tracked paths and has an enforced 4 GiB free-space floor.
- The Android SDK/NDK, Gradle dependencies/wrapper, BFG/Quake 4/per-engine CMake/Ninja caches and verified native payload directories are preserved. Gradle is invoked with `--no-build-cache` to avoid duplicating the large asset-compression output in the task-output cache.
- The APK is still not verified until the next package-only workflow completes DEX/native/APK and 16 KB checks and publishes its checksum-paired Release.


## 2026-12-15 BFG launch-path and native-diagnostics integration (0.5.58)

- Added the `doom3bfg` catalogue entry and registered/initialized `Doom3BfgRuntimeAdapter` on `main`; the profile card and Game Library Play path now call the dedicated BFG launcher.
- The launcher requires one unambiguous `_common.resources` installation, rejects external mods for the current offline profile, and copies every regular file beneath that installation's `base/` directory into the profile-private `game-incoming/base/` tree. It still refuses unsafe paths and case-colliding physical-file destinations; duplicate keys inside a BFG resource-table index are handled separately according to the pinned engine reader. The staged resource containers are re-validated by `Doom3BfgLaunchPlan` before the Activity hand-off.
- `Doom3BfgActivity` explicitly selects `fs_game base`, records startup/surface/thread milestones, and monitors the `stdout.txt`/`stderr.txt` files created by the pinned Q3E JNI bridge. The monitor runs on a dedicated `HandlerThread` and appends native lines to the shared OAgin log or the app-private fallback.
- Corrected the `commercialGameDataBundled` gate: `false` is required; `true` is a blocker. This allows user-provided retail data while ensuring no commercial game data is shipped in the APK.
- The package-only workflow restores BFG #130 and Quake 4 #120, checks the independent native hashes/ELF inventory, promotes the BFG host/source manifest, then compiles and verifies the combined APK/DEX and 16 KB ZIP alignment. It does not invoke either native engine builder.
- The uploaded 0.5.57 log confirms that data import, Activity creation, JNI callback registration, native `init(ready=true)` and native thread creation completed, but it does not contain the subsequent engine output. This change closes that logging gap; the actual GLES context, game loop and gameplay still require a new device run.

## Why this is a separate engine

The existing `:dhewm3-runtime` targets the original DOOM 3 1.3.1 data format and Resurrection of Evil. It is not a BFG Edition runtime. DOOM 3 BFG uses different package and game-data formats, so routing BFG files to `dhewm3` is not a valid compatibility strategy.

OAgin must keep these profiles distinct:

| OAgin profile | Engine | Game data |
|---|---|---|
| DOOM 3 | `dhewm3` | Original DOOM 3 `base/*.pk4` |
| DOOM 3: Resurrection of Evil | `dhewm3` | Original DOOM 3 base plus `d3xp/*.pk4` |
| DOOM 3 BFG Edition | `doom3bfg` | BFG Edition `base/*.resources` and other BFG-owned files |

The BFG profile must not reuse the original DOOM 3 nine-PK4 validation rule, config file or `dhewm3` launch Activity.

## Source feasibility and reviewed upstream

The reviewed Android reference is:

- Repository: `glKarin/com.n0n3m4.diii4a`
- Reviewed commit: `413a7b318078286ce5c4f2c4c1923491586999c1`
- Android BFG source tree: `Q3E/src/main/jni/doom3bfg/`
- Generic Android native loader: `Q3E/src/main/jni/q3e/`
- Native Android platform files: `Q3E/src/main/jni/doom3bfg/neo/sys/android/`
- BFG engine line: RBDoom3BFG 1.4.0, OpenGL/GLES path

The source contains an Android implementation rather than only desktop CMake files:

- `neo/sys/android/android_main.cpp` supplies the native engine entry point and frame loop.
- `neo/sys/android/android_glimp.cpp` binds the renderer to the Android native window and requests an OpenGL ES 3.0/3.1/3.2 context.
- `neo/sys/android/android_events.cpp` receives Android-side key and pointer events through the Q3E event bridge.
- `neo/sys/android/sys_android.inc` connects Android window, input, engine state and lifecycle callbacks.
- The BFG CMake target is a shared Android library named `RBDoom3BFG` before OAgin-specific packaging isolation.
- The generic Q3E loader source exposes the host JNI entry points, loads the selected engine with `dlopen`, resolves `GetIDTechAPI`, and forwards surface, lifecycle and input events.

The pinned Android fork was successfully compiled into the BFG ARM64 native bundle in isolated build #125. That verifies the selected native CMake/NDK configuration and DSO inventory for that run; it does not verify the current combined-branch importer changes, the OAgin Activity's final DEX integration or gameplay.

The reference project's general Android workflow does not provide the required OAgin BFG artifact, so OAgin owns a separate pinned build. The successful #125 build was an isolated BFG-only run; the combined branch now carries the same dedicated build path and must execute it once to verify the copied importer, legal-notice bundle and cache behavior.

## OAgin module and Android host source

The isolated Gradle library module and host-source tree are now present:

- Module: doom3bfg-runtime
- Java namespace: com.oagin.doom3bfg.runtime
- Activity: com.oagin.doom3bfg.Doom3BfgActivity
- Android process: :doom3bfg
- ABI: arm64-v8a
- Renderer target: OpenGL ES 3
- Initial scope: offline single-player; no multiplayer claim

The OAgin-owned Activity source extends the relocated Q3E host and connects the engine surface, lifecycle callbacks and OaginTouchControlsView. App-side classes are also present for runtime specification/status, launch planning, resource inspection and private runtime installation. The Android manifest declares the Activity in its isolated process. This documents source presence, not a successful final APK DEX merge or runtime test: the BFG manifest deliberately remains fail-closed until CI verifies the host and a device smoke test is recorded.

The importer modifies the pinned Q3E native JNI names and Java lookup paths together, moving them into com.oagin.doom3bfg.runtime and its SDL subpackage. The source verifier checks the expected OAgin exports and rejects the old com.n0n3m4.q3e lookup paths. The current native DSO set retains the q3eloader filename; the loader's JNI namespace is OAgin-owned. Do not copy the upstream application/launcher or unmodified upstream Java classes into the APK.

### Q3E callback contract and remaining verification

The inspected `q3e.c` does not only call a single start function. During callback-object registration it resolves methods by name and JNI signature, including:

- audio: `init(int)`, `writeAudio(ByteBuffer,int,int)`, `writeAudio_array(byte[],int,int)`;
- runtime state/input: `setState(int)`, `PullEvent(int)`, `GrabMouse(boolean)`, `SetupSmoothJoystick(boolean)`, `ShowCursor(boolean)`;
- Android services: `CopyToClipboard(String)`, `GetClipboardText()`, `ShowToast(String)`, `OpenVKB()`, `CloseVKB()`, `OpenURL(String)`, `OpenDialog(String,String,String[])`, `Finish()`, `Backtrace(int,int,int,int,String[])`, `CopyDLLToCache(String,String)`.

The Java `Q3EJNI` class separately exposes native initialization, surface, key/analog/mouse/text events, pause/resume, shutdown and thread-control methods, and currently loads `q3eloader`. Any reduced OAgin host must either implement the complete callback contract or patch the native bridge so that unused callbacks are not looked up or invoked. Missing a looked-up method can fail JNI initialization before the game reaches its menu.

The source preparation step now relocates the Q3E native JNI exports and SDL Java lookup names into the OAgin-owned namespace. The source verifier checks the expected relocated JNI exports and verifies that the old upstream package references are not left in the prepared bridge. This is not yet a substitute for a final DEX-level audit: the combined APK must still prove that every callback resolved by native GetMethodID lookups is present with the expected signature, and that no stale upstream Q3E classes or symbols remain.

Keep the BFG native engine in its own process. This reduces process-global renderer/audio state conflicts with the original DOOM 3, Quake 4 and other engines. Android still packages all same-ABI shared libraries into one APK namespace, so every final `DT_SONAME` and `DT_NEEDED` edge must be checked for collisions.

## CMake and native build strategy

The pinned BFG-only builder is implemented in scripts/build_doom3bfg_android_arm64.sh and is reachable through scripts/build_one_android_arm64.sh doom3bfg. The importer fetches only the reviewed source/dependency paths at commit 413a7b318078286ce5c4f2c4c1923491586999c1; source preparation is idempotent and the verifier checks its patch anchors before the native build.

The isolated build configuration is:

| Setting | Value |
|---|---|
| ABI / API | arm64-v8a / Android API 29 |
| NDK | 28.2.13676358 |
| Renderer | OpenGL ES 3; Vulkan backend excluded |
| Game selection | GAME_DOOM3BFG=ON; unrelated game families disabled |
| SDL2 | Static/PIC; linked as SDL2-static; SDL_Android_GetAPI force-retained for Q3E dlsym() |
| OpenAL Soft / Oboe / Q3E backtrace | Static |
| Built native targets | q3eloader and RBDoom3BFG |

The per-engine GitHub Actions workflow exposes a BFG-only selector. It builds only this engine, uses a dedicated persistent BFG cache and publishes an immutable per-engine Release bundle. The packaging workflow restores verified engine Release assets; it does not invoke any engine compiler. A failed BFG build therefore cannot trigger a Quake 4 or dhewm3 rebuild. Quake 4 continues to use its separately pinned NDK 30 build and its existing artifact.

Reproduce the two stages separately:

~~~bash
bash scripts/import_doom3bfg_runtime.sh
python3 scripts/verify_doom3bfg_source.py
bash scripts/build_one_android_arm64.sh doom3bfg
~~~

The build script verifies ELF64/AArch64, expected SONAME inventory, defined dynamic exports, Android dependency closure and 16 KB PT_LOAD alignment. Its generated manifest is an attestation of the native bundle only; it must not be interpreted as a device or gameplay result.
### Native packaging and collision rules

The verified #125 build produced the exact three-library inventory: `libRBDoom3BFG.so`, `libq3eloader.so` and `libc++_shared.so`. The native verifier checks the expected file set, ELF64/AArch64/ET_DYN headers, 16 KB PT_LOAD alignment, defined dynamic exports and dependency closure. SDL2, OpenAL Soft, Oboe and the Q3E backtrace helper are configured statically; the system GLES/EGL dependencies are resolved from Android. A new combined-branch build must repeat these checks and record fresh hashes.

The BFG process remains isolated from Quake 4 and dhewm3. Android packages same-ABI DSOs into one application namespace, so duplicate SONAMEs and every DT_NEEDED edge continue to be checked before APK publication.

## Game-data detection and staging

The user's supplied DOOM 3 `base/` directory screenshot shows BFG-style resource containers such as `_common.resources`, `_ordered.resources`, `_sound_pc.resources` and `_sound_pc_en.resources`, together with associated CRC files and the expected `maps/`, `sound/`, `strings/`, `video/` and `wads/` folders. This is consistent with the BFG resource format and is a useful candidate-detection signal. It is not proof that the visible directory is complete: the exact mandatory retail file set must still be confirmed against the pinned engine startup path and a full user-owned installation.
The upstream BFG game directory is `doom3bfg/base/`. The RBDoom3BFG Android source's default base path and the Android reference launcher's standalone directory both identify the BFG game as a separate `doom3bfg` installation.

OAgin should discover the `base` directory by content, not by requiring the parent directory to be named `doom3bfg`. It must not treat original DOOM 3 `.pk4` files as BFG data. BFG uses its own `.resources` package format and additional engine-specific files.

The pinned engine parser has now been inspected. In `neo/framework/File_Resource.h`, BFG declares `RESOURCE_FILE_MAGIC = 0xD000000D`. `idResourceContainer::Init` reads a big-endian 32-bit magic value, big-endian table offset and table length, then a big-endian resource count. Each resource record is serialized as a little-endian 32-bit string length, the raw path bytes, and big-endian 32-bit data offset and length. This follows `idFile::ReadString` (`ReadInt` uses `LittleLong`) and `idResourceCacheEntry::Read` (`ReadBig` for offset/length). The C++ record stores the path in `idStrStatic<256>`. This is a BFG-specific container format; it is not ZIP, PK4 or the original DOOM 3 package format.

OAgin validates the fixed header and directory table without extracting content: it checks file length before reads, verifies the magic, bounds table offset/length and every resource offset/length, and caps the resource count and path-string length at the pinned `idStrStatic<256>` limit. A `.resources` table name is an in-memory VFS key, not a destination on the Android filesystem. The pinned `idResourceContainer::Init` stores the key bytes, changes backslashes to slashes and lowercases them; it does not reject absolute-looking, dot, empty-component or traversal-looking key text, and it accepts duplicate/case-fold-equivalent keys. OAgin therefore preserves these table keys and never extracts them to disk. Path traversal protection stays at actual file boundaries: the BFG filesystem rejects unsafe read requests, while OAgin confines physical `base/` staging to its private directory and rejects symlinks. Parser tests use generated metadata-only fixtures and compare layout/normalization with the pinned C++ reader.

A read-only developer validator is present at `tools/doom3bfg_resources.py`; it performs bounded header/table reads, count and byte-length checks, payload range validation and physical-file symlink checks without extracting retail payloads. Its synthetic suite covers duplicate/case-fold-equivalent keys, traversal-looking and absolute-looking inert VFS keys, empty/non-UTF-8 keys, truncated indexes, offset bounds and symlink rejection. An app-side BFG resource inspector and launch/data classes are also present. The complete mandatory retail file set and end-to-end staging behavior still need verification against a legitimately owned installation.

The upstream `base/extract_resources.cfg` references `_common.resources`, `_ordered.resources`, `_sound_pc.resources` and `_sound_pc_en.resources`. This is useful source evidence for candidate archive names, but that developer extraction script alone does not prove that the four files form the complete mandatory retail set. Confirm the mandatory list against the BFG filesystem startup path and a legitimately owned BFG installation before enabling game detection.

The pinned `FileSystem.cpp` startup path calls `SetupGameDirectories(BASE_GAMEDIR)`. The directory loader enumerates `.resources` containers in the game-directory root and in `maps/`; when resource containers are present, that code path deliberately ignores legacy `.pak` files for the same directory. The Android importer must therefore preserve the complete BFG `base/` tree, including nested map resource files, instead of staging a short hard-coded list of root archives. This source behavior confirms the directory layout, but not the complete mandatory retail file list.

The exact required BFG retail archive set and valid format signatures still need to be established from the pinned BFG virtual-filesystem/parser code and a test fixture made only from redistributable metadata. Until then, detection must remain a candidate result, not a launch-ready profile. The final scanner should:

- require a BFG-specific mandatory package set, including the verified core resource archive(s);
- validate the BFG resource archive header/index bounds using BFG-specific rules, not ZIP/PK4 parsing copied from dhewm3;
- preserve resource-table key bytes with the pinned engine's slash/lowercase transform; do not treat VFS keys as OS paths or extract them;
- preserve the complete required `base/` tree and optional BFG patch/language archives;
- copy data to an app-private profile directory such as `files/oagin/runtime-staging/doom3bfg/<profileId>/base/`;
- keep saves, config, cache and logs in separate app-private writable directories;
- reject unsupported external mods in the first version.

Commercial BFG game files are supplied by the user from a game installation they are entitled to use. No `.resources` archives, campaigns, textures, sounds, videos, executable assets or other retail content are bundled in the OAgin APK.

## Licensing and redistributable content

The reviewed BFG source tree contains both `LICENSE.md` and `LICENSE_EXCEPTIONS.md`. The source header refers to GPLv3 and additional id Software terms; the exception file documents third-party code with separate license conditions. A release must retain the full upstream and third-party notices and must not describe every source file as GPLv3 without checking the exception list.

The BFG importer copies the upstream LICENSE.md, LICENSE_EXCEPTIONS.md and README.md into third_party/licenses/doom3bfg/ and the Android asset path doom3bfg/licenses/. The preparation step records SHA-256 hashes for these three Android assets, and the source verifier checks that the set exists. The isolated engine Release bundle includes those notices, and its restore allowlist admits only those exact three paths. This preserves the top-level BFG legal notices; a complete audit of every vendored dependency/exception remains a release gate.

Bundle only source or support assets that are demonstrably redistributable. Do not copy the commercial BFG base/ game data into the source archive, native artifact or APK.

## Independent build and release policy

The dedicated workflow exposes the doom3bfg single-engine choice and invokes only:

~~~bash
bash scripts/build_one_android_arm64.sh doom3bfg
~~~

The BFG importer/preparer/verifiers, doom3bfg-runtime, OAgin app-side BFG classes, isolated workflow selector and per-engine immutable Release asset path are now present. The current source manifest records the pinned upstream commit, toolchain and native inventory; the runtime verifier records ELF and 16 KB results. The native artifact's legal-notice assets are checksummed separately.

After a BFG-only build succeeds on this combined branch, update .oagin-engine-artifact-runs.json with that run ID and trigger the package-only workflow. Keep the Quake 4 run ID unchanged. Package restoration must not run build_one_android_arm64.sh, build_quake4_android_arm64.sh or build_doom3bfg_android_arm64.sh.
## Required tests before launch is enabled

1. Source audit confirms the exact BFG version, source commit, license inventory and no unexpected submodules.
2. CMake configuration proves only the BFG OpenGL/GLES target is enabled.
3. NDK build creates the exact verified ARM64 shared-library set.
4. JNI relocation tests show no stale Q3E Java package or native callback names remain.
5. Native verifier confirms ELF64, little-endian AArch64, ET_DYN, SONAME uniqueness, complete dependency closure and 16 KB PT_LOAD alignment.
6. BFG data tests cover the valid owned-game directory, missing archives, truncated/corrupt resource indexes, traversal-looking/absolute-looking VFS keys, exact and case-fold-equivalent duplicates, empty/non-UTF-8 keys and physical-file symlink escapes.
7. App tests prove original DOOM 3 and BFG are detected as different profiles and route to different runtime adapters.
8. APK tests verify the BFG Java Activity, process, DEX package, native inventory, notices and absence of commercial game content.
9. On an ARM64 Android device: Activity startup, GLES3 renderer, sound, touch input, keyboard, pause/resume, base-game menu, campaign load, save/load and sustained play are recorded.
10. No multiplayer, online service or external-mod support is enabled until separately implemented and tested.

Until all mandatory CI and device gates pass, OAgin must not display BFG as launch-ready.


## 2026-12-19 — Core #50529736283 activation note

Isolated BFG-only workflow #50529736283 completed successfully and published oagin-engine-doom3bfg-50529736283. The supplied device log confirms the Core archive installed at 20:51:20. Two later launches before restarting the OAgin main process were correctly rejected because a newer Core was installed while the current process had already loaded Core #50504228365. These launches do not validate the current Core. Fully stop/restart OAgin after the Core update before the next BFG launch. No second native BFG build is selected.

## 2026-12-20 — BFG SDL JNI initializer return-type correction

The latest supplied device log for Core #50529736283 reaches the Q3E SDL boundary: all 394 staged game files and `_common.resources` validate, the BFG Core loads, JNI callbacks register, Q3E PreInit and Surface setup complete, early native output redirection succeeds, and `GetIDTechAPI` returns a valid interface. The isolated process then exits with SIGABRT/status 6 between `SDL_INIT_BEGIN` and `SDL_INIT_COMPLETE`, immediately after `SDL2 API found!`.

Source inspection of pinned upstream Q3E commit `413a7b318078286ce5c4f2c4c1923491586999c1` located a JNI return-type mismatch in `Q3E_InitSDL()`: Java declares `Q3ESDL.InitSDL()` as `()V`, while the native bridge invokes it through `CallStaticObjectMethod`. The OAgin BFG preparation now changes that invocation to `CallStaticVoidMethod`, adds JNI class/method/exception checks and phase markers, verifies required SDL interface callbacks, and propagates SDL setup failure back through `Q3EJNI.init` rather than continuing with a partial bridge.

The change affects only the BFG native source preparation and its isolated ARM64 build. Run the per-engine workflow with `engine=doom3bfg`; do not rebuild any other Core. The missing `libxunwind.so` entry in the same log is recorded as a backtrace limitation, not an established cause of the SDL abort.

The replacement Core still requires a real HONOR CRT-NX1 test after installation and a full OAgin process restart. CI success proves build/package integrity only; leave device/gameplay readiness false until the title screen, GLES, audio, input and lifecycle tests pass.

## 2026-12-20 — source patch anchor correction after first isolated retry

The first BFG-only retry [#50660202311](https://github.com/Lacee5210/OAgin/actions/runs/50660202311) passed checkout, LFS, environment setup and source-level project regression, but the BFG preparer stopped before native compilation because its exact `Q3E_InitSDL()` source anchor omitted an inert upstream SDL hint comment and a whitespace-only line. No engine compiler ran and no Core artifact was produced.

The preparation anchor now matches those pinned upstream lines, and the focused regression test explicitly checks the preserved comment. The retry remains strictly limited to `doom3bfg`; all other immutable engine artifacts are reused unchanged.

## 2026-12-20 — SDL JNI correction built and published as Core #50660928840

The corrected native BFG build [workflow #50660928840](https://github.com/Lacee5210/OAgin/actions/runs/50660928840) completed successfully with the isolated matrix selecting only `doom3bfg` (ARM64, NDK `28.2.13676358`). The source preparation and BFG source verifier accepted the JNI correction: Java `Q3ESDL.InitSDL()` has signature `()V`, and the Q3E bridge now invokes it through `CallStaticVoidMethod`; Java lookup/call exceptions and SDL initialization status are checked rather than ignored. The build completed all 1101 Ninja steps, and the native verifier passed the three-library ELF64/AArch64 inventory, dependency closure, required dynamic exports and 16 KB load-segment alignment.

Published immutable Core: [oagin-engine-doom3bfg-50660928840](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50660928840). Archive SHA-256: `2c0588b0ad2e552a0fdfa44e420f18881d857c0f156253e78408719fa3c69229`. The artifact map now selects this BFG run; Quake 4, GZDoom and every other native Core remain pinned to their previous successful runs.

At the time of publication, the Core still required physical-device validation. The user subsequently confirmed successful DOOM 3 BFG operation on 2026-12-20; see the final device-status entry below.

## 2026-12-20 — DOOM 3 BFG confirmed working on device

**Current device status: WORKING — confirmed by the user.** On 2026-12-20 the user reported that DOOM 3 BFG Edition now works in OAgin. This resolves the device-validation gap that was still open immediately after the successful isolated Core publication. The confirmed runtime is the immutable [DOOM 3 BFG Core #50660928840](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50660928840), not the earlier builds that exhibited JNI/SDL startup failures.

The final native correction aligns the Q3E JNI invocation with the Java Q3ESDL.InitSDL()V return type: Q3E_InitSDL() uses CallStaticVoidMethod, validates class/method resolution and JNI exceptions, verifies the required SDL callbacks and propagates SDL initialization failure to the Java host. The isolated ARM64 build completed 1101/1101 Ninja steps with NDK 28.2.13676358. The three-library bundle passed the ELF64/AArch64, dependency closure, dynamic export and 16 KB load-segment checks. Release archive SHA-256: 2c0588b0ad2e552a0fdfa44e420f18881d857c0f156253e78408719fa3c69229.

This update records the user's overall report that the game launches and works. It does not claim that every optional validation item (all audio paths, touch/controller mappings, pause/resume, save/load, campaign coverage or extended stability) has been separately exercised. Track those independently if a detailed compatibility matrix is needed.

Only the doom3bfg Core was compiled and released. No Quake 4, GZDoom or other engine was rebuilt, and the isolated Core workflow did not require a new APK. The base APK continues to provide the BFG Activity/JNI host; the native engine payload is delivered through the CORES store.

The Core's CI provenance manifest remains a build/package attestation and retains its CI-side androidDeviceSmokeTested value. The user-reported physical-device result is authoritative in this human validation record; it is not retroactively injected into the already published immutable archive.
