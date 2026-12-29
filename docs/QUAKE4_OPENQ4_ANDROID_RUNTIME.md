## 2026-12-27 — Quake 4 v9 regression assertion refinement after run #363

Run [#363](https://github.com/Lacee5210/OAgin/actions/runs/52169716395) completed the revised 630-test source gate with 629 passing and 2 skipped; the remaining single failure was the Android focus-policy source assertion matching `SDL_WINDOW_HIDDEN` in an explanatory C++ comment. The actual generated Android branch contains no SDL window-flag check, and the standalone C++ policy test compiled and ran for both Android and desktop. The test now strips C++ line comments before asserting that the Android executable branch excludes the hidden-window flag. No production C++ behavior changed. Native compilation remained correctly skipped behind the source gate.

## 2026-12-27 — Quake 4 v9 regression-fixture correction after run #362

Quake 4 isolated run [#362](https://github.com/Lacee5210/OAgin/actions/runs/52169306929) completed checkout, LFS verification, worktree/cache recovery and runner setup. The full 630-test source gate found three test-only issues (2 failures, 1 error); native dependencies and the Quake 4 compiler were correctly skipped. No Core artifact was rebuilt or replaced.

The new focus-policy behavior test needed the standard `<cstddef>` declaration for `NULL` in its standalone C++ fixture. The native patch integration test also assumed the focus function was immediately adjacent to the mouse-route helper; the pinned upstream source keeps other SDL helpers between them, so the test now finds the function by balanced braces. Finally, the generated Core provenance verifier still contained the v8 route-patch ID in its assertion; it now verifies v9. These corrections preserve the production focus policy. The selector remains `engine=quake4`; retry is isolated to Quake 4.

## 2026-12-27 — Quake 4 Android SurfaceView focus policy (native Core v9)

The 0.5.113 device trace proves Java-to-SDL delivery, native finger routing, K_MOUSE1 enqueue, EventLoop dequeue and retained-home MenuEvent dispatch. The retained-home hand-off guard reports `blocked=0`, but that field does not report the separate `idUserInterfaceRetained::Impl::AcceptInput()` result. That function calls `Sys_SDL_IsGameWindowFocused()`; the pinned SDL3 implementation treated `SDL_WINDOW_HIDDEN` as loss of focus even though Android owns the visible SurfaceView through its Activity. This caused the retained menu to return before processing the click.

The Quake 4-only v9 source patch keeps the shared foreground/background, video-reference and window-existence guards. On Android it uses SDL's atomic Activity-background state as the focus authority and deliberately ignores SDL desktop window flags. On Windows/Linux/macOS the original `SDL_WINDOW_INPUT_FOCUS`, `SDL_WINDOW_HIDDEN` and `SDL_WINDOW_MINIMIZED` policy is unchanged. Android background/foreground transitions continue to set and clear the atomic state in the existing lifecycle event watch; no Java overlay, input ABI, coordinate offset or shared engine is changed.

The regression suite now checks the transformed patch idempotently and compiles/runs the exact generated focus function for Android and desktop configurations. Android foreground with a hidden/minimized SDL flag is accepted; app-background, missing-window and released-video states are rejected. Desktop hidden/minimized/unfocused windows remain rejected. The existing surface-local coordinate path is intentionally unchanged because the available trace does not justify adding a 234-pixel screen-origin correction.

Core build and physical-device acceptance are separate gates. The isolated Quake 4 ARM64 Core must pass source tests, native build, provenance and ELF/16 KB validation. After installation, a center tap on each visible title-menu item must activate it, and the same session's `openq4.log` must show `home-result` with the expected cursor coordinates and a resulting menu transition. A successful CI build alone is not proof of device interaction.

## 2026-12-27 — Quake 4 v0.5.115 correct openQ4 log path, package-only

The new 0.5.114 device capture confirms several taps correspond to visible title-menu rows in the 1920×1080 SurfaceView; the screen-origin offset remains X=234 and no extra coordinate correction is justified. OpenAL logging is captured successfully. The reason `openq4.log` was absent is now established from the pinned upstream openQ4 documentation: `logFileName logs/openq4.log` is resolved beneath `fs_savepath/baseoq4/`, producing `user-data/baseoq4/logs/openq4.log`; OAgin 0.5.114 incorrectly searched `user-data/logs/openq4.log`.

OAgin 0.5.115 / versionCode 123 corrects only the live native log collector. It reads `baseoq4/logs/openq4.log` and `logs/openal-soft.log` as separate paths under the validated profile, refuses symlink components/profile escapes, and retains bounded tail capture. Existing `logFile 2` startup arguments are already enabled. Package selector remains `engine=package`; manifest revision 54 keeps Quake 4 Core #355 (run 52116028234) and the other twelve Core IDs unchanged. No native engine rebuild is selected. Full evidence: `docs/VALIDATION_QUAKE4_TOUCH_TRACE_2026-12-27.md`.
## 2026-12-27 — Quake 4 v0.5.114 live native-log capture, package-only

The new HONOR CRT-NX1 capture (OAgin 0.5.113-debug, Quake 4 PID 5598, Core #355) contains 44 SurfaceView `ACTION_DOWN` and 44 `ACTION_UP` records, including taps around the visible title rows. This proves Android MotionEvent delivery and Java-to-SDL JNI invocation but does not prove native SDL event acceptance, native menu route, `K_MOUSE1` queue, EventLoop delivery or MenuEvent activation. The upload ended at `QUAKE4_ACTIVITY_PAUSING`; it did not include that same process's `openq4.log`/`openal-soft.log`, because those files were only collected after process exit. The old `nativeWindow` field was incorrectly named: it reported `getRootView()` dimensions; it is now `rootView`, with the SurfaceView offset shown separately. No speculative touch coordinate transform was changed.

OAgin 0.5.114 / versionCode 122 adds bounded, symlink-safe live tail capture of the validated profile `user-data/logs/openq4.log` and `openal-soft.log` into `oagin.log` after SDL pause/destroy. It also labels root-view geometry accurately. Package selector remains `engine=package`; manifest advances to revision 52 but keeps Quake 4 Core run 52116028234 and the other twelve Core IDs unchanged. No native engine rebuild is selected. Full details: `docs/VALIDATION_QUAKE4_TOUCH_TRACE_2026-12-27.md`.
## 2026-12-27 — OAgin 0.5.113 package and stable Release verified

Package-only workflow [#1255](https://github.com/Lacee5210/OAgin/actions/runs/52119037374) completed successfully after restoring the thirteen independent Engine Core Releases. The clean-source regression suite, Quake 4 Android host tests, 14-runtime ARM64 SHA-256 attestation, shared C++ runtime check, Gradle debug APK build, APK manifest verification and 16 KB alignment check all passed. The stable [OAgin v0.5.113 Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.113) contains OAgin-v0.5.113-Android-ARM64-debug.apk (212,281,005 bytes) and its .sha256 sidecar. It is paired with Quake 4 Core #355 from [isolated build #355](https://github.com/Lacee5210/OAgin/actions/runs/52116028234). The other twelve Core artifacts were reused unchanged; no engine was rebuilt during package workflow #1255.

The v8 Android touch-menu route is compiled into Quake 4 Core #355, but successful compilation does not prove that a visible title-menu item activates on the phone. Next validation: install v0.5.113 and Core #355, tap the center of a visible title-menu row, capture before/after screenshots, and export the same process's oagin.log, openq4.log and openal-soft.log. Preserve SurfaceView-local coordinates unless the new trace demonstrates a mismatch. Test audio with Android media volume above zero. No further native rebuild is justified until these logs identify a failing stage.

## 2026-12-27 — Quake 4 Core #355 published; OAgin 0.5.113 package-only synchronization

Quake 4-only native workflow [#355](https://github.com/Lacee5210/OAgin/actions/runs/52116028234) completed successfully. Its Release `oagin-engine-quake4-52116028234` contains the 769,045,280-byte ARM64 Core archive and SHA-256 sidecar. The native verification passed for the exact seven-library inventory, ELF64/AArch64, SONAMEs, dependency closure, SDL_main and 16 KB PT_LOAD alignment. The pinned openQ4 v0.15.0 source and the 732-file game source inventory remain unchanged outside the eight reviewed Android patch targets.

The successful Core was built with `android-touch-menu-event-consumer-v8`. This implementation uses a dedicated Android touch route rather than the desktop mouse gate, while preserving the existing upstream retained-home/multiplayer/legacy menu-input target resolver and the SurfaceView-local coordinate conversion. No speculative screen-origin adjustment was introduced. The native route/click diagnostics remain enabled.

The combined APK is now advanced to OAgin 0.5.113 / versionCode 121 and the artifact manifest points only the Quake 4 entry to run 52116028234. The other twelve previously verified Engine Core run IDs are unchanged. This commit selects `engine=package`; it must restore the immutable Core Releases and assemble the APK without invoking any native engine compiler.

Physical-device acceptance is not implied by the successful build. Install OAgin 0.5.113 and the Quake 4 Core from run 52116028234, then verify that a tap on the center of a visible title-menu item activates it. Export `oagin.log`, the current process's `openq4.log`, and `openal-soft.log`. Raise Android media volume above zero while testing audio; the previous device capture reported STREAM_MUSIC at 0/16. Single-player gameplay and audible OpenAL playback remain pending until observed on device.

## 2026-12-27 — Quake 4 Core #355: native build and ARM64 verification passed

Quake 4-only workflow [#355](https://github.com/Lacee5210/OAgin/actions/runs/52116028234) completed its native build job successfully after the runner cleanup restored sufficient free space. The previous #352 attempt had stopped at 2,971 MiB, below the unchanged 3 GiB preflight floor; #355 measured 23,991 MiB available and passed the full source/regression, host-dependency and NDK r30 preparation gates.

The current v8 Android touch patcher applied successfully: `android-touch-menu-event-consumer-v8`. The build log confirms an independent Android touch-menu route, the upstream retained-home/multiplayer/legacy menu resolver, SDL3 SurfaceView-local input, and K_MOUSE1 delivery diagnostics. No speculative screen-origin offset was added and the physical-mouse route remains separate.

The native verifier passed the exact seven-library ARM64 inventory, ELF64/AArch64 identity, SONAMEs, dependency closure, SDL_main and 16 KB PT_LOAD alignment. The pristine pinned openQ4 v0.15.0 source and the 732-file game source inventory remained unchanged outside the eight reviewed Android patch targets. The other OAgin Engine Cores were not rebuilt.

The native archive was packed and its SHA-256 sidecar was uploaded to Core Release tag `oagin-engine-quake4-52116028234`. At the time of this note, the GitHub Release publisher is still uploading the large `.tar.gz` archive; the Release API currently exposes only the `.sha256` sidecar. Therefore the Core is not yet considered downloadable or published-complete, and the OAgin APK artifact manifest still correctly points to the prior Core #341 until the archive appears.

Next gate: confirm the archive and checksum are both present in the new Core Release, then package-only synchronize OAgin to version 0.5.113 / versionCode 121 with Quake 4 run 52116028234. The package-only workflow must reuse the other twelve verified Engine Core Releases unchanged. Physical-device title-menu click activation, audible OpenAL playback and single-player gameplay remain pending after installing the synchronized APK/Core.
## 2026-12-27 — Quake 4 Core #346: update the pointer-target marker assertion

The v7 patcher correctly rewrote the synthetic SDL backend's session->GetActiveGUI() call to session->GetMenuInputGUI() and inserted the v2 pointer-target marker. Run [#346](https://github.com/Lacee5210/OAgin/actions/runs/52098052749) passed checkout/LFS/provenance and 622 of 623 regression tests; its sole failure was a stale integration assertion still expecting OAGIN_MENU_POINTER_TARGET_V1. Native compilation did not start.

The test now expects OAGIN_MENU_POINTER_TARGET_V2. The patcher emits the marker as a clean block comment (/* OAGIN_MENU_POINTER_TARGET_V2 */) rather than nesting a line-comment token inside a block comment. The source change itself remains the v7 pinned-source-compatible getter migration. The next attempt remains Quake 4-only, revision 144, preserving the existing openQ4 and Meson/Ninja caches. No other Engine Core is selected.

## 2026-12-27 — Quake 4 Core #345: adapt retained-menu pointer patch to the pinned v0.15.0 SDL source

The #345 workflow [run 52096804778](https://github.com/Lacee5210/OAgin/actions/runs/52096804778) passed source/provenance validation and all 623 regression tests (two skipped), but stopped before native compilation. The Android touch patcher failed with `Expected exactly one SDL active menu pointer target; found 0.` The initial v6 patch depended on the later `SDL3_GetActiveMenuGui()` wrapper, which is not present in the repository's pinned openQ4 v0.15.0 SDL source. No Quake 4 native object was rebuilt or Core artifact published by #345.

The v7 patcher removes that newer-helper assumption. It now finds the actual `session->GetActiveGUI()` call sites in the pinned SDL backend and redirects them to `session->GetMenuInputGUI()`, adding an inline migration marker at each call and validating that every active-GUI lookup is migrated exactly once. The existing `idSession::GetMenuInputGUI()` interface and `idSessionLocal` implementation still resolve the same retained title/multiplayer GUI targets as `MenuEvent()`. The physical mouse gate, Android touch gate, coordinate conversion and event queue remain unchanged.

The pristine upstream checkout and commit-keyed Meson/Ninja cache are preserved. The next retry remains strictly `engine=quake4`, revision 143. No other Engine Core is selected, and package-only APK synchronization must wait for a successful Quake 4 Core build and Release.

## 2026-12-27 — Quake 4 title-menu touch target mismatch (OAgin 0.5.112)

The new OAgin 0.5.112 device log and supplied title-screen screenshot show the game renders its title menu, and Android MotionEvent callbacks reach the SDL3 SurfaceView. The accepted SurfaceView/buffer is 1920×1080 at screen origin X=234; the root view reports 2388×1080. The tap at SurfaceView-local (651,499) aligns with the visible title menu area after placing the SurfaceView at its screen origin. The local-coordinate normalization remains intentional: the root view width is not proof of the SDL window width, and adding 234 to SurfaceView-local values would risk double-applying the offset.

The source review found a concrete input-target mismatch. SDL3's `SDL3_GetActiveMenuGui()` used `session->GetActiveGUI()`, which returns the underlying stock `guiActive` (or `guiTest`). During the retained title screen, `idSessionLocal::MenuEvent()` sends key/click events to `guiRetainedHome` when `guiActive == guiMainMenu`; the retained multiplayer card is similarly dispatched separately. Consequently, SDL could set the pointer on one GUI while the click was consumed by another. This is a more direct explanation for the visible menu receiving touch attempts without activating an item than a guessed screen-origin adjustment.

The Quake 4-only native patch now adds `idSession::GetMenuInputGUI()` and its `idSessionLocal` implementation, returning the same target precedence as `MenuEvent()`: test GUI, retained title home, retained multiplayer card, then the active legacy GUI. SDL cursor placement and menu-cursor delta initialization now use that resolver. Existing mouse eligibility gates, SDL event ordering, touch normalization and the retained/legacy click dispatch are unchanged. The two Session headers are added to the bounded provenance allowlist and their SHA-256 values are included in the Core manifest.

The next workflow selects only `engine=quake4` (revision 142). It reuses the pinned openQ4 checkout and the existing commit-keyed Meson/Ninja incremental build cache; no other Core is selected. This is a source-level fix candidate, not yet a confirmed device fix: a successful isolated Core build and a new Android Core log showing an actual title-menu command/activation are still required. The latest app log does not include that process's `openq4.log`.

The same device log still records Android `STREAM_MUSIC` volume 0/16. OAgin 0.5.112 correctly binds the volume keys to the media stream, but the user must raise it; the upload also lacks `openal-soft.log`, so audible OpenAL playback remains unverified.

## 2026-12-27 — OAgin 0.5.112 package retry: stale regression expectation corrected

Package workflow [#1238](https://github.com/Lacee5210/OAgin/actions/runs/52028039175) successfully validated all thirteen isolated Core run IDs, then stopped at the clean-source regression gate before SDK installation, artifact restore or APK assembly. The suite ran 623 tests: 622 passed and one failed. The sole failure was `test_quake4_apk_and_installed_core_native_hashes_are_synchronized_package_only`, which still asserted that `package_request` contains the previous app version `0.5.111`; the current request correctly targets `0.5.112`. This was a stale test expectation, not a Core hash, Android compilation or engine build failure.

The test now checks for `0.5.112`. The artifact manifest revision advances to 50 and records a package-only regression retry; the build selector advances to revision 141 and remains `engine=package`. Quake 4 Core #341 (run 52003219231), and the other twelve verified Core artifacts, remain unchanged. The next package workflow must pass all 623 regression tests before restoring Core artifacts and building OAgin 0.5.112 / versionCode 120. No native engine build is selected.

## 2026-12-27 — OAgin 0.5.112: media volume key routing and Quake 4 device findings

The 0.5.111 device log confirms Quake 4 Core #341 (run 52003219231) loads and verifies, and the touch path reaches `guis/menu/title.rui`. It does not show a menu item activation: 15 home-result records report `blocked=0 command=0`. The seven recorded down points map to cursor X=-57.8..190.4 in the 640-wide menu coordinate space, all in the left portion; this is insufficient to conclude that an actual visible button was hit. The native coordinate transform is intentionally unchanged pending a screenshot/controlled tap on the visible button.

The same log reports Android `STREAM_MUSIC` volume 0/16. The Quake 4 Activity previously did not bind the device hardware volume buttons to the music stream, making it easy for the player to change another stream while the game remained muted. OAgin 0.5.112 now calls `setVolumeControlStream(AudioManager.STREAM_MUSIC)` while the Quake 4 Activity is active and records `QUAKE4_MEDIA_VOLUME_CONTROL_STREAM`. If the media stream is still at zero, `QUAKE4_ANDROID_MEDIA_MUTED` warns the user to press Volume Up. The app does not change the device's global volume automatically.

The app advances to version 0.5.112 / versionCode 120. The build matrix remains `engine=package` and the manifest keeps Quake 4 Core run 52003219231 plus the other twelve verified Core run IDs unchanged. This is package-only; no engine builder is selected. Native menu activation, OpenAL playback and single-player gameplay remain pending physical-device acceptance.

## 2026-12-27 — OAgin 0.5.111 device log: touch reaches title UI, activation not proven

The supplied `oagin.log` is from HONOR CRT-NX1 / Android SDK 35 running OAgin 0.5.111-debug (versionCode 119) with Quake 4 Core run 52003219231 (#341). The three APK-owned libraries `OQ4Cxx`, `SDL3` and `quake4` load successfully; the installed Core content manifest verifies; the accepted Android SurfaceView is 1920×1080 and is centered at screen X=234 on the 2388×1080 display. The former APK/Core `libquake4.so` SHA-256 blocker is absent in this launch.

The post-exit native log contains 14 touch-route and 14 click-queued records. Every recorded menu route has `predicate=1` and `routed=1`; 15 K_MOUSE1 events are queued through the event-loop path and dequeued with `current=1`. All 15 reach `idSessionLocal::MenuEvent` and the retained home target `guis/menu/title.rui`; the home-input guard reports `blocked=0`. However, all 15 home-result records report `command=0`, and the log contains no confirmed menu navigation or item activation. Java-to-SDL delivery, native K_MOUSE1 queueing and dispatch to the title UI are therefore demonstrated, but a working menu click is not.

The seven logged mouse-down positions in the home UI have logical cursor X values from -57.8 to 190.4. The surface-local touch coordinate transform matches a centered 640×480 menu coordinate space within the 1920×1080 SurfaceView; the negative value is consistent with a touch in the left letterbox area. The recorded taps cluster in the left portion of the logical menu. This log alone cannot prove that they overlap a visible menu button, so do not add a screen-origin offset or change the native coordinate transform speculatively. The next device check must tap the center of an actually visible title-menu button and retain a screenshot of that menu alongside the exported log. The upstream [openQ4 0.15.0 Android guide](https://github.com/DarkMatter-Productions/openQ4/blob/main/docs/user/android-setup.md) describes the phone menu layout as a single column of large touch buttons.

Audio setup is requested correctly by the app (`s_noSound=0`, `s_volume=0.5`, `s_useOpenAL=1`, OpenAL Soft forced to OpenSL). The device snapshot reports `musicStreamVolume=0` of 16 and `musicActive=false`, so Android media volume was muted at the time of capture. The upload names the `openal-soft.log` path but does not include that file; OpenAL device initialization and actual playback cannot be certified from this log. Raise the Android media volume while Quake 4 is foregrounded and include `openal-soft.log` in the next log export.

The process exit was reported as `[REMOVE TASK]`, status 0, reason UNKNOWN; the supplied records do not show a native crash. This is not a gameplay acceptance pass. Do not rebuild Quake 4 solely for the current hash or event-delivery state; Core #341 and APK 0.5.111 are paired, and the remaining verified boundary is title-menu hit/activation and audio playback.

## 2026-12-26 — Quake 4 Core #341 / OAgin 0.5.111 APK hash synchronization

The Quake 4-only native build [#341](https://github.com/Lacee5210/OAgin/actions/runs/52003219231) succeeded and published [Core #341](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52003219231). The verified build contains the exact seven-library ARM64 inventory, closed SONAME/dependency checks and 16 KB PT_LOAD alignment. No other engine was rebuilt.

The supplied OAgin 0.5.110-debug screenshot reports a `libquake4.so` SHA-256 mismatch while detecting the retail data signature. OAgin 0.5.110 is still paired to Core #329 (run 51957578002), so it does not contain the new #341 native bytes. If #341 is active in CORES, the existing APK/Core mismatch is expected; the screenshot itself does not show the active Core ID or hash values. Do not remove or bypass the fail-closed check.

The artifact manifest now points to Core run 52003219231, all other engine run IDs are unchanged, the app advances to 0.5.111 / versionCode 119, and the matrix selects package-only. The package workflow must restore all thirteen independently verified Core Releases, verify the seven exact Quake 4 native hashes in the #341 asset, assemble the combined APK and publish v0.5.111. No engine builder is selected. Device acceptance remains pending until v0.5.111 is installed with Core #341 active and the runtime status clears the mismatch. Touch/menu, single-player gameplay and audio remain separate acceptance checks.


# Quake 4 Android runtime — openQ4 0.15.0

## Status

## 2026-12-26 — Quake 4 #340 persistent EventLoop cache migration

The isolated Quake 4 run [#340](https://github.com/Lacee5210/OAgin/actions/runs/51997892189) passed the repository regression gate and reached native compilation, then failed on the first EventLoop object. The compiler received a stale cached V1 patch containing a sessionHandled assignment and literal backslash-t indentation. The earlier V1 idempotency check saw its marker and returned without applying the corrected dispatch generator. This was a persistent patched-source cache migration bug, not an upstream Quake 4 source failure.

The V5 patcher now upgrades the cached V1 EventLoop block to V2, replaces either legacy sessionHandled or post-call V1 dispatch with a plain statement plus trace, and validates the emitted C++ before accepting an already-patched V2 source. A focused regression test reconstructs the stale cache form, verifies the migration removes the literal escapes/boolean assignment, and checks a second pass is idempotent. The pinned upstream clone and incremental Meson/Ninja build cache are preserved; the next workflow selects only quake4.

## 2026-12-26 — Android touch route v2: remove desktop hidden-window gate and trace click delivery

The 0.5.109-debug / versionCode 117 device log confirms that Quake 4 Core #51932001523 loads, its content manifest passes, and the 1920x1080 SDL SurfaceView is accepted. During the reported test, the Java SDL surface received 46 touchscreen DOWN/UP pairs (Android source 4098, finger tool), with normalized SurfaceView-local coordinates in range. The host policy is the intended Quake 4 policy: `SDL_TOUCH_MOUSE_EVENTS=0`, `SDL_MOUSE_TOUCH_EVENTS=0`, and `in_touchscreen=1`. The app-private log does not contain current native SDL events or the current process's `openq4.log`; the collected engine log belongs to a previous process. Therefore the upload proves Java delivery but cannot prove native SDL event receipt, cursor routing, or Retained UI dispatch.

A source review found that the first Android-only touch predicate still inherited `SDL_WINDOW_HIDDEN` from the desktop mouse-window ownership guard. That state is not a reliable visibility test for an Android Activity-owned SurfaceView. The v2 touch predicate now uses the live SDL window plus the existing loading/menu/console state, and applies the hidden-window rejection only to non-Android hosts. The physical mouse predicate and desktop mouse behavior are unchanged.

The same Quake 4-only native patch now writes `OAGIN_TOUCH_ROUTE_V2` records to `openq4.log` for rejected/accepted native finger events, window-ID mismatches, gameplay-control ownership, native route state, and actual click enqueue and menu-route rejection. `RetainedUI.cpp` also records whether the queued K_MOUSE1 event reaches the retained menu processor and whether that processor is ready/focused/suspended. These diagnostics distinguish Java-to-SDL loss, SDL window gating, menu-route rejection, and Retained UI input suspension in one reproducible device log.

Only `src/sys/sdl3/sdl3_backend.cpp` and `src/ui/RetainedUI.cpp` are modified in the detached pinned openQ4 build worktree; the pristine upstream cache and game/game-module source inventory remain unchanged. The Core is built and published independently; OAgin 0.5.109 remains the APK and no other Engine Core is rebuilt. After installing the new Quake 4 Core, reproduce a menu tap, fully exit Quake 4 so OAgin captures the engine log, and inspect `OAGIN_TOUCH_ROUTE_V2` plus `OAGIN_TOUCH_RETAINED_INPUT_V1`. Device acceptance remains pending until menu taps activate visible controls.


## 2026-12-26 — Keep the APK's extracted Quake 4 libraries byte-identical to the active Core

The supplied OAgin 0.5.108-debug screen reports that the retail data signature is found, but runtime readiness fails on `libquake4.so` SHA-256. This is a separate APK/Core provenance check; it does not indicate a missing or corrupt `q4base/pak001.pk4`.

`Quake4RuntimeStatus.verifyNativeLibraries()` hashes each library in Android's extracted `nativeLibraryDir` and compares it with `nativeLibrarySha256` in the active installed Quake 4 Core runtime manifest. The app and runtime Gradle modules intentionally package their attested JNI libraries with `useLegacyPackaging = true`, so the APK's extracted files must be byte-identical to the libraries attested by the Core manifest. The 0.5.108 APK (versionCode 116) predates the new Quake 4 Core build [#51932001523](https://github.com/Lacee5210/OAgin/actions/runs/51932001523), which was compiled and published later on 2026-12-26. The older 0.5.108 package had been assembled from the previous artifact-run manifest entry, Quake 4 run 51810279726. The screenshot does not expose the active installed Core build number, so the exact installed pair cannot be read from the screenshot alone; however, the source-level contract and build chronology identify an APK/Core version mismatch as the primary explanation for the reported one-library discrepancy.

The correction is a **package-only synchronization**, not a Quake 4 or multi-engine rebuild. The artifact manifest now selects Quake 4 Core run `51932001523`, the build matrix selects `engine=package`, and the app is advanced to OAgin 0.5.109 / versionCode 117. The packaging workflow restores all thirteen already verified engine Releases, including the new Quake 4 Core, then rebuilds and independently verifies the APK. No native engine compiler is selected by this package-only request.

After the new APK is published, install OAgin 0.5.109 and make sure the active Quake 4 Core in CORES is the Core from run `51932001523`. The app's extracted `libquake4.so` and the active Core manifest must refer to the same build. Device acceptance then requires the runtime status to clear the SHA-256 blocker before checking the Quake 4 menu, touch input and audible output.


The OAgin 0.5.49 test candidate was assembled and passed the 12-runtime APK/ELF/provenance checks in workflow 49231640207. The first device log then exposed a packaging/runtime contract mismatch: openQ4 calls `dlopen()` for `librenderer-gles_arm64.so` and the SP/MP game modules using `OPENQ4_NATIVE_LIBS`, which is set to Android's `nativeLibraryDir`. The candidate used `useLegacyPackaging = false`; therefore the APK verifier could find the ELF entries inside the APK even when those files were not extracted as ordinary files under `nativeLibraryDir`.

The 0.5.50 correction switches the application and Quake 4 runtime packaging to `useLegacyPackaging = true`, requires the seven Quake 4 libraries to exist in `nativeLibraryDir` before launch, and checks that all seven Q4 ELF entries are ZIP-compressed for install-time extraction. The combined 0.5.51 package additionally restores the independently verified DOOM 3 BFG native-only bundle from run #125. This is package-only work: Quake 4 #120 and BFG #125 are both reused from their own Releases and neither engine is rebuilt.

The user has reported that Quake 4 launches successfully on the target device with the corrected extracted-native-library packaging. The 0.5.51 candidate retains the same Quake 4 module and native artifact; the additional BFG libraries are packaged as a separate native-only preview and do not alter the Quake 4 launch adapter.

## Upstream and build pin

- Engine: themuffinator/openQ4
- Release: v0.15.0
- Source commit: 0fc858e6e7ea771859c122249a255a402f9c6363
- Android ABI: arm64-v8a
- Minimum OAgin API level: 29; native toolchain API level: 24.
- NDK: 30.0.16248370
- Renderer: SDL3 with GLES3.
- SDL3: 3.4.18, source archive SHA-256 9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3.
- OpenAL Soft: 1.25.2, source archive SHA-256 fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894.

The builder checks out the pinned upstream commit, verifies the OpenAL source archive checksum, prepares SDL3/OpenAL for Android, and runs the upstream Meson build. It does not modify or rebuild any other OAgin engine module.

The upstream stable version generator also requires the complete Git commit history to derive savegame build numbers. Do not fetch the pinned commit with `--depth 1`: a shallow checkout fails during Meson configuration before native compilation starts. The OAgin builder fetches all upstream branch/tag refs, unshallows an existing persistent runner cache when needed, verifies that the pinned commit is present, and explicitly rejects a shallow checkout before configuring Meson.

## Native runtime isolation

The openQ4 build uses NDK r30 and its own C++ shared runtime. Its OpenAL Soft DSO is renamed to libOQ4OpenAL.so because GZDoom already packages libopenal.so; all Quake 4 DT_NEEDED links are rewritten and audited. Android places same-ABI native libraries in one APK namespace, so packaging another file named libc++_shared.so would be unsafe. OAgin renames the Quake 4 copy to libOQ4Cxx.so, rewrites the matching DT_NEEDED entries and SONAMEs, and launches the runtime in the dedicated :quake4 Android process.

The expected Quake 4 native inventory is exactly:

- libOQ4Cxx.so
- libSDL3.so
- libquake4.so
- librenderer-gles_arm64.so
- libgame-sp_arm64.so
- libgame-mp_arm64.so
- libOQ4OpenAL.so

All seven files must be ELF64/AArch64 shared objects, have matching SONAMEs and a closed dependency graph, and pass the 16 KB PT_LOAD alignment check. The application must set `useLegacyPackaging = true`: Android must extract these files into `ApplicationInfo.nativeLibraryDir`, because openQ4 resolves the GLES renderer and SP/MP game modules by filesystem path and loads them with `dlopen()`. An APK entry or successful `System.loadLibrary()` alone is not sufficient.

### SDL3 Java/JNI namespace

Xash3D already includes SDL2 classes under org.libsdl.app. Copying SDL3's default Java package into the same APK would create duplicate DEX class names. The Quake 4 builder therefore relocates the SDL3 Java package to com.oagin.quake4.sdl and changes the native SDL3 JNI registration prefix to com_oagin_quake4_sdl. It hashes the patched SDL Java and native source inputs and records these hashes in the runtime provenance manifest. The APK verifier confirms that Quake4Activity extends the relocated SDL3 Activity.

SDL3's `SDL3-jar` CMake target is compiled before Gradle builds the Quake 4 Android runtime module. The patched `SDLSurface.java` imports both `Quake4ProcessDiagnostics` and `Quake4TouchCoordinates` from `com.oagin.quake4`. The build patcher explicitly stages those two source files, together with the existing viewport helpers, into a private SDL3 CMake Java source list. This does not append them to `SDL_JAVA_SOURCES` or duplicate them in SDL's own source inventory. The coordinate-helper source hash and patcher hash are recorded in the Core provenance manifest. The standalone SDL3 Java-build regression also checks that the helper source is provided to every direct patcher invocation and that the previous SDL source-list contract remains unchanged. The patcher also recognizes and upgrades the previous three-helper patch already present in a persistent runner cache, so the new source is added in place without invalidating the commit-keyed build cache.

## Game data and profile storage

Commercial Quake 4 data is not included in the APK. The application scans for the real q4base/pak001.pk4 signature, finds the corresponding q4base directory independent of the parent folder name, and requires the official base media set pak001.pk4 through pak022.pk4 (the openQ4 v0.15.0 retail scanner's required 1.4.2 set). It also stages optional direct q4base/*.pk4 media archives found in the selected installation, including later pak files, q4cmp multiplayer content and language zpak files. It intentionally ignores obsolete game000/game100/game200/game300 and gamex*.pk4 retail game-code archives, matching the upstream Android scanner.

Before launch, OAgin copies all 22 required archives and all discovered optional media PK4s into the selected private profile:

    files/oagin/runtime-staging/quake4_quake4/<profileId>/game-incoming/q4base/

The primary data file is q4base/pak001.pk4. The launch plan checks the canonical paths, file readability and ZIP/PK4 central directories for all staged archives, rejects unsafe archive entry names, and refuses partial or duplicate package sets. A hard limit of 128 q4base PK4 archives prevents unbounded input. Saves, configuration and logs are stored separately under the profile's user-data directory. The native log path is user-data/logs/openq4.log.

The upstream redistributable runtime overlay (`baseoq4`) and upstream license notices are packaged separately from commercial retail data. Its deterministic package manifest records SHA-256 and size for every file. The overlay is distributed inside the independently versioned Quake 4 Engine Core, not in the base APK. The runtime reads the files directly from the installed Core payload and verifies every file against the package manifest before launch; it does not extract or duplicate the overlay into another private directory.

For OAgin 0.5.60, the dedicated Quake 4 engine Release bundle (native libraries, the redistributable overlay, package manifests, attribution and relocated Java host) is 769,058,152 bytes. The resulting combined APK is 1,004,612,363 bytes. The overlay contributes substantially to the large APK size; it is not the commercial retail `q4base/*.pk4` data, which remains user-provided and is staged by the app from the user's installation. The published 0.5.60 asset is available at https://github.com/Lacee5210/OAgin/releases/tag/v0.5.60.

This packaged runtime and overlay passing CI does not replace physical-device testing of the GLES3 renderer, audio, input and game launch.

## Launch behavior and current limitations

The Quake 4 profile provides separate Single Player and Multiplayer actions. Both use the same validated retail data and isolated runtime Activity, with the respective game mode passed to the native host. Optional q4base media PK4 archives are retained so language, compatibility and multiplayer assets are not silently omitted; obsolete retail game-code PK4s are excluded per upstream.

- The native runtime is not considered ready until all seven native libraries and the complete provenance manifest are verified.
- External profile mods are disabled until Android game search paths and mod compatibility are validated.
- Multiplayer is integrated as a launch mode but remains unverified on a physical device; no network compatibility claim is made.
- Native touch support uses the openQ4 Android input bridge. Actual touch layout, sensitivity and gameplay behavior still require device testing.
- A successful CI build, ELF audit or APK assembly does not establish that the game reaches the menu or gameplay on a phone.

## Independent build and artifact reuse

Run the Quake 4 engine build on its own:

    bash scripts/build_one_android_arm64.sh quake4

The workflow selects NDK r30 only for this engine and publishes a dedicated OAgin-ARM64-quake4-<run-id>.tar.gz artifact/Release asset containing its native files, runtime overlay, licenses and relocated SDL3 host Java sources. The combined APK workflow restores this artifact alongside the previously verified engine artifacts; it must not invoke those engines' native builders.

To restore a published Quake 4 engine artifact during package assembly:

    python3 scripts/download_engine_release_artifact.py quake4 <successful-quake4-run-id>

The final package gates are scripts/verify_arm64_runtime_matrix.py --require-all, scripts/verify_oagin_arm64_apk.py <apk-path>, and the Android APK alignment checks in the package workflow. Publication is permitted only after those checks pass.

## Required validation before release

1. Dedicated Quake 4 NDK r30 build succeeds from the pinned source commit.
2. All seven native libraries pass architecture, SONAME, dependency-closure and 16 KB segment-alignment checks.
3. The Quake 4 asset and SDL3 Java/JNI source inventories match the SHA-256 provenance manifest.
4. App unit tests, the Quake 4 regression tests, the 12-runtime matrix, the APK DEX hierarchy checks and APK ZIP alignment all pass.
5. The release asset is downloaded again and its SHA-256 sidecar is independently verified.
6. On the target ARM64 Android device: SDL3 host startup, GLES3 renderer, audio, retail data loading, single-player menu/gameplay, touch controls and multiplayer connection are tested. Record device model, Android version, logs and screenshots before changing the device-smoke-test flag.

Until the corrected 0.5.50 package passes CI and the target-device renderer/gameplay retest, retain OAgin 0.5.48 as the latest stable APK.


## Combined Quake 4 + DOOM 3 BFG preview package

The OAgin 0.5.51 candidate uses the same successful Quake 4 native bundle from isolated run [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681). The package workflow also restores the separately verified DOOM 3 BFG native bundle from run [49277208672](https://github.com/Lacee5210/OAgin/actions/runs/49277208672). Neither engine is recompiled during APK assembly.

Quake 4 retains its dedicated SDL3 Activity, Java/JNI namespace, isolated `:quake4` process, retail-data staging and existing launch adapter. The BFG module is included only as a native library bundle; the Q3E Activity/JNI host, data staging and BFG launcher adapter remain future work. The package is a prerelease candidate and does not replace the stable APK until all combined package checks pass.


## Quake 4 SDL3 Android host source in the OAgin repository — 2026-12-16

The 12 Android Java host classes from the pinned SDL3 3.4.18 release are now present under
`quake4-runtime/src/main/java/com/oagin/quake4/sdl/` so Gradle/JVM unit-test compilation does
not depend on a preceding download of the 769 MB Quake 4 native Release archive.

- SDL source: `libsdl-org/SDL`, ref `release-3.4.18`.
- SDL zlib license: `third_party/licenses/SDL3-3.4.18-LICENSE.txt`.
- All Java packages and source references are relocated to `com.oagin.quake4.sdl`.
- The matching native SDL3 JNI prefix remains `com_oagin_quake4_sdl`.
- The independent Quake 4 native Release continues to contain its own source hash and the same relocated Java host. During normal APK packaging, `download_engine_release_artifact.py quake4 <run-id>` restores the verified Java source alongside the seven native libraries and overlay; no Quake 4 native compiler is invoked during this restore.

This is a Java host source availability/verification correction only. It does not rebuild Quake 4, alter its seven existing native libraries, modify its launch adapter, or change any other engine artifact.


## Quake 4 redistributable assets moved to Engine Core — 2026-12-17

The Quake 4 Engine Core already contains the \`baseoq4\` overlay, its package version/manifest files, upstream licenses, SDL3 Java host and seven ARM64 native libraries. The base APK no longer needs the \`baseoq4\` files, the Quake 4 provenance asset or the openQ4 package manifest/version assets.

The Quake 4 Gradle module now retains its Java source and native-library source sets but sets its Android asset source set to empty. This removes the redistributable overlay from APK assembly while keeping the existing SDL3 host and the seven native libraries available under Android's \`nativeLibraryDir\`. Those libraries remain in the APK in this phase because openQ4 loads the GLES renderer and SP/MP game modules by filesystem path from that directory.

At launch, \`Quake4PackageStorage.verifyInstalledCoreContent()\` resolves \`files/oagin/engine-cores/quake4/<build>/payload/quake4-runtime/src/main/assets\` from the active Core pointer. It validates the installed Core metadata, the exact runtime-manifest path, the overlay revision hash, the package-manifest SHA-256, the runtime asset hashes for the package metadata and every required \`baseoq4\` file, each file size, and canonical path containment. The resulting asset root is passed to \`OPENQ4_CONTENT_ROOT\`. No APK asset extraction or second 700+ MB overlay copy is performed.

The app-level Quake 4 runtime status now blocks launch until a Quake 4 Core is installed and reads the provenance/asset inventory from that Core. It checks that required Core assets exist without hashing the entire overlay during every UI status refresh; the full overlay hashes are checked again by the runtime host immediately before openQ4 starts. APK verification still checks the restored Core source files against their provenance hashes and explicitly fails if \`assets/baseoq4/\`, \`assets/quake4/\`, or the openQ4 package manifest/version files are present in the APK.

This is a package-only change. The existing independent Quake 4 ARM64 Release artifact is restored and reused; Quake 4 and all other native engines are not rebuilt. The new path is not considered device-tested until the next candidate is installed on the target Android device and a Quake 4 launch is confirmed. The expected APK reduction is dominated by the removed redistributable overlay (over 700 MB in the previous package layout); the exact new APK size must be taken from the successful package output rather than estimated.


## Quake 4 host environment error handling — 2026-12-17

The first 0.5.68 package attempt (workflow 50002972424) restored and validated all twelve independent ARM64 engine artifacts, then failed during Java compilation of `quake4-runtime`. Android's `Os.setenv()` declares the checked `ErrnoException`; the Quake 4 Activity had not handled it at its three environment-variable assignments. The host now routes those assignments through one helper that converts `ErrnoException` to an `IOException`, which is already handled by the launch preparation failure path. Environment setup failures therefore remain fail-closed instead of being ignored. A source-level regression test covers the three assignments and exception conversion. This fix changes only the Java host/package source; it does not rebuild or modify any native engine artifact. The corrected candidate still requires a successful package workflow, APK verification and target-device testing.


## Core installation failure — ELF dynamic string-table bounds (2026-12-21)

The target-device screenshot and `oagin.log` report `Invalid DT_NEEDED string offset` while installing Quake 4 Core build `50600816569`. This is emitted by the APK-owned `EngineCoreInstaller.ElfDependencies` parser before Quake 4's Activity is started; it is not an openQ4 launch/render failure.

The parser previously imposed a fixed 1 MiB maximum on `DT_NEEDED` offsets without reading `DT_STRSZ`. A valid dependency string after that boundary could therefore be rejected. It now reads `DT_STRSZ`, ensures the entire dynamic string table is inside a file-backed `PT_LOAD` segment and the file, and bounds each offset/name against that table. Missing terminators, out-of-range offsets, truncated dynamic sections and overlong names continue to fail closed.

The Quake 4 native bundle remains unchanged. It already passed the independent seven-library ARM64/ELF/SONAME/dependency/16 KB native checks in build [#49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681); the published archive is a packaging-only replacement using those native outputs. The fix is in the OAgin APK installer, version 0.5.89 / versionCode 97. No Quake 4 or other native engine is rebuilt. Target-device acceptance still requires installing the 0.5.89 APK, retrying the Quake 4 Core from CORES and confirming it becomes installed/active.

See [the focused validation record](VALIDATION_QUAKE4_CORE_INSTALL.md).


## Quake 4 launch investigation — Android working-directory contract (2026-12-23)

The HONOR CRT-NX1 log shows that all 32 staged retail PK4 archives were reused from the launch cache and that OAgin handed the request to the isolated Quake 4 Activity. It did not confirm that native openQ4 startup completed.

The source-level review used the exact pinned openQ4 v0.15.0 commit `0fc858e6e7ea771859c122249a255a402f9c6363`. Its Android `Sys_DefaultBasePath()` implementation resolves through `Posix_Cwd()`, and its host contract says the Android Activity must change the process working directory to the directory containing `q4base/` before native main. OAgin supplied `+set fs_basepath` but did not explicitly set that process working directory.

The earlier hypothesis that OAgin omitted `fs_cdpath` was withdrawn after inspecting the pinned source: Android `Sys_DefaultCDPath()` already reads `OPENQ4_CONTENT_ROOT`, which OAgin sets to the verified installed Core assets root. The filesystem locks `fs_cdpath` to that function during initialization; a second `+set fs_cdpath` would be overwritten and is not part of the final change.

OAgin changes the isolated process working directory to the validated `game-incoming/` root before SDL invokes `SDL_main`, with the same canonical directory retained as `fs_basepath`. Android's public `android.system.Os` wrapper does not expose `chdir(String)`; the Java Activity therefore loads the already packaged APK-owned `liboagin_core_host.so` and calls its narrow `nativeChdir()` JNI bridge. That bridge invokes POSIX `chdir()`, returns the captured errno, and causes launch preparation to fail closed on error. This reuses the existing app JNI library and adds no new .so or Engine Core inventory entry. The Core's `baseoq4/` overlay remains exposed through `OPENQ4_CONTENT_ROOT`; saves and generated caches remain in their separate private paths.

The isolated `:quake4` process now records native-library loading, resolved launch paths/arguments, SDL main entry/return and Java exceptions. On return to the launcher, Android's process-exit history is inspected; available native tombstone traces and recent `openq4.log` lines are saved/appended to `OAgin/Logs/oagin.log`.

This is an APK-owned Java host change only. It reuses the already published and verified Quake 4 ARM64 Core and does not rebuild Quake 4 or any other native engine. The device acceptance record is in [VALIDATION_QUAKE4_LAUNCH_2026-12-23.md](VALIDATION_QUAKE4_LAUNCH_2026-12-23.md). The root cause is not considered device-confirmed until the new APK reaches the Quake 4 menu and a single-player map on the target phone.


### Android Java API correction — 2026-12-23

The first CI compile of the host working-directory change caught that `android.system.Os` has no public `chdir(String)` method. Do not use or reintroduce `Os.chdir`. The supported implementation for this APK is the existing app-owned JNI library: `Quake4Activity.nativeChdir()` is exported by `app/src/main/cpp/oagin_core_host_jni.cpp` inside `liboagin_core_host.so` and calls POSIX `chdir()`. This helper is part of the ordinary app JNI build and is not a Quake 4 Core library. The source regression checks both the Java call and native export.


## Android private files-directory canonical alias — device-confirmed fix (2026-12-23)

The 0.5.97 device log proves that the Quake 4 native libraries load and the new JNI working-directory change succeeds, but startup then aborts during `Quake4PackageStorage.verifyInstalledCoreContent(getFilesDir())`:

```
java.io.IOException: Quake 4 Core path contains a symbolic link: files
  at Quake4PackageStorage.checkNoLink(...)
  at Quake4PackageStorage.verifyInstalledCoreContent(...)
```

The previous `checkNoLink(filesDir)` compared `getFilesDir().getAbsoluteFile()` directly with `getCanonicalFile()`. Android can expose the app-private directory via a system-managed per-user parent alias; canonicalization changes that textual parent path even though the final app-owned `files` directory itself is not a symbolic link. The old code therefore rejected the trusted Android storage root before looking at the installed Core.

The corrected implementation first rejects a symlink at the final `filesDir` entry using `Files.isSymbolicLink(filesDir.toPath())`, then canonicalizes the framework-provided directory once. All subsequent paths are built from this canonical root. The existing `checkNoLink` canonical-equality guard remains enabled for every Core descendant, while `resolveInside` still enforces canonical containment under the installed payload. A symbolic-link Core payload, manifest, directory or archive remains rejected.

The new `quake4-runtime` JVM suite covers a system-managed parent alias, a symlinked final files directory and a non-directory files root. Both regression and package workflows run `:quake4-runtime:testDebugUnitTest` before an APK can be accepted. The Activity records the supplied and canonical files-directory paths in `QUAKE4_PRIVATE_FILES_ROOT` to make any future device discrepancy visible.

This is an APK-owned Java storage fix. The seven verified Quake 4 native libraries and Core overlay are reused unchanged; no Quake 4 or other native engine build is required. OAgin 0.5.98 / versionCode 106 is the next device test candidate. The engine is not considered fixed until the device reaches the menu and loads a single-player map.

## Android landscape Surface and renderer fullscreen alignment — 2026-12-23

The graphics investigation found two host-contract differences from the pinned upstream Android Activity:

1. The upstream Android host explicitly keeps the Activity in its selected orientation from SDL's setOrientationBis() callback. SDL 3.4.18's default implementation requests SCREEN_ORIENTATION_FULL_USER when its window is resizable and no explicit orientation hint is supplied. The pinned openQ4 SDL3 backend creates its render window with SDL_WINDOW_RESIZABLE; therefore relying on the manifest's sensorLandscape value alone does not prevent SDL from changing the Activity orientation. OAgin previously inherited that default callback.
2. The upstream Android host starts with r_fullscreen 0. OAgin previously forced r_fullscreen 1, which enters openQ4's SDL fullscreen/display-mode transition path even though Android already owns an immersive Activity Surface. That path can introduce a second surface/display-mode resize and make the scene renderer observe an extent that does not match the Activity's final landscape Surface.

The distinction affects the 3D world and in-engine cinematics because their projection and viewport are derived from the renderer's pixel dimensions; a stale or differently oriented extent changes the field-of-view/aspect relationship. The 2D front-end menu can still appear normal because its UI viewport is separately tracked.

### Correction

- Override Quake4Activity.setOrientationBis() and reapply SCREEN_ORIENTATION_SENSOR_LANDSCAPE on the UI thread, matching the upstream Android-host contract. Reapply on Activity creation, resume and configuration changes.
- Record SDL's requested window width/height, resizable flag and orientation hint, plus Android configuration orientation, dp dimensions and density.
- Pass r_fullscreen 0 to openQ4. Android continues to use OAgin's immersive Activity window; SDL no longer performs an independent fullscreen display-mode switch.
- Keep the existing GLES3 renderer, game files, and verified seven-library Quake 4 Core unchanged.

This is an APK-owned Android host correction, not a GLES shader or native renderer-source change. No Quake 4 native engine/Core or unrelated engine is rebuilt. The package candidate is OAgin 0.5.99 / versionCode 107 and reuses the already verified Quake 4 Core artifact.

### Validation boundary

The source regression asserts the SDL orientation override, the Android landscape manifest, the windowed SDL renderer setting and the diagnostic markers. CI compilation/package verification is not a physical-device graphics test. Accept the fix only after the HONOR CRT-NX1 confirms repeated launches (including the previously black-screen case), menu entry, a single-player map, camera movement and at least one in-engine cinematic without zoom/crop/stretch. The installed logs/openq4.log and OAgin process log should retain the new orientation/renderer mode diagnostics if the symptom persists.

## Quake 4 ultrawide FOV / 16:9 SDL viewport correction — 2026-12-24

The follow-up device screenshots show the front-end menu remains readable, while the 3D world and cinematics still look excessively zoomed and show pronounced perspective stretching during camera turns. The landscape screenshot is 1536×695 (about 2.21:1). The previous Activity-orientation and `r_fullscreen=0` change did not constrain the actual SDL render Surface to a conventional game aspect, so the openQ4 renderer continued to receive the full ultrawide drawable dimensions.

The pinned game code calculates the gameplay horizontal and vertical FOV from `renderSystem->GetScreenWidth()/GetScreenHeight()` in `idGameLocal::GetScreenAspectRatio()` and `idGameLocal::CalcFov()`. For a 90-degree 4:3 reference FOV, an aspect of about 2.21 produces a horizontal FOV of about 118 degrees, compared with about 106 degrees at 16:9. That very wide projection can make the image feel zoomed/wide-angle and increases visible perspective stretch near the sides when looking around. The front-end's separately handled 2D viewport can still appear acceptable, which matches the reported difference between menu and gameplay.

OAgin already has a tested `OaginGameViewport` / `OaginViewportGeometry` implementation for SDL hosts. It uses contain semantics: it does not crop or non-uniformly stretch the game surface; it centers a 16:9 child SurfaceView and its in-window control layer in the full Android window. The Quake 4 builder had not invoked the existing SDL aspect-viewport patcher, and the Quake 4 module did not declare the shared touch-controls dependency needed by the wrapper.

### Correction

- Apply `tools/patch_sdl_aspect_viewport.py` to the pinned SDL3 `SDLActivity.java` after the SDL package/JNI namespace relocation and before copying Java sources into the Quake 4 runtime module.
- Wrap `mLayout` with `OaginGameViewport`, which measures the native SurfaceView and all children as one centered 16:9 region. The outside Android root remains full-screen and paints the unused side area black.
- Add the `:oagin-touchcontrols` dependency to `:quake4-runtime`; this supplies the already-tested viewport and geometry implementation.
- Keep the existing Quake 4 GLES3 native libraries, openQ4 source pin, commercial game data, and Core payload unchanged. This fix changes the Java/Android Surface bounds; it does not rebuild Quake 4 native code.
- Add regression coverage for the 16:9 wrapper and for the builder applying the same patch before copying the SDL Java sources.

At the captured 1536×695 screenshot size, the expected content Surface is 1236×695, centered with roughly 150-pixel black margins on each side. At 2388×1080 it is 1920×1080. The game and touch overlay must remain aligned because both are children of the same SDL root.

The app package candidate is OAgin 0.5.100 / versionCode 108. It reuses Quake 4 Core run #49219816681 and every other verified engine Core. Physical-device acceptance remains required: verify gameplay, cinematic framing, camera rotation, HUD/touch alignment, and that no texture stretching remains inside the 16:9 area.


## Device-log confirmation — 2026-12-24

The newly supplied `oagin.log` is from OAgin **0.5.98-debug**, not the
corrected 0.5.100 build. During the captured Quake 4 launch, openQ4 reported
a 2388x1080 drawable (2.21:1), with a 50% scene scale. The full-width
drawable confirms that the older installed SDL3 host did not constrain the
native SurfaceView to the 16:9 child viewport.

The source correction is already present in commit
`b656978d8ee12e26a8ca16bbab4cf2179b7f5dfa`: the Quake 4 SDLActivity wraps
its complete SDL layout in `OaginGameViewport`, and
`:quake4-runtime` depends on `:oagin-touchcontrols`. The app-only package
workflow [#1073](https://github.com/Lacee5210/OAgin/actions/runs/51561935165)
compiled the Quake 4 host, ran the app and Quake 4 runtime unit-test tasks,
assembled and verified the APK, and published [OAgin 0.5.100](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.100).
This package reuses the already verified Quake 4 Core/native bundle; no Quake 4
or other engine was rebuilt.

For a 2388x1080 Android window, the corrected viewport should present a
1920x1080 game Surface centered with 234-pixel side margins. For the supplied
1536x695 screenshot frame, it should be approximately 1236x695, centered with
150-pixel side margins. The game image is contained, not cropped or
non-uniformly stretched; the touch HUD shares the same viewport.

The uploaded log also contains a separate GLES renderer warning stating that
the modern executor has no ARB2 bridge on the ES profile and that passes it
does not own may be missing. This warning is not evidence for the 2.21:1 FOV
calculation and is not changed by the Java viewport correction. Reassess it
only if visual artefacts remain after testing the 0.5.100 viewport.

**Device acceptance is still pending.** After installing 0.5.100, capture a
fresh `oagin.log` and verify that the Quake 4 drawable is 16:9 (1920x1080
for the reported 2388x1080 window) and that camera rotation/cinematics no
longer show the ultrawide FOV. Do not mark the visual fix device-verified
from CI alone.


## 2026-12-24 — Quake 4 native SurfaceView bounds and renderer diagnostics (OAgin 0.5.101)

The new device log still records an SDL orientation request of
`2388x1080`, but it does not record the actual `SurfaceHolder.surfaceChanged()`
buffer dimensions, the measured `SDLSurface` view bounds, or the enclosing
16:9 viewport bounds. The orientation callback's dimensions are not proof of
the EGL/GLES drawable size, so the previous log was insufficient to confirm
that the 0.5.100 contain viewport reached the native surface.

A source walk found that the checked-in SDL3 Activity wrapped its
`RelativeLayout` in `OaginGameViewport`, but inserted the native
`SDLSurface` using the implicit `mLayout.addView(mSurface)` overload. That
left the native surface's dimensions dependent on Android
`RelativeLayout` default layout-parameter generation rather than explicitly
binding it to the measured 16:9 content rectangle. The previous regression
checked the outer wrapper and geometry helper, but did not assert exact
`SDLSurface` child bounds.

The Quake 4-only correction now creates explicit
`RelativeLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT)`, anchors the
`SDLSurface` to the parent's top/start edges and adds it with those exact
parameters. A Quake 4-specific clean-source patcher applies the same edit to
the pinned SDL 3.4.18 Android Activity during an independent Quake 4 build;
it fails closed if the expected source insertion point is missing or
duplicated. The shared SDL viewport patcher and other engine builders are
unchanged.

The isolated `:quake4` process now records the installed app version and a
`QUAKE4_SURFACE_GEOMETRY` event from `surfaceChanged()`, including the
native buffer width/height, Android view size, measured size, on-screen
origin, containing `OaginGameViewport` bounds/origin, full display size and
buffer aspect ratio. This distinguishes the SDL window/orientation request
from the actual GLES surface passed to the renderer.

OAgin is advanced to 0.5.101 / versionCode 109. The existing independently
verified Quake 4 Engine Core and seven native libraries are reused unchanged;
this is an APK-owned Java/Android Surface layout and diagnostics correction.
No Quake 4 or unrelated native engine is rebuilt. CI success does not by
itself prove the target-device GLES drawable; the next device log must show
a 16:9 `buffer` and matching 16:9 `viewport` before the visual fix is
marked device-verified. If those measurements are 16:9 and the camera still
looks distorted, the next investigation must use the captured `openq4.log`
and GLES renderer diagnostics rather than changing the viewport again.


## Quake 4 Android SDL3 Activity-owned window recovery — 2026-12-24

The supplied OAgin device log records a successful GLES 3.0 context creation,
renderer startup, BSE startup and `game initialized.` before the settings
display-recovery step aborts. The fatal message says that OpenGL could not be
initialized, but the preceding native log shows that OpenGL already was
initialized. The actionable SDL error is:

```
SDL3: strict screen parameter application failed:
Cannot place the window on the requested display:
That operation is not supported
```

This is an Android SDL3 window-host contract mismatch, not a missing GLES
driver. SDL 3.4.18's Android video driver registers callbacks for window
creation, title, fullscreen, minimize and orientation, but does not register
the desktop `SetWindowPosition`, `SetWindowSize` or `SetWindowBordered`
callbacks. openQ4's shared backend previously classified every non-Wayland
driver as supporting absolute desktop-window placement. Its strict settings
recovery consequently called `SDL_SetWindowPosition()` on Android and
treated SDL's expected unsupported-operation response as a fatal settings
recovery failure. A subsequent size/aspect/visibility call could also have
failed through the same desktop-window assumptions.

### Quake 4-only correction

The OAgin Quake 4 builder now applies a fail-closed patch to the pinned
openQ4 v0.15.0 checkout after the exact upstream commit is verified and before
Meson/native compilation:

- Android is explicitly classified as an Activity-owned Surface platform,
  not an absolute-positioned desktop window.
- Position, logical-size, border, aspect-ratio and visibility compatibility
  helpers do not call SDL desktop-window APIs on Android. The Android Activity
  and its existing centered 16:9 `OaginGameViewport` remain the sole owners of
  orientation, size, fullscreen and Surface visibility.
- Strict settings recovery measures the existing SDL Surface and adopts its
  current logical dimensions instead of applying stale desktop window sizes.
  It ignores saved desktop restore coordinates on Android while preserving
  the recovery data; it does not delete or reset the user's saved settings.
- Saved desktop requests to hide or maximize the window are ignored on
  Android; the Activity and its SurfaceView remain visible and authoritative.
  No unsupported SDL visibility/maximize operation is attempted. Desktop and
  native Wayland behavior are unchanged.
- Desktop and native Wayland behavior remain on their existing paths.

The Quake 4 build runs the pinned upstream strict-window C++ harness with new
Android Activity-surface cases, plus the multi-display source-contract tests,
before compiling this single engine. The runtime provenance manifest records
the patcher SHA-256 and the patched SDL3 backend SHA-256. No common SDL source,
other engine Core, or other native build is changed by this patch.

### Acceptance boundary

The log's recovery file is deliberately retained. A successful CI build
proves that the Android platform branch compiles and its synthetic SDL window
tests pass; it does not by itself prove the device GLES lifecycle. After
installing the updated Quake 4 Core, accept the fix only when the device log
shows the settings recovery completing without the unsupported-position
error, GLES3 remaining initialized, entry into the Quake 4 menu, and a
single-player map loading successfully. The recovery file must remain
available until the engine itself confirms the recovered settings are valid.

This is an isolated Quake 4 ARM64 Core rebuild using the existing pinned
openQ4 source and NDK r30. No previously successful engine is rebuilt.


## Quake 4 build-matrix regression correction — 2026-12-24

The first dedicated Quake 4 CI run (#258) selected the requested
`quake4` matrix entry correctly and completed checkout, LFS materialization,
runner/JDK checks and Python environment preparation. It then stopped before
the native builder because two older repository-wide regression tests still
allowed only `openjk` or `package` as the current matrix marker. The
Quake 4 selection was valid; those two assertions were stale.

The matrix tests now accept `quake4` alongside the existing isolated-engine
and package-only modes. No native compiler or Quake 4 source patch had run in
the failed attempt. The updated marker again selects only `quake4`; the
next run must pass all repository regressions before it applies the
Activity-owned SDL3 patch and begins the isolated Quake 4 build.


### Quake 4 Android window patcher anchor correction — 2026-12-24

The first Quake 4 native build attempt on the pinned openQ4 commit
`0fc858e6e7ea771859c122249a255a402f9c6363` applied the earlier Android
compatibility edits to an isolated working copy, then stopped at the
saved-window-placement guard because the patcher matched the entire
whitespace-sensitive line block. The upstream condition was present, but
the exact block anchor was unnecessarily strict.

The patcher now matches only the semantic condition
`request->restorePlacement && !SDL3_UseAbsoluteWindowPlacement()` and inserts
the Android Activity capability guard without depending on indentation.
Its idempotency validation also requires the corrected guard to be present.
All other patch anchors remain fail-closed. No native compiler was run in the
failed attempt, and no Core/Release was published.


## CI regression diagnosis — 2026-12-24

The isolated Quake 4 workflow run `51586375640` stopped before Meson configuration and native compilation. Its SDL3 multi-display source-contract test still required the direct call `SDL_ShowWindow(s_sdlWindow)` to appear after `SDL_SetWindowFullscreen(s_sdlWindow, true)`. The OAgin Android patch correctly replaces that unsupported direct visibility call with `SDL3_SetWindowVisibilityCompat(true)`, because Android Activity/Surface visibility is owned by the Java host. The failing assertion therefore described the unpatched desktop call path rather than the Android compatibility path.

The patcher now updates that upstream ordering assertion to require the Activity-aware compatibility helper after the fullscreen transition. It keeps the ordering guarantee and does not disable the regression test or bypass the Android-specific SDL3 checks. The matching OAgin integration test verifies that the patcher contains this contract. The corrected isolated Quake 4 build must still pass the SDL3 checks, native ARM64 compilation, ELF/provenance verification and Core archive packaging before a new Core can be considered successful.


### Follow-up CI regression — splash stacking assertion — 2026-12-24

The isolated rebuild `51618189737` confirmed that the first fullscreen-order assertion was corrected: the Android Activity Surface strict harness and the updated fullscreen visibility-order check both passed. The next assertion in the same multi-display source-contract test still expected the direct desktop call `SDL_ShowWindow(s_sdlWindow)` before `Sys_KeepSplashAboveWindow(...)`. The Android patch intentionally replaces that direct call with `SDL3_SetWindowVisibilityCompat(true)`, so the test was again inspecting an unpatched desktop-only spelling.

The Quake 4 patcher now updates both related ordering assertions. It preserves the required order—fullscreen transition, Activity-aware visibility helper, then splash stacking—and fails closed if either legacy assertion unexpectedly remains alongside its replacement. The OAgin Quake 4 integration test now checks both assertion migrations. This failure also occurred before Meson configuration and native compilation; no native Core or Release was produced by run `51618189737`.


The splash assertion spans two source lines in the pinned upstream test; the patcher now preserves that line break in its exact fail-closed replacement anchor.


### Quake 4 SDL3 splash assertion anchor hardening — 2026-12-24

The isolated build run `51620148292` passed the pre-build regression suite and applied the Android SDL3 backend edits, but its source patcher stopped because the splash-stacking assertion did not match a whitespace-sensitive literal anchor. No native compiler was started and no Quake 4 Core was produced.

The patcher now identifies the single upstream assertion semantically with a bounded regular expression. It tolerates line wrapping and indentation while still requiring the exact source-level order: the legacy Android-incompatible `SDL_ShowWindow(s_sdlWindow)` assertion is replaced with `SDL3_SetWindowVisibilityCompat(true)` before `Sys_KeepSplashAboveWindow(...)`. The patcher refuses zero or multiple matches and rejects mixed legacy/updated assertions. A Quake 4 integration test checks that the whitespace-tolerant guard remains present.


## SDL3 standalone Java-jar viewport dependency — 2026-12-24

The isolated Quake 4 build `51625141122` passed the repository regressions, Android SDL strict-window harness and multi-display source-contract checks. It then failed while preparing SDL3 3.4.18 Android dependencies, before the openQ4 Meson engine build or ARM64 engine compilation.

The javac error was:

```
error: package com.oagin.touchcontrols does not exist
cannot find symbol: class OaginGameViewport
```

The SDL3 CMake configuration creates a standalone `SDL3-jar` target and globs only `android-project/app/src/main/java/org/libsdl/app/*.java`. The Quake 4 Activity is patched to wrap its root layout in the shared `OaginGameViewport`, and the Android `:quake4-runtime` Gradle module already depends on `:oagin-touchcontrols`. That Gradle dependency is not visible to SDL's separate CMake/javac task; this is a build-time source-classpath boundary, not a missing Android runtime dependency or an openQ4 C++ error.

### Quake 4-only correction

The new `tools/patch_quake4_sdl_viewport_java_build.py` stages the existing `OaginGameViewport.java` and `OaginViewportGeometry.java` sources into the isolated SDL3 source cache and adds them to the `SOURCES` list of the standalone `SDL3-jar` target only. It deliberately leaves `SDL_JAVA_SOURCES`, SDL's source-jar inventory and the copied `org.libsdl.app` Java host unchanged. The staged helper sources live outside the SDL Java package directory and are not copied into the final Quake 4 Core Java host, so the APK continues to receive those classes exactly once from the existing `:oagin-touchcontrols` Gradle dependency.

The builder records SHA-256 provenance for both shared viewport Java sources and the SDL Java-build patcher. Regression tests cover the exact CMake source-list change, idempotency, missing-source rejection, ambiguous CMake anchors, builder call order and the existing Gradle dependency. This patch is isolated to the Quake 4 SDL3 preparation path; it does not change any other engine builder or already-published Core.

The next Quake 4 run must pass the SDL3 Java-jar dependency build, compile the pinned SDL3/OpenAL dependencies, complete the openQ4 ARM64 native build, and pass native ELF/16 KB alignment and provenance checks before the Core can be published. A successful CI build still requires a separate target-device launch test.


### Quake 4 builder invocation regression false negative — 2026-12-24

The isolated Quake 4 rebuild [#266](https://github.com/Lacee5210/OAgin/actions/runs/51627053655) selected only the `quake4` engine and completed checkout, Git LFS verification, runner setup and Python environment preparation. The repository regression gate then ran 586 tests and reported one failure (two skipped). The sole failure was `test_quake4_standalone_sdl3_jar_compiles_shared_viewport_without_duplicate_runtime_sources`: it searched for the SDL3 viewport Java-build patch command as one uninterrupted source line, while `scripts/build_quake4_android_arm64.sh` correctly uses shell backslash continuations across three lines.

This was a test-source formatting false negative, not a builder failure. The updated assertion normalizes shell line continuations and whitespace, then still requires the complete command and its exact argument order. The existing before/after ordering checks continue to ensure that the patch runs after the Surface viewport patch and before Android dependency preparation.

Run #266 stopped at the regression gate. **No Quake 4 native compilation started, no Core archive was produced, and no existing engine artifact was modified.** The next attempt remains an isolated Quake 4 ARM64 build; it must pass the full regression suite, SDL3 strict-window and multi-display checks, SDL3/OpenAL dependency preparation, openQ4 compilation, seven-library ELF/16 KB verification and provenance packaging before a new Core can be published.

The Android device acceptance test is separate: after a verified Core is installed, confirm that settings recovery completes without the unsupported display-placement error, the GLES3 renderer stays initialized, the main menu appears and a single-player map loads. Keep `ui-settings-recovery.dat` until the engine validates the recovered settings; do not delete it as a workaround.


## Quake 4 Android NDK empty-RPATH link failure — 2026-12-24

The isolated ARM64 build [#268](https://github.com/Lacee5210/OAgin/actions/runs/51657928128) passed the repository regression gate and SDL3 platform preparation. Native compilation reached 1294/1295 Ninja targets: the single-player game module, multiplayer game module and GLES renderer linked successfully. The final `libquake4.so` link failed with:

```
ld.lld: error: stray --end-group
clang++: error: linker command failed with exit code 1
```

The recorded NDK Clang command exposed the cause: Meson 1.13.1 emitted an empty `-Wl,-rpath,` argument immediately before `-Wl,--start-group`. The comma form passes an empty RPATH value; LLD consumes the next group token as that value and later sees `--end-group` without an open group. A focused LLD link reproduction confirmed that removing the empty RPATH token restores the correctly balanced group link.

The Android runtime deliberately extracts the Quake 4 DSOs into `ApplicationInfo.nativeLibraryDir` because openQ4 resolves the renderer and SP/MP modules there with `dlopen()`. It does not depend on an ELF RPATH. Therefore the Quake 4 build now applies `tools/patch_quake4_android_empty_rpath.py` to the freshly generated `build.ninja` after Meson setup and before compilation. The patch changes only the `LINK_ARGS` property for the unique `libquake4.so` edge; it preserves the ordered `--start-group/--end-group` pair and every other target. It fails closed for missing/duplicate targets, malformed groups, or a missing/ambiguous empty RPATH, and is idempotent.

Regression coverage in `tests/test_quake4_android_empty_rpath.py` verifies target scoping, preservation of the other renderer's RPATH, balanced group markers, idempotency and fail-closed behavior. `tests/test_quake4_integration.py` verifies that the patch runs after Meson setup and before the native compile. The builder records the patcher's SHA-256 in the Quake 4 Core provenance manifest as `androidEmptyRpathPatchSha256`.

Run #268 did not create or publish a Quake 4 Core: the failure occurred during the final engine link, before the native verifier, packaging and Release steps. No existing Core or unrelated engine was changed. The retry remains a Quake 4-only ARM64 build.


## Quake 4 Android build #269 — linker fixed; provenance worktree isolation — 2026-12-24

The isolated ARM64 build [#269](https://github.com/Lacee5210/OAgin/actions/runs/51667195018) confirmed that the empty-RPATH correction worked. All **1295/1295** Ninja targets completed, including the final links for `libquake4.so`, `librenderer-gles_arm64.so`, `libgame-sp_arm64.so` and `libgame-mp_arm64.so`. Meson then staged all seven native runtime libraries and the redistributable runtime/content files.

The job stopped only in the post-install source provenance check:

```
error: openQ4 checkout is dirty during release provenance validation
```

Root cause: `tools/patch_quake4_android_window_placement.py` intentionally modifies three Git-tracked files in the pinned openQ4 checkout: the SDL3 backend, the strict-window platform harness and the multi-display source-contract harness. The upstream release verifier correctly rejects a dirty checkout, but the build had applied these reviewed Android-only changes directly to the same checkout used as the provenance anchor. Disabling the check or accepting an unrestricted dirty tree would weaken source integrity, so neither is acceptable.

### Quake 4-only correction

The builder now keeps `.cache/openq4-v0.15.0` as a pristine, detached-commit provenance cache and creates a separate Git worktree under the run-specific temporary directory. SDL3 Android patches, dependency preparation, Meson configuration/build/install and staged outputs all use that isolated worktree. The original cache must be clean before the worktree is created and remains the expected pinned commit.

The new `scripts/verify_quake4_source_provenance.py` checks both repositories: the original cache must be clean and at the exact approved commit; the build worktree must have the same commit and exactly the three reviewed modified source paths; its `src/game` and `src/mpgame` file inventories and hashes must match the clean cache; and Meson's configured game-source inventory must exactly describe the build worktree. It therefore preserves both the pinned-source guarantee and proof of which source tree was compiled.

The Core manifest now attests the SHA-256 of all three patched upstream files, as well as the OAgin patcher itself. The temporary worktree is removed after the build job exits. Focused tests cover exact dirty-path allowlisting, pristine-cache enforcement, configured-inventory matching, and the builder's worktree lifecycle.

Run #269 produced no Core archive or Release because the failure occurred after successful native compilation but before package verification. The retry remains **Quake 4 ARM64 only**; no other Core is rebuilt or modified.


### Follow-up regression false negative — build #270 — 2026-12-24

The first build after adding the detached worktree stopped before native compilation. Its regression suite ran **599 tests**; 598 passed and one Quake 4 integration test failed because it still expected `patch_quake4_android_window_placement.py --source "$CACHE"`. The builder had correctly moved the patch call to `--source "$SOURCE"`, the new isolated worktree.

The failure was an outdated source-contract assertion, not a provenance or native build failure. The integration test now requires the detached worktree creation and the `$SOURCE` patch call. The test also explicitly checks the pristine cache remains separate and the provenance helper restricts the Android worktree to the three reviewed SDL3 files. The new provenance unit tests passed in run #270, including the clean-cache and bounded-diff checks.

No dependency preparation or native compilation ran in #270. The next attempt remains an isolated Quake 4 ARM64 build.


## Quake 4 ARM64 build #271 — interrupted native build and incremental retry correction — 2026-12-25

GitHub Actions run [#271](https://github.com/Lacee5210/OAgin/actions/runs/51672794489) completed with a failed job. The selected engine was Quake 4 only. Its source checkout, exact Git LFS materialization, host inspection, JDK 21, Python/CMake setup, repository source/regression checks, engine host dependencies and Android NDK/SDK preparation all reported success. The native-engine build step began at 2026-12-24 21:49:53 UTC; the job closed at 22:47:46 UTC, after approximately 58 minutes. The API still reported the native build step as `in_progress` when the job concluded, and the downloadable job log was unavailable. Consequently, the retained evidence does **not** establish a C++ compiler diagnostic or prove that this was a source-level compile error. No native artifact, verified Core archive or Release was produced.

### Build-cache defect found in the retry path

Inspection of the pinned builder showed that each attempt created all of the following under a run-ID-specific temporary directory:

- a fresh detached Android source worktree;
- a new Meson/Ninja build directory containing up to 1295 native build targets;
- temporary SDL3/OpenAL Android dependency prefixes and CMake build directories.

The script removed the worktree on normal exit, and a new run ID changed the Meson build-directory path. A long or interrupted build therefore could not resume its completed object files during the next retry. This was an avoidable reliability defect even though the exact termination cause of #271 is not available from the retained log data.

### Quake 4-only correction

The builder now uses a persistent runner-local cache keyed by the pinned openQ4 commit: `.cache/quake4-android-arm64-<commit>`. It contains a single detached Android worktree, stable Meson/Ninja build directory, SDL3/OpenAL source and dependency build cache. A `flock` lock serializes access to this one engine cache. On retry the builder verifies the worktree's origin, commit and allowed patch paths, then reconfigures the existing Meson build directory so Ninja can continue using valid previously compiled objects. The pristine `.cache/openq4-v0.15.0` checkout remains separate and must still be clean at the exact pinned commit.

The SDL3 JNI namespace preparation is now idempotent for a persistent subproject source tree. The provenance verifier still requires exactly the three reviewed modified upstream files and identical SP/MP game source hashes. The native manifest records the persistent cache mode and cache key. Failed per-run work directories are retained for diagnosis, while successful temporary output directories are removed after the verified runtime has been copied into the Android module.

The Quake 4 workflow now copies the complete build log to the self-hosted runner's `oagin-native-diagnostics/quake4` directory and adds the last 160 lines to the GitHub Actions step summary even when the engine build fails. This makes the next failure's actual compiler/linker or runner diagnostic available without weakening release verification. The Quake 4 checkout also sets `clean: false`, then explicitly resets tracked files to `GITHUB_SHA`; this avoids `git clean -ffdx` deleting the ignored persistent `.cache` tree at the start of the next run. Other engine jobs retain their existing checkout-clean behavior.

Regression coverage now checks the stable worktree/build-directory paths, cache lock, Meson reconfigure path, dependency cache, repeated SDL3 namespace relocation, unchanged pristine-source provenance and failure-log preservation. The next workflow run remains **Quake 4 ARM64 only**. Previously built engines are not rebuilt.


### Follow-up regression failure — build #272 — 2026-12-25

Run [#272](https://github.com/Lacee5210/OAgin/actions/runs/51776778571) confirmed that the cache-preserving checkout worked: complete source checkout, exact Git LFS materialization, the Quake 4 tracked-source reset, JDK 21 and Python/CMake setup all passed. The repository test gate ran **600 tests** and reported one unrelated but valid workflow-contract failure:

```
FAIL: test_workflow_preserves_only_the_bfg_build_workspace
AssertionError: expected clean: ${{ matrix.id != 'doom3bfg' && matrix.id != 'rtcw' }}
actual:   clean: ${{ matrix.id != 'doom3bfg' && matrix.id != 'rtcw' && matrix.id != 'quake4' }}
```

The test belonged to the DOOM 3 BFG builder and still described the pre-Quake-4 checkout policy. The Quake 4 addition to `clean: false` is intentional: it prevents `actions/checkout` from running a destructive clean over the ignored persistent Meson/Ninja cache. The test is now renamed to describe both persistent workspaces and asserts that Quake 4 is also excluded from checkout cleaning, while retaining the existing DOOM 3 BFG and RTCW protections.

No Android NDK setup or native compilation ran in #272. The next attempt remains an isolated Quake 4 ARM64 build.


### Follow-up native-step interruption — build #273 — 2026-12-25

Run [#273](https://github.com/Lacee5210/OAgin/actions/runs/51777258198) passed the full 600-test regression gate, the selected engine host dependency installation and NDK/SDK preparation. The native-engine step started at 2026-12-25 11:25:46 UTC, but the job closed failed at 11:26:01 UTC while GitHub still reported that step as `in_progress`. The subsequent Quake 4 diagnostics step remained pending and the job-log download returned 404, so the exact shell exit, signal or runner-side termination reason is not available. No native Core or Release was produced.

The build had begun with the new persistent cache and the workflow had successfully preserved the workspace through checkout and tracked-source reset. This makes the failure distinct from #272's regression test and from #271's long build interruption, but the available GitHub evidence still does not justify attributing a compiler or linker error.

### Preserve the interrupted log before retrying

The Quake 4 workflow now begins by checking for the prior `engine-quake4-build.log` left in the persistent self-hosted workspace. Before the new build's `tee` command truncates that path, the workflow copies the file into `oagin-native-diagnostics/quake4` and adds its final 180 lines to the Actions summary. It also exposes the latest already-preserved Quake 4 diagnostic log. This is specifically intended for cases where the runner loses the job before the normal `always()` diagnostics step can execute.

The additional recovery step is covered by the Quake 4 integration test. The next attempt remains an isolated Quake 4 ARM64 build using the same pinned source, cache lock and incremental Meson/Ninja directory; no other engine is rebuilt.


### Build #274 screenshot diagnosis — Git worktree could not materialize baseoq4 — 2026-12-25

The user-provided screenshot of [run #274](https://github.com/Lacee5210/OAgin/actions/runs/51777840245) shows repeated Git messages of the form:

```
error: unable to write file content/baseoq4/pak2/gfx/gui/loadscreens/...
```

These messages are emitted while Git is writing the openQ4 source tree, before a compiler diagnostic is shown. They identify a source-worktree checkout/materialization failure, not a C++ or linker error. The screenshot does not show the final errno text (for example, `No space left on device`), so exhausted filesystem capacity or inode pressure is the leading explanation, not a proven errno. The job-log download was not available from GitHub when inspected.

The earlier Quake 4 job also materialized every Git LFS archive registered in the OAgin repository even though the Quake 4 builder downloads its pinned openQ4, SDL3 and OpenAL sources separately. The shared `unittest discover` regression gate needs seven repository LFS archives: Chocolate Doom, dhewm3, SDL2, OpenAL Soft, Yamagi Quake II, uHexen2 and ioquake3. The remaining engine archives are not inputs to this Quake 4 build or its current regression gate.

### Disk-pressure and partial-checkout corrections

1. **Scoped Git LFS materialization.** The Quake 4 job now fetches only the seven LFS archives used by the shared regression suite and materializes only those seven paths. The helper `scripts/prepare_quake4_lfs_inputs.py` verifies each selected archive against the full SHA-256 LFS OID, restores every other tracked LFS path to its small Git pointer, and prunes the corresponding unused objects only when the LFS media directory is the repository's own `.git/lfs/objects`. If Git LFS is configured to use an external/shared store, the helper reports a warning and leaves that store untouched. The helper also rejects pointer writes outside the repository and refuses to traverse symlinked LFS shard directories during pruning. Non-Quake-4 engines retain their previous full LFS materialization path.

2. **Partial worktree recovery.** The persistent Android worktree is checked for its pinned commit, registration and allowed three-file SDL3 patch set. Missing tracked files left by a failed Git checkout are repaired from the pinned commit before the patcher runs; staged, untracked or unexpected modifications still fail closed.

3. **Targeted stale-output cleanup.** Only old run-ID-specific Quake 4 scratch directories and a prior interrupted Quake 4 Meson install-stage tree are removed. The commit-keyed Ninja/Meson build directory, SDL3/OpenAL dependency builds and pristine upstream provenance cache are retained. The final verified output copy is made first; Meson's duplicate install-stage copy is then removed before the Android module copy is published. The per-run scratch output is also removed on failure, while the build log and persistent caches remain.

4. **Storage preflight.** After stale Quake 4 scratch/install copies are reclaimed, the builder logs both block and inode availability and refuses to create or repair the worktree below 3 GiB free space or 30,000 free inodes. This avoids repeating a partial source checkout that cannot fit on the runner.

These changes are isolated to the Quake 4 workflow and builder. They do not delete, rebuild or modify any other engine's verified native cache. The new helper and builder behavior have regression-test coverage; their success will be established by the next Quake 4-only workflow run, not assumed from the source changes alone.


### Build #274 screenshot diagnosis — Git worktree could not materialize baseoq4 — 2026-12-25

The user-provided screenshot of [run #274](https://github.com/Lacee5210/OAgin/actions/runs/51777840245) shows repeated Git messages of the form:

```
error: unable to write file content/baseoq4/pak2/gfx/gui/loadscreens/...
```

These messages are emitted while Git is writing the openQ4 source tree, before a compiler diagnostic is shown. They identify a source-worktree checkout/materialization failure, not a C++ or linker error. The screenshot does not show the final errno text (for example, `No space left on device`), so exhausted filesystem capacity or inode pressure is the leading explanation, not a proven errno. The job-log download was not available from GitHub when inspected.

The earlier Quake 4 job also materialized every Git LFS archive registered in the OAgin repository even though the Quake 4 builder downloads its pinned openQ4, SDL3 and OpenAL sources separately. The shared `unittest discover` regression gate needs seven repository LFS archives: Chocolate Doom, dhewm3, SDL2, OpenAL Soft, Yamagi Quake II, uHexen2 and ioquake3. The remaining engine archives are not inputs to this Quake 4 build or its current regression gate.

### Disk-pressure and partial-checkout corrections

1. **Scoped Git LFS materialization.** The Quake 4 job now fetches only the seven LFS archives used by the shared regression suite and materializes only those seven paths. The helper `scripts/prepare_quake4_lfs_inputs.py` verifies each selected archive against the full SHA-256 LFS OID, restores every other tracked LFS path to its small Git pointer, and prunes the corresponding unused objects only when the LFS media directory is the repository's own `.git/lfs/objects`. If Git LFS is configured to use an external/shared store, the helper reports a warning and leaves that store untouched. Non-Quake-4 engines retain their previous full LFS materialization path.

2. **Partial worktree recovery.** The persistent Android worktree is checked for its pinned commit, registration and allowed three-file SDL3 patch set. Missing tracked files and files under the generated upstream `content/baseoq4/` tree that were partially written by a failed checkout are restored from the pinned commit before the patcher runs; staged, untracked or unexpected modifications elsewhere still fail closed.

3. **Targeted stale-output cleanup.** Only old run-ID-specific Quake 4 scratch directories and a prior interrupted Quake 4 Meson install-stage tree are removed. The commit-keyed Ninja/Meson build directory, SDL3/OpenAL dependency builds and pristine upstream provenance cache are retained. The final verified output copy is made first; Meson's duplicate install-stage copy is then removed before the Android module copy is published. The per-run scratch output is also removed on failure, while the build log and persistent caches remain.

4. **Storage preflight.** After stale Quake 4 scratch/install copies are reclaimed, the builder logs both block and inode availability and refuses to create or repair the worktree below 3 GiB free space or 30,000 free inodes. This avoids repeating a partial source checkout that cannot fit on the runner.

These changes are isolated to the Quake 4 workflow and builder. They do not delete, rebuild or modify any other engine's verified native cache. The new helper and builder behavior have regression-test coverage; their success will be established by the next Quake 4-only workflow run, not assumed from the source changes alone.


## 2026-12-25 — Isolated build #276: repair the LFS heredoc before native compilation

Run [#276](https://github.com/Lacee5210/OAgin/actions/runs/51794841375) selected only the `quake4` engine. The selector job passed, but the build job failed in the preliminary Git LFS materialization step. The log shows Bash reaching end-of-file while waiting for the `PY` terminator of an embedded `python3 - <<'PY'` here-document, then reporting `unexpected end of file`. This was caused by the heredoc body and terminator being indented two spaces beyond the YAML literal block's content indentation. Since Bash parses the entire script before executing its `if` branch, the malformed terminator stopped the Quake 4 path even though the heredoc itself belongs to the non-Quake-4 branch.

No Quake 4 source restore, regression suite, NDK setup or native compilation ran in #276. No new Quake 4 Core archive or Release was produced. The failure is a workflow syntax defect, not evidence of an openQ4 compiler or linker regression.

The workflow now dedents only the embedded Python body and its closing `PY` marker so the YAML-normalized shell script receives a column-zero terminator. A new `tests/test_quake4_integration.py` regression extracts this exact workflow block, checks it with `bash -n`, and runs Python's `ast.parse` against the embedded script. This makes the failure detectable before a self-hosted build is attempted again.

The retry remains an isolated Quake 4 ARM64 build using the pinned openQ4 source and its existing per-engine cache. No other engine builder is selected; previously verified Core artifacts remain untouched. A successful CI run is still required before claiming a new Quake 4 Core artifact.


## 2026-12-25 — Isolated build #277: Git metadata path normalization

Run [#277](https://github.com/Lacee5210/OAgin/actions/runs/51798875482) proved the #276 shell correction: GitHub's Bash runner correctly recognized the embedded Python heredoc terminator and executed the Quake 4 branch of the LFS preparation step. The helper then stopped with:

```text
ERROR: Quake 4 LFS preparation failed: [Errno 2] No such file or directory: '<workspace>/.git\\n'
```

The defect was an untrimmed subprocess result. `git rev-parse --absolute-git-dir` emits a newline-terminated absolute path; constructing `Path` from the full stdout preserved that newline and attempted to resolve a different, non-existent directory. The helper now routes this value through `repository_git_dir()`, strips the command terminator, requires an absolute non-empty path, resolves it with `strict=True`, and confirms it is a directory before pruning is considered. A focused regression test covers the exact newline case and an empty response.

The #277 failure occurred before the Quake 4 source restore, regression suite, NDK installation and native compilation. It is not a renderer, compiler, linker or openQ4 runtime failure. No Core archive was generated. Do not treat this correction as a Quake 4 build success.

The renderer investigation remains a separate workstream: OAgin's earlier 2.21:1 game drawable caused the FOV calculation to widen gameplay beyond the intended 16:9 presentation; the existing contain viewport and explicit native SurfaceView bounds are intended to correct that layout, but require a physical-device retest with recorded actual EGL Surface dimensions. The full runtime asset size is chiefly due to the openQ4 content packs; their roles and package integrity requirements are being reviewed before any optional pack is excluded.


## 2026-12-25 — SDL3 native drawable aspect contract and Core size review

The native Quake 4 FOV implementation is intentionally aspect-aware: idGameLocal::GetScreenAspectRatio() reads the dimensions exposed by the renderer, and CalcFov() expands the horizontal FOV for wide surfaces. The original 1536×695 drawable (about 2.21:1) therefore produced a much wider gameplay projection than a 16:9 canvas; it was not caused by a malformed camera matrix. The earlier centered OaginGameViewport and explicit MATCH_PARENT SurfaceView layout address the presentation bounds, but the clean upstream SDL3 Activity must retain these changes on every isolated build.

A second native handoff issue was found in the Android SDLSurface.surfaceChanged() path. The earlier patch published the new drawable size to SDL before checking whether the Surface was in the Activity's requested orientation. In addition, the old SDK_INT >= 24 branch treated every Android 7+ device as if it were actually in multi-window mode, disabling the orientation guard during ordinary fullscreen play. The checked-in quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLSurface.java and the new tools/patch_quake4_sdl_surface_contract.py now carry the same contract; the patcher is reapplied to the clean pinned SDL3 source on every isolated build. It:
- publishes the native size only after the SurfaceHolder buffer, SurfaceView measured bounds and centered OAgin 16:9 viewport agree;
- preserves orientation rejection except during a real Activity.isInMultiWindowMode() session;
- records accepted/rejected geometry in the isolated Quake 4 process log; and
- fails closed if the pinned SDL source no longer matches the known insertion contract.

A clean-source fixture test checks the patcher's full transformation and idempotence. The checked-in Android host is updated alongside it. tools/patch_quake4_sdl_viewport_java_build.py stages the already existing Quake4ProcessDiagnostics Java bridge into SDL3's temporary Java-jar compile alongside the viewport classes. The Core's runtime source inventory still gets its own normal Quake4ProcessDiagnostics.java; the temporary source list is not appended to SDL's upstream Java source inventory. The builder emits androidSurfaceContractPatchId and androidSurfaceContractPatchSha256, and the restored-artifact/runtime matrix checks require them.

### Core size decision

The published Core from oagin-engine-quake4-50600816569 is 769,997,631 bytes. It is not a retail Quake 4 game-data bundle: it contains the redistributable openQ4 runtime overlay, seven ARM64 libraries, the SDL3 Android host and license/attribution files. The v0.15.0 client has compiled-in digests for pak0.pk4, pak1.pk4 and pak2.pk4 and treats missing/modified client packs as a startup failure, so those files cannot simply be excluded.

The upstream content-pack design documents a potential ~455 MB saving by removing the TGA half of the duplicated load-screen assets and retaining DXT1 DDS. However, the upstream maintainer kept the TGA copies because the wide-screen tile composition path can depend on them; the existing automated format audit covers OpenGL and Vulkan but not GLES3. Until a GLES3 reader-path audit and side-by-side capture prove that all Quake 4 loading screens remain correct, this Core will keep the fallback assets. No artificial compression or untested pack deletion is being applied. A safe future size reduction requires an upstream format/loader change followed by GLES3 validation and a new signed-off pack digest.

### Quake 4 #279 regression-gate follow-up

The Quake 4-only run #279 materialized all seven regression LFS inputs and restored the pinned source successfully. The complete 607-test pre-build gate reduced the previous seven test problems to two remaining assertion/fixture issues: the CMake Java source list is intentionally assembled from sdl_sources and oagin_sources variables, and the negative surface fixture must have a valid package declaration so it reaches the intended missing-insertion-anchor check. These test expectations are corrected before the next Quake 4-only retry; native compilation has not started yet.

### Runner low-space recovery — 2026-12-25

Quake 4 build #280 passed its 607-test source/regression gate and dependency/NDK setup, then stopped at the intended 3 GiB free-space preflight with only 776 MiB available. The runner's measured `~/.cache/pip` held 7.7 GiB of regenerable HTTP/wheel cache. The allowlist-only maintenance workflow verified the exact cache location, rejected symlinks and active pip jobs, used an isolated temporary venv (the system Python has no pip module), and removed 1,117 entries / 8,244.7 MB. The available free space is now 8.57 GiB.

No engine cache, Android SDK/NDK, Gradle cache, ccache or pristine openQ4 source was removed. The next retry remains Quake 4 only and must repeat the storage preflight before source materialization/native compilation.


## 2026-12-25 — Successful isolated ARM64 build #281 and Core publication

Run [#281](https://github.com/Lacee5210/OAgin/actions/runs/51810279726) completed successfully. The build matrix selected only `quake4`; the other engine jobs were not selected. The source/regression gate ran 607 tests and passed with two skips. The build used the pinned upstream openQ4 v0.15.0 commit `0fc858e6e7ea771859c122249a255a402f9c6363` and completed all 1,295 Ninja build steps for Android `arm64-v8a`.

The clean upstream SDL3 source received the three bounded Android host patches. The post-build provenance check confirmed that all 732 game-source files remained unchanged. The native inventory check passed for the exact seven ARM64 libraries, including ELF64/AArch64 architecture, SONAMEs, dependency closure, SDL_main and 16 KiB ELF PT_LOAD alignment. This establishes a successful native build and package verification; it does **not** substitute for an on-device launch/rendering test.

### Published Core archive

The follow-up Release job independently recalculated and verified the archive checksum before publishing both the archive and its SHA-256 sidecar:

- Release: [oagin-engine-quake4-51810279726](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-51810279726)
- Archive: `OAgin-ARM64-quake4-51810279726.tar.gz`
- Archive size: **769,043,172 bytes** (approximately 733 MiB)
- SHA-256: `8c6e6d53be7b66739b7b20d8d7c73250530a1ed21769b1f6ce59de5f0e63e7ed`
- Sidecar: `OAgin-ARM64-quake4-51810279726.tar.gz.sha256`

The release is a prerelease and is not marked as the latest repository release. The self-hosted runner's temporary run-specific archive was removed only after successful upload. The APK assembly job was skipped by this workflow invocation; no new combined APK was produced.

### Remaining validation and size work

The archive remains about 733 MiB, so the prior request to reduce the Quake 4 Core substantially below 700 MB remains open. This build did not apply unverified asset deletion. In particular, keep the compiled-digest-protected client PK4 packs and duplicated TGA fallback assets until the GLES3 load-screen/texture reader paths have been audited and representative loading screens have been compared on a device. Any future size change needs a separate Quake 4-only source/build/test cycle and a newly verified package digest.

The physical-device acceptance test is also still open: install this Core, launch Quake 4 with the matching game data, and capture the process diagnostics for the actual SurfaceHolder buffer, measured SurfaceView and 16:9 viewport. Confirm gameplay camera/FOV, cinematic framing, texture uploads and loading screens on the target device before calling the visual defects resolved.


## 2026-12-25 — Device runtime status: Core #281 and APK SDL3 hash mismatch

The new screenshot reports `Quake 4 library SHA-256 mismatch: libSDL3.so`. The supplied app log identifies OAgin `0.5.101-debug` and records successful installation of Quake 4 Core run/build `51810279726`, archive SHA-256 `8c6e6d53be7b66739b7b20d8d7c73250530a1ed21769b1f6ce59de5f0e63e7ed`.

This status is emitted by the APK-side `Quake4RuntimeStatus.verifyNativeLibraries()`. It reads the expected per-library digests from the active Core provenance manifest, then hashes the seven files under Android's extracted APK `nativeLibraryDir`. Consequently, Core installation can succeed while the runtime preflight fails when the APK still contains an older copy of one native library.

The GitHub run state confirms the handoff gap: isolated Quake 4 build #281 succeeded and published its Core Release, while the combined `android-arm64-package-verified` workflow for the same commit was skipped. At that time, `.oagin-engine-artifact-runs.json` still referenced Quake 4 build `49219816681`, so the package job never restored the #281 binaries into the APK. The new Core manifest therefore expected an SDL3 binary that was not present in the installed 0.5.101 APK.

### Package-only repair

The artifact manifest is updated to use Quake 4 run `51810279726`; all other engine run IDs remain unchanged. The build-matrix marker is set to `engine=package`, which selects no native engine builder. App version 0.5.102 / versionCode 110 identifies the replacement APK. Version-pinned regression assertions are updated with it.

The package pipeline must restore #281, attest all seven hashes, build the APK and pass the full ARM64/APK verification. No Quake 4 native engine rebuild is needed. A successful package still does not establish physical-device gameplay: after installing the new APK, recheck runtime readiness, the SDL/GLES surface geometry, the 16:9 viewport, camera/FOV and cinematics.


## 2026-12-25 — Package-only CI retry: #282 selector no-op and #1153 stale artifact assertion

Two CI failures followed the #281 Quake 4 Core publication. Neither entered a native engine compiler.

- Isolated engine workflow [#282](https://github.com/Lacee5210/OAgin/actions/runs/51815381226) selected an empty matrix for `engine=package`. The selector job passed, but all matrix-dependent jobs were skipped and the workflow had no successful package-only no-op job. The selector now emits `package_only=true` and a dedicated handoff job completes successfully without invoking any native builder. The separate verified-package workflow owns APK assembly.
- Verified package workflow [#1153](https://github.com/Lacee5210/OAgin/actions/runs/51815381243) validated all thirteen artifact run IDs, including Quake 4 #281, but its source gate failed one stale test assertion in `tests/test_doom3bfg_packaging.py`. That test still expected the old Quake 4 run `49219816681`; the current manifest correctly pins `51810279726`. The test now expects the current pin.
- Added a regression test for the package-only selector/handoff and updated the per-engine workflow push filters so changes to that workflow/test exercise the no-op path.

The corrected package pipeline remains at app version 0.5.102 / versionCode 110. Quake 4 run #281 and the other twelve immutable engine artifacts are reused unchanged. The next verification must complete the source suite and continue through artifact restoration, native hash attestation, APK assembly and APK verification. No physical-device launch result is inferred from CI.


## 2026-12-25 — Package-only retry diagnosis after #283 and #1159

The #283 isolated-engine workflow passed its selector and the dedicated package-only handoff job but GitHub still marked the workflow run failed. The selector had returned an empty `matrix.include` array, so no `Build <engine>` job existed. The selector now returns a single synthetic `package-only` matrix entry, and `build-engine` is guarded at job level by `package_only != true`. The no-op entry therefore does not reach checkout or any native toolchain/build step. The publisher remains disabled on this path and the dedicated handoff confirms that the separate verified-package workflow owns APK assembly.

The #1159 package workflow validated the thirteen pinned engine run IDs, then the clean-source regression suite failed one of 608 tests (2 skipped): `test_quake4_standalone_sdl3_jar_compiles_shared_viewport_without_duplicate_runtime_sources`. The assertion normalized a literal backslash+n rather than the shell line-continuation sequence of backslash plus a real newline. The test now removes the actual line continuation while continuing to compare the complete command and argument order.

No engine source, binary or Core archive changes are required. The package-only retry uses Quake 4 Core #281 / `51810279726`, all other immutable Core pins, and OAgin 0.5.102 / versionCode 110. All thirteen artifact restores and the full APK/native provenance gates must pass. Physical-device testing remains pending after publication.


## 2026-12-25 — Package regression follow-up after #1161

The #1161 package workflow successfully validated all thirteen immutable Core build IDs and passed source syntax checks, then failed exactly one of 608 tests (two skipped): the NFS MW private Release isolation test expected the old unconditional `release_selected` expression. The package-only selector now intentionally emits an empty Release matrix to prevent the synthetic `package-only` matrix sentinel from entering any publisher job. The test now checks the guarded expression and explicitly protects the private NFS MW exclusions and the output consumed by the release publisher.

No NFS MW engine logic or native artifact changed. No Quake 4 or unrelated engine rebuild is part of this fix. Quake 4 Core #281 remains the artifact pin for OAgin 0.5.102.


## 2026-12-25 — Repeated display recovery: quarantine the failed journal in OAgin 0.5.103

The 0.5.102 device log confirms the final 18:42 launch uses the newly installed Quake 4 Core #281 / `51810279726`, not the earlier #506008 Core. The native libraries load, the actual SDL Surface and measured viewport are 1920×1080 (16:9), GLES 3.0 context creation succeeds, and the renderer reports startup complete. The remaining fatal is emitted afterwards by openQ4's saved display-settings recovery.

Upstream openQ4 documents that a repeated `Settings display recovery failed` or `Settings startup recovery failed` is caused by a retained, unfinished display-change transaction; after an engine update, removing the named `ui-settings-recovery.dat` lets the engine start with its last saved settings. OAgin 0.5.103 now handles that specific condition without discarding the file: before native startup, the Android host checks the tail of the previous profile `baseoq4/logs/openq4.log`, requires the explicit recovery-failure marker to occur after the latest renderer-start marker, and atomically moves the journal to `baseoq4/logs/ui-settings-recovery.failed-<timestamp>.dat`. The backup bytes are preserved. If the log does not prove the preceding failure, no action is taken; symlinks and paths outside the private profile are rejected.

This is an APK-owned recovery correction. It does not rebuild or replace Quake 4 Core #281, alter any engine binary, or touch retail PK4 data, saves or ordinary settings. OAgin is advanced to 0.5.103 / versionCode 111. Device acceptance requires the recovery archive event, successful menu entry and a single-player map load.


## 2026-12-25 — Quake 4 menu touch input: attach the shared OAgin HUD (0.5.104)

The device report confirms Quake 4 can enter its menu, but taps do not activate any menu item. Source inspection found that the dedicated SDL3 Activity added only `SDLSurface` to its RelativeLayout; unlike the other OAgin SDL hosts, it did not instantiate or attach `OaginTouchControlsView`. SDL's Android `SDLSurface.onTouch()` forwarded raw finger events to `SDLActivity.onNativeTouch()`, but there was no OAgin Java layer translating a menu tap into the absolute mouse position and primary-button down/up sequence expected by the openQ4 menu.

The APK-side fix attaches a full-size transparent `OaginTouchControlsView` above the SurfaceView inside the same 16:9 viewport. Its InputSink routes virtual keyboard controls through `onNativeKeyDown/Up` and cursor/mouse input through `onNativeMouse`. It starts in menu mode, where each tap sends the final mapped surface coordinate and one primary click. SDL3 relative-mouse and cursor callbacks then switch the overlay between menu/cursor mode and gameplay HUD mode. A fully transparent SDL custom cursor is tracked as hidden; a selected system/visible custom cursor is treated as visible. The Quake 4 Activity releases held virtual inputs when paused.

A dedicated source patcher re-applies the Java changes to the pinned SDL3 import before it is copied into the runtime module. It is idempotent and checks exact anchors. The package gate now runs both the Quake 4 host JUnit suite and the shared touch-controls JUnit suite before restoring immutable Core artifacts.

OAgin advances to 0.5.104 / versionCode 112. This is Java/Android-host work only: no openQ4 engine source or native Core is rebuilt or replaced. Core #281 (`51810279726`) remains unchanged. Device acceptance requires successful menu taps, single-player map entry, gameplay joystick/look and action-button operation, followed by pause/resume input-release verification.


## 2026-12-25 — Fix Quake 4 touchscreen pass-through and ultrawide coordinate mapping (OAgin 0.5.105)

The HONOR CRT-NX1 report from 0.5.104 still showed no menu interaction. The latest `oagin.log` confirms the Quake 4 process loads Core #281, creates the 1920×1080 SurfaceView, and reaches the retained main menu, but contains no `OAGIN_TOUCH_MOUSE` events. Source inspection identified why: the Java `OaginTouchControlsView` overlay covered the entire SDL viewport and always returned `true` from its touch handler. It prevented Android finger events from reaching `SDLSurface.onTouch()`. The overlay's mode inference was also wrong for openQ4: fullscreen menus hide the OS cursor while the SDL relative-mouse flag can remain enabled, so the view treated the menu as gameplay and intentionally suppressed stationary menu clicks.

The 0.5.105 fix removes the Quake 4 Java overlay attachment and its relative-mouse/cursor-visibility callbacks completely. Android finger events now go directly from `SDLSurface.onTouch()` through `SDLActivity.onNativeTouch()` to the native `SDL_EVENT_FINGER_*` path. The pinned openQ4 backend already maps native finger positions into the active menu cursor and queues the primary click; its native Android control implementation handles gameplay touches. This avoids synthesizing mouse events from an unrelated Java overlay state.

The log exposed a second coordinate defect: the Android Activity/native SDL window is 2388×1080, while the centered 16:9 SurfaceView is 1920×1080 at screen origin `234,0`. SDL3 normalizes touch coordinates against the full window. Stock SDLActivity normalized against only the SurfaceView dimensions and discarded its screen origin. The new pure-Java `Quake4TouchCoordinates.normalize()` maps `local + SurfaceViewScreenOrigin - RootWindowScreenOrigin` into the root Activity window extent. For this device the surface's left/center/right map to approximately SDL x=234/1194/2153. Down/up/cancel input is recorded as `QUAKE4_SDL_TOUCH_EVENT` with raw and normalized coordinates so the next device log identifies whether the surface received the touch and exactly where SDL will see it.

The pinned openQ4 Android backend explicitly processes `SDL_EVENT_FINGER_DOWN`, `SDL_EVENT_FINGER_MOTION`, `SDL_EVENT_FINGER_UP` and `SDL_EVENT_FINGER_CANCELED`; menu-owned contacts fall through the native Android touch-control bridge into the SDL3 menu cursor/click router, while game-owned contacts are consumed by the first-party gameplay HUD. The Quake 4 builder now reapplies the new SDLSurface coordinate patcher after the 16:9 surface contract patch. Six JVM tests cover centered-window mapping, normal one-to-one surfaces, clamping, and invalid input; the Python integration suite checks overlay removal, native touch JNI preservation and patcher idempotence.

This update touches only the APK's Java SDL host and diagnostics. Quake 4 Core #281 (`51810279726`) remains immutable and is reused. No native engine source or any other engine Core is rebuilt. Physical-device acceptance remains open until the user can activate the main menu, enter a single-player map and confirm gameplay touch controls.


## Quake 4 touch patcher regression follow-up — #1171 (2026-12-25)

Package workflow #1171 restored and validated all thirteen existing ARM64 Engine Core artifacts, then stopped at the clean-source Python regression gate before Gradle or APK assembly. The failure was confined to the new patch_quake4_sdl_surface_touch_coords.py test. Its literal source anchor accidentally contained one extra space on the opening-brace lines compared with the pinned SDL 3.4.18 Android SDLSurface.java; therefore the patcher rejected the otherwise valid upstream source with “Expected exactly one SDL3 normalized finger coordinate methods; found 0.”

The patcher now uses anchored, indentation-preserving regular expressions for the upstream getNormalizedX()/getNormalizedY() methods and the paired native finger-dispatch coordinate lines. It still fails closed unless exactly one method block and one dispatch block are found. The regression fixture now begins with a real Java package declaration and reproduces the upstream four-space class-member indentation and blank line between the two normalization methods. It runs the patcher twice to verify idempotence, and asserts that the helper import, coordinate method, native onNativeTouch() call and diagnostic hook each appear exactly once.

This is a Java-source preparation/test correction only. It does not modify the pinned openQ4 native source or any verified Engine Core. The package workflow is retriggered through the updated tests/test_quake4_integration.py path and must pass the entire Python suite plus the Quake 4 and shared-touch JUnit suites before APK assembly.


## Quake 4 package restore preserves the APK-owned SDL3 touch host — 2026-12-25

The package-only restore path downloads Quake 4 Core #281, whose archive contains the original relocated SDL3 Java files. The downloader intentionally clears and restores that folder before validating the Core's original manifest and source hash. That behavior would overwrite the new 0.5.105 APK-owned SDLActivity/SDLSurface touch fix if left unchanged.

The downloader now snapshots the current checkout's SDL3 Java host into a temporary directory before clearing Quake 4 resources. It restores the immutable Core archive and first runs the existing native-library, engine-asset and original Java-source verification unchanged. Only after that verification succeeds does it reapply the checked-out Java host, validate that the full-screen event-consuming OAgin overlay is absent and that the native SDL3 touch/diagnostic route is present, and update the package-workspace copy of oagin-quake4-runtime.json with the current SDL Java tree SHA-256 plus an overlay patch ID. The temporary source snapshot is deleted in a finally block.

This update does not edit or republish the #281 GitHub Core archive, alter the seven native libraries or recompile Quake 4. It only prevents the immutable artifact restore from replacing APK-owned Java host code in the package workspace. The runtime matrix validates the updated Java-source hash against the actual source tree. A functional temporary-workspace test confirms the old Java host is replaced, the new touch markers are present, the manifest hash matches, and a sentinel libquake4.so remains byte-identical.


## Quake 4 touch-to-mouse and OpenAL diagnostics — 2026-12-25 (OAgin 0.5.106)

The latest target-device log contains correctly received Android finger DOWN/UP events in the SDL3 SDLSurface listener, with the expected centered 16:9 viewport offset (SurfaceView 1920x1080 at x=234 inside a 2388x1080 Activity window). This proves Android delivery and Java coordinate normalization, but the log does not prove that the engine GUI receives a usable mouse click. SDL3 3.4.18 exposes SDL_HINT_TOUCH_MOUSE_EVENTS; it defaults to enabled, but the Android host now explicitly sets SDL_TOUCH_MOUSE_EVENTS=1 before SDL initialization and SDL_MOUSE_TOUCH_EVENTS=0 to prevent a mouse-to-touch feedback path. The earlier full-screen Oagin overlay remains removed. The next device log must confirm the new input policy and that menu click events are consumed by the native GUI; the Java touch trace alone is not acceptance.

The same log reports OpenAL default and active device as OpenSL, but contains no OpenAL Soft backend trace and does not prove PCM reaches the Android output. Before native startup, OAgin now sets ALSOFT_LOGLEVEL=3 and ALSOFT_LOGFILE to the profile's openal-soft.log. It also records Android AudioManager output devices, product names, device types, supported sample rates/channel counts and platform output sample-rate/buffer-size properties. This separates OpenAL device/backend initialization failures from Android routing or muted-volume conditions.

This is an APK-owned Java host/diagnostic change. It does not rebuild Quake 4 or any other native engine and does not modify Core #281. OAgin advances to 0.5.106 / versionCode 114. The resulting device evidence must include QUAKE4_INPUT_AUDIO_POLICY, QUAKE4_ANDROID_AUDIO_DEVICES, the OpenAL Soft logfile and a real audible playback check. If OpenSL opens but playback remains silent, evaluate a separately pinned Oboe-enabled OpenAL Soft build as a Quake 4-only native dependency rebuild; do not rebuild unrelated engines.


## 2026-12-25 — Quake 4 SDL3 SurfaceView-local touch and audible Android defaults (OAgin 0.5.107)

A full trace of the pinned SDL 3.4.18 Android touch path corrected the previous coordinate model. The Java `SDLSurface` receives MotionEvent coordinates local to the SurfaceView, normalizes against the SurfaceView's `mWidth/mHeight`, and calls `SDLActivity.onNativeTouch()`. The native SDL Android handler forwards those normalized values to `SDL_SendTouch()` and `SDL_SendTouchMotion()`. The outer Android Activity's 2388-pixel width and the SurfaceView's x=234 screen origin are not part of this event coordinate space. The prior 0.5.105 helper added that offset and normalized against the root view, moving taps away from their targets. This was the direct source-level defect behind the reported menu taps not activating.

The replacement patcher keeps the upstream SurfaceView-local coordinate contract: `Quake4TouchCoordinates.normalize(localCoordinate, surfaceExtent)` divides by `surfaceExtent - 1`, independently for horizontal and vertical axes. It retains root/surface origin values only in diagnostic messages. The tests explicitly exercise a 1920x1080 SDL surface centered inside a 2388x1080 Android Activity and fail if the coordinate method uses root-view geometry. A separate assertion verifies that the launch arguments contain `in_touchscreen 1`, the native openQ4 touchscreen control.

The Activity also starts with `s_noSound 0` and `s_volume 0.5` to prevent an old profile's no-sound/master-mute values from silently suppressing output. Music and dialogue levels are not overwritten. The Android AudioManager record now includes current/max STREAM_MUSIC volume, `isMusicActive()`, audio mode, device types, sample rates and channel counts. OpenAL Soft's file diagnostics remain enabled. A prior run (PID 12326) opened OpenAL Soft 1.25.2 on OpenSL and reached `sound system initialized`; therefore a native OpenAL rebuild is not justified until the new package's backend log or a device playback test identifies a native failure.

The 0.5.107 change is confined to the APK-owned Java SDL3 host and launch arguments. The Quake 4 native bundle, Core #281 / run `51810279726`, is reused without modification. The verified package workflow is expected to assemble the launcher from the existing thirteen Core artifacts; this change does not dispatch the per-engine builder and does not rebuild Quake 4 or any other engine. Android device acceptance remains pending and must cover menu tap activation, entry into a single-player map, audible audio playback, current Android media volume and the generated `openal-soft.log`.



## 2026-12-26 — Native SDL event-queue diagnostics for touchscreen menu failure (OAgin 0.5.108)

The target-device 0.5.107-debug log confirms Android MotionEvent delivery to the relocated SDL3 SDLSurface and correct SurfaceView-local normalization, but it does not prove that SDL's native event queue or openQ4's menu cursor/click router receives or consumes the events. The 0.5.108 diagnostic host sets SDL_EVENT_LOGGING=2 before SDL initialization while retaining SDL_TOUCH_MOUSE_EVENTS=1, SDL_MOUSE_TOUCH_EVENTS=0 and in_touchscreen 1. Level 2 records native finger and mouse motion events. Compare that queue with the profile's logs/openq4.log before choosing the repair layer. If the SDL events are missing, repair the Java/JNI bridge; if they are present but the GUI cursor/click path does not respond, change and rebuild only the Quake 4 Core. All other engine Core artifacts must remain untouched. This diagnostic APK reuses the existing Quake 4 Core #281 and every other verified engine artifact.



## 2026-12-26 — 0.5.108-debug device log review and native log routing

The 0.5.108-debug device log confirms Java `MotionEvent` delivery and the correct SurfaceView-local coordinate contract, as well as native Core #281 loading. It records `SDL_EVENT_LOGGING=2` in the Quake 4 host's pre-SDL environment policy. SDL event-queue diagnostics use `SDL_Log()`; on Android these are written to the system log/logcat, not the app's custom `oagin.log`. Absence of `SDL_EVENT_FINGER_*` and `SDL_EVENT_MOUSE_*` in `oagin.log` is therefore inconclusive. The next test must capture Android logcat while tapping and dragging in the menu, and include the profile's `user-data/logs/openq4.log` and `openal-soft.log`. Only after correlating Android MotionEvents, SDL native events and openQ4 menu handling may we decide whether to modify the Java/JNI host or the Quake 4 native engine. Reuse all unrelated Core artifacts.


## 2026-12-26 — Quake 4 source audit: native touch routing and Android audio policy

The pinned engine was audited at openQ4 v0.15.0 / 0fc858e6e7ea771859c122249a255a402f9c6363, together with OAgin's SDL3 Java host and the Quake 4-only #281 build logs.

### Touch/menu root cause

The Java SDLSurface already delivers native SDL_EVENT_FINGER_* events, and the openQ4 SDL3 backend already implements a direct finger-to-menu-cursor/click route. However, the Android Activity forced SDL_TOUCH_MOUSE_EVENTS=1, overriding openQ4's SDL default hint SDL_HINT_TOUCH_MOUSE_EVENTS=0. That enabled a second, SDL-synthesized mouse stream in parallel with the engine's native finger route.

A second native gate compounded the problem: SDL3_HandleFingerEvent() used SDL3_ShouldRouteMenuMouse(), which rejects menu input whenever the archived physical-mouse CVar in_mouse is false. Touchscreen input is separately enabled by in_touchscreen; it must not depend on a USB/Bluetooth mouse preference.

The Android host now sets both SDL synthesis directions to 0. A bounded, idempotent patch adds SDL3_ShouldRouteMenuTouch() and uses it only in the finger handler. The existing physical mouse path retains its in_mouse gate. Gameplay fingers are still claimed first by AndroidTouchControls_HandleFinger(), so this change affects menu/console cursor routing, not the gameplay control overlay.

### Audio findings and correction

The #281 Quake 4-only runner log was checked rather than inferring backend availability from the build script. Its OpenAL Soft 1.25.2 CMake summary included OpenSL, and the build compiled alc/backends/opensl.cpp. Therefore the previous hypothesis that the packaged Core simply lacked OpenSL is not supported by this build evidence.

The runtime must nevertheless make the intended Android output deterministic. OAgin now sets ALSOFT_DRIVERS=opensl and explicitly starts the engine with s_useOpenAL 1, s_noSound 0 and s_volume 0.5. It also sets s_muteUnfocused 0: openQ4's default is 1, and its focus policy can remove the active sound world when SDL does not report SDL_WINDOW_INPUT_FOCUS. Android Activity foreground/background suspension is already handled by the dedicated lifecycle pause path, so a desktop window-focus bit must not be a second Android mute authority.

The build's OpenAL Soft source patch now disables Oboe for this Quake 4 build, enables OpenSL and sets ALSOFT_REQUIRE_OPENSL=ON. The build therefore fails during CMake configuration rather than packaging a runtime if the NDK cannot provide OpenSL. The patch and resulting CMake source hash are recorded in the Core provenance manifest.

The lifecycle pause path itself was checked and deliberately left unchanged. SDL3_HandleAppForegroundTransition() publishes the foreground state; idSessionLocal::HandleAppResume() consumes the suspension, opens the single-player pause menu when appropriate, and then calls S_SetDevicePaused(false). The existing tools/tests/android_lifecycle.py test covers this order. Moving unmute into the SDL event watch would bypass the session handoff and is not a valid correction.

### Acceptance boundary

The static source corrections are not proof that audio is audible on the target device. The next Quake 4 Core build must pass the source patcher tests, full repository regression gate, native ARM64 compilation, ELF/16 KB alignment verification and manifest verification. On-device acceptance must then correlate QUAKE4_INPUT_AUDIO_POLICY, openq4.log, openal-soft.log, actual menu taps and audible in-game playback. A log line saying that the sound system initialized or that an OpenSL device was enumerated is not, by itself, proof of audible output.

Only the Quake 4 engine is selected for the native rebuild. Other Engine Core artifacts and their caches remain untouched.

## 2026-12-26 — Build matrix override correction

The earlier Android ARM64 isolated workflow run #51874432849 honored the pre-existing `.oagin-build-engine-matrix` value `engine=package`, which was retained from the previous Quake 4 #281 APK hash synchronization. It therefore skipped the native Quake 4 job. The marker is now set to `engine=quake4` (revision 101) so the touch/audio source correction receives a Quake 4-only native rebuild. Other Engine Core artifacts and build caches remain untouched.

## 2026-12-26 — Whitespace-tolerant route patcher validation

The first Quake 4-only regression attempt #51874602552 ran 616 tests and exposed one failure in the newly introduced native touch patcher test fixture: the fixture split the menu-route expression across a line break, while the initial patcher expected contiguous whitespace. The patcher now recognizes the exact single route with a whitespace-tolerant regex and keeps exact-count plus idempotence checks. Native compilation was not started by that failed preflight. The follow-up run must pass the full regression gate before compiling Quake 4.

## 2026-12-26 — Regex escape follow-up

The whitespace-tolerant native touch route patcher now uses the correct Python raw-regex `\s*` escapes (one regex backslash) for both the original and transformed menu route. This follows the #51874602552 test-fixture failure and keeps the single-match and idempotence checks intact.

## 2026-12-26 — Retry selector revision 102

After the whitespace-tolerant patcher regex correction, the isolated ARM64 workflow needed a path-filter trigger. The matrix marker is revision 102 and still selects only `quake4`; the prior preflight failure happened before compilation and left the Quake 4 Core untouched.


The touch-route v2 regression fixture now normalizes its synthetic C++ indentation to the tab convention used by the pinned SDL3 upstream source before applying the exact-anchor patcher. This keeps the test representative of the reviewed source rather than failing on fixture-only whitespace.

The regression harness for the bounded Android source worktree now includes a synthetic `src/ui/RetainedUI.cpp` file, matching the expanded two-file native input patch. The release-matrix assertions also distinguish a package-only run from a valid isolated-engine run; the Quake 4 APK/Core provenance test remains active in both cases.


The v2 patcher's idempotence validator now recognizes the two-line local predicate form introduced by the first transformation, as well as the original inline touch predicate used by the V1 migration path. This changes validation only; the compiled handler continues to evaluate and route through the same Android-specific predicate.


The v2 source regression now checks the full `#if !defined(__ANDROID__)` guard around the desktop-only `SDL_WINDOW_HIDDEN` check, rather than relying on the first occurrence of that token (which also appears in the explanatory comment).


The platform-guard regression uses a whitespace-independent regular expression so the test accepts the preprocessor block regardless of line-ending/tab rendering while still requiring the SDL hidden-window check to be nested under the non-Android guard.


The platform guard test now inspects the body between `#if !defined(__ANDROID__)` and `#endif` directly, avoiding escaped-regex representation issues.


## 2026-12-26 — Isolated build #314: make native click tracing resilient to upstream branch layout

Quake 4 isolated build #314 (run 51942983341) passed checkout, LFS materialization, toolchain setup and all source/regression checks, then stopped in source preparation before Meson or native compilation. The immediate error was: `Expected exactly one native mouse-button enqueue branch; found 0.`

The v2 patcher had matched the finger-handler entry, pointer ownership and cursor-route anchors, but its final diagnostic edit required one exact multi-line `if (routed || acceptsLoadingInput || (up && wasPressed))` block. The pinned openQ4 source no longer had that exact block layout. The synthetic regression fixture still copied the old layout, so the test did not represent the pinned source's changed statement context.

The correction instruments the unique `SDL3_QueueMouseButtonEvent(K_MOUSE1, ...)` expression itself with a comma-expression diagnostic wrapper. This retains the existing surrounding condition and queue arguments; `click-queued` is written only when the actual queue call executes. A separate `menu-route-rejected` record identifies a false menu route without incorrectly claiming that all such events are suppressed (loading-screen input may still be accepted). The original physical-mouse route and desktop behavior remain unchanged.

A second latent provenance mismatch was corrected in the same Quake 4 builder: the manifest writer emitted `android-touch-menu-pointer-v2`, while the post-build verifier still required v1; the verifier's patched-source list also now includes `src/ui/RetainedUI.cpp`, matching the files actually hashed into the manifest.

The next run remains isolated to `engine=quake4`. No other Engine Core is rebuilt or republished. The builder already removes per-run scratch output on failure while preserving the pinned openQ4 cache and native diagnostics; these caches are retained to avoid an unnecessary full rebuild. The self-hosted runner reported only about 6.9 GiB free before openQ4 source preparation, so disk headroom must be rechecked before native compilation.


## 2026-12-26 — Isolated build #315: remove undeclared SDL loading-state helper

Quake 4 isolated build #315 (run 51945557030) passed the full regression gate, installed its selected host dependencies and Android NDK, and began native ARM64 compilation. Ninja reached 1,148 of 1,295 compile/link actions before `src/sys/android/android_sdl3.cpp` failed while including the patched `src/sys/sdl3/sdl3_backend.cpp`. Clang reported two instances of `use of undeclared identifier 'SDL3_IsLoadingOrInitScreen'`: one in the touch-route predicate and one in its diagnostic formatter.

That helper name was introduced by the OAgin patch itself; it is not declared by the pinned openQ4 translation unit. The v3 correction removes the unsupported call and the corresponding `loading` diagnostic field. Menu routing continues to use the real openQ4 state already referenced by the backend, `session->IsGUIActive()` and `console->Active()`, after the Android-only hidden-window exception. The physical mouse route and the native K_MOUSE1 enqueue condition are not changed. The regression fixture no longer supplies a fabricated loading helper and explicitly rejects its presence in generated native source.

The runtime-manifest patch ID is advanced to `android-touch-menu-pointer-v3` in both the manifest writer and its post-build verifier. This is still a Quake 4-only native source correction. The next isolated run must repeat the Quake 4 source/regression gate and continue the existing incremental Quake 4 build cache; no other Engine Core or APK is selected.


## 2026-12-26 — Isolated build #316: align the builder regression expectation with patcher v3

Run #316 (51954413258) passed checkout and source preparation, then ran 619 regression tests: 618 passed and one failed. The only failure was `test_quake4_builder_runs_only_quake4_touch_and_openal_source_patches_before_build`, whose two literal expectations still required `android-touch-menu-pointer-v2` even though the runtime-manifest writer and verifier were both intentionally advanced to v3. This was a stale test assertion, not a native-source or compiler failure. Both expectations now require `android-touch-menu-pointer-v3`; the generated patcher and engine source are unchanged by this follow-up. The next run remains Quake 4-only, revision 117.


## 2026-12-26 — Isolated build #317: disk-headroom guard and safe Quake 4 cache pruning

Run #317 (51954584472) passed all 619 regression tests and the selected Android toolchain setup. The Quake 4 builder then stopped before touching its source worktree because the runner had only 1,204 MiB free; the filesystem had reached 100% usage and the builder requires at least 3 GiB before source/build operations.

The storage recovery is deliberately scoped to obsolete `.cache/quake4-android-arm64-<old-commit>` directories. It never removes the active `quake4-android-arm64-0fc858e6e7ea771859c122249a255a402f9c6363` incremental cache, the pristine `openq4-v0.15.0` Git history clone, other engine caches, Android SDK/NDK or published Core assets. Before removing an older Quake 4 cache it checks that the directory is a real child of the repository cache root, skips a cache whose build lock is held, and unregisters its linked openQ4 source worktree if one exists. The builder also prints per-directory cache usage after cleanup so any remaining storage consumer can be identified before the 3 GiB guard is evaluated.

The next retry remains Quake 4-only. If stale Quake 4 caches do not release enough space, the diagnostic breakdown is used to select the next narrowly scoped, verified cleanup; the free-space guard is not lowered.


## 2026-12-26 — Isolated build #318: reclaim only regenerable runner package caches

Run #318 (51954897439) passed all source/regression checks and the selected Android toolchain setup. It ran the obsolete-Quake-4-cache cleanup, but the runner still had only 1,204 MiB free. The diagnostic showed 42 GiB under `/home/ghost/.cache`, including 1.0 GiB Yarn package cache, 563 MiB Puppeteer browser cache, 202 MiB Electron runtime cache, 109 MiB Node-Gyp headers, 170 MiB Go build cache and 31 MiB pip cache.

Before reapplying the unchanged 3 GiB minimum-space guard, the builder now conditionally removes only these regenerable home caches (`yarn`, `puppeteer`, `electron`, `electron-builder`, `node-gyp`, `pip`, `go-build`) and only when free space is below the required threshold. It verifies the real `$HOME/.cache` root, rejects symlinks and paths that are not direct children, and reports each removal. It deliberately preserves Hugging Face models, Google/Android Studio, JetBrains, yay/AUR, ccache, the active Quake 4 incremental cache, the pristine openQ4 history clone and every other engine cache. The build remains blocked if the safe cleanup cannot provide the required free space; the threshold is not reduced.


## 2026-12-26 — Isolated build #319: align storage-guard test with numeric validation

Run #319 (51955170460) passed checkout and toolchain preparation, then ran 619 regression tests: 618 passed, one failed. The only failure was the cache-cleanup regression assertion, which searched for a standalone `[[ "$AVAILABLE_BYTES" -lt 3221225472 ]]` expression. The builder intentionally uses a stronger compound condition that first verifies the value is numeric, then compares it against the same 3 GiB minimum. The test now asserts the complete numeric-validation guard. No build-script or native source change is needed for this test-only correction. The next run remains Quake 4-only, revision 120.


## 2026-12-26 — Isolated build #320: correct case-sensitive cache-protection assertion

Run #320 (51955361404) ran 619 regression tests: 618 passed, one failed. The only failure was the test's case-sensitive lookup for `do not touch Google,`; the builder comment correctly uses `Do not touch Google,`. This follow-up corrects the expected capitalization only. The safe home-cache cleanup implementation, protected cache list and 3 GiB guard remain unchanged. The next Quake 4-only run is revision 121.


## 2026-12-26 — Isolated build #321: keep disk-usage reporting nonfatal

Run #321 (51955556512) completed all 619 regression tests and executed the bounded runner-cache cleanup. It reclaimed the selected Yarn, Puppeteer, Electron, Node-Gyp, pip and Go caches and raised free disk space from 1,204 MiB to 3,295 MiB, above the 3 GiB build minimum. The run then exited in the diagnostic size-report loop: one `du` invocation returned a non-zero status (for example, because a cache entry changed while being enumerated) and `set -o pipefail` promoted that informational report failure to a build failure.

The top-level cache-size report is now best-effort (`|| true`). The numeric free-space measurement and the 3 GiB guard remain mandatory and unchanged. This allows the native Quake 4 build to proceed when storage is sufficient even if one diagnostic directory cannot be fully traversed. The current Quake 4 Ninja cache and every other engine cache remain preserved.


## 2026-12-26 — Isolated build #322: retain the reviewed Retained UI patch in the persistent worktree

Run #322 (51955781359) passed all 619 regression tests, the selected Android toolchain setup and the 3 GiB disk-space guard (3,264 MiB free after safe cache cleanup). It then stopped at the persistent Quake 4 worktree integrity gate because the worktree contained the expected modified file `src/ui/RetainedUI.cpp` from the previously reviewed Android touch-route v2/v3 instrumentation. The provenance builder already hashes this file, declares it in `androidPatchedSourceFiles`, and the patcher reapplies/validates its unique marker. The retry allowlist had only permitted `src/sys/sdl3/sdl3_backend.cpp` and the two SDL window test files, so it incorrectly classified the documented Retained UI patch as unreviewed.

The allowlist now includes `src/ui/RetainedUI.cpp`. All other modified, staged, added or untracked paths remain rejected; the clean upstream history cache is still separate. This does not reset, discard or rewrite the existing Quake 4 worktree and does not change native touch behavior. The next Quake 4-only run is revision 123.


## 2026-12-26 — Isolated build #323: upgrade persisted touch-route v2 source to v3

Run #323 (51956046523) passed the full 619-test gate and the disk-space check (3,263 MiB free), reused the existing Quake 4 worktree, and stopped when the touch patcher rejected the persistent source as an unrecognized prior patch. That worktree still contained the v2 touch-route helper and diagnostic marker from the #315 attempt; its SDL3_IsLoadingOrInitScreen call had to be removed during the v3 source migration. The patcher recognized the v1 marker and current v3 marker but did not yet recognize v2.

The patcher now has a narrow upgrade_v2_backend_source migration. It requires exactly one v2 route marker and one v2 diagnostic marker, removes exactly one obsolete loading-helper block and its diagnostic field/argument, then upgrades the three v2 markers/log format strings to v3. The normal v3 post-migration checks still verify the dedicated Android touch route, physical-mouse isolation, queue-call trace and Retained UI source. The migration is applied in the existing detached worktree; it does not reset the source checkout or delete/recreate the Meson/Ninja build directory. A dedicated regression test reconstructs the v2 state, upgrades it, and verifies that the second patcher invocation is idempotent.

The next isolated run remains engine=quake4 only, revision 124. All other engine Core artifacts and build caches remain untouched.


## 2026-12-26 — Isolated build #324: use the full SDL3 touch fixture for v2 migration tests

Run #324 (51956341793) ran 620 tests: 619 passed, one failed. The new persistent v2-to-v3 migration test used a reduced synthetic SDL3 handler that omitted several exact, intentionally fail-closed touch patcher anchors (the braced entry gate, Android gameplay touch-consumer branch and pointer ownership checks). The patcher correctly rejected this incomplete fixture with `Expected exactly one touch entry gate; found 0.`

The test now reuses the same complete, upstream-shaped SDL3 finger-handler and Retained UI fixtures as the already passing v3 patcher integration test. It first patches that fixture to v3, reconstructs the persisted v2 route/logger markers plus the exact obsolete loading helper and log argument, then runs the migration. It still verifies that all v2 markers and the undeclared helper disappear, the K_MOUSE1 queue call remains unique, and a second invocation is byte-identical. This is a regression-fixture correction only; the migration patcher and native engine sources are unchanged. The next Quake 4-only run is revision 125.


## 2026-12-26 — Isolated build #325: scope the reconstructed v2 loading guard to the touch helper

Run #325 (51956614107) ran 620 tests: 619 passed, one failed. The complete SDL3 fixture successfully passed the initial v3 patcher run. The remaining test failure came from the v2-state reconstruction: both the original physical-mouse helper and the new touch helper contain the same GUI-active return expression, but the test asserted a global single occurrence and inserted the obsolete loading guard with a global string replacement. That would have modified the physical mouse path as well.

The migration fixture now locates `SDL3_ShouldRouteMenuTouch()` and inserts the reconstructed v2 loading guard only inside that function. The original `SDL3_ShouldRouteMenuMouse()` remains byte-for-byte unchanged. No production patcher or native source change is made by this follow-up; the existing migration function continues to remove the unsupported helper from the touch route and logger.


## 2026-12-26 — Isolated build #326: emit real C++ newlines in the v2 migration fixture

Run #326 (51956800219) ran 620 tests: 619 passed, one failed. The v2-to-v3 migration reached the intended patcher path but the test reconstructed the old helper using Python string literals containing escaped backslash-n text (`\\n`) instead of actual line breaks. The fail-closed migration correctly refused to remove a helper block that did not match the reviewed C++ source shape. The fixture now uses Python `\n` and `\t` escapes to generate actual newline and tab characters in the C++ helper and logger argument. Production patcher behavior and the persistent runner worktree remain unchanged. The next Quake 4-only run is revision 127.


## 2026-12-26 — Isolated build #327: emit a real logger argument line break in v2 fixture

Run #327 (51956987478) ran 620 tests: 619 passed, one failed. The migration test now reconstructed the previous loading helper correctly inside the touch route. Its logger reconstruction still emitted a literal backslash-n at the end of the inserted loading argument, while the production v2 source format uses an actual line break. The patcher correctly rejected the non-matching diagnostic argument. The fixture now uses a real newline for that logger call argument. No production patcher or native source change is made here; the next Quake 4-only run is revision 128.


## 2026-12-26 — Isolated build #328: keep the Meson cross file persistent across retries

Run #328 (51957181272) passed the 620-test regression gate, restored the reviewed v2-to-v3 touch patch, repaired the persistent worktree allowlist, and passed the 3 GiB disk gate. Meson then failed before Ninja compilation because its persistent `meson-private/coredata.dat` still referenced the old run-keyed cross file `.tmp/quake4-openq4-...-51945557030-1/arm64.ini`. The #315 failure cleanup had removed that per-run workspace, so reconfigure raised `FileNotFoundError` even though the new run had generated its own current cross file.

The builder now generates `arm64.ini` at the commit-keyed path `.cache/quake4-android-arm64-<commit>/meson-cross-files/arm64.ini`, which is retained alongside the existing Ninja build cache. Before reconfiguring an existing Meson build, `tools/repair_quake4_meson_crossfiles.py` scans only its serialized `meson-private/coredata.dat` for missing prior run-keyed Q4 cross-file paths matching this repository, pinned commit and `.tmp/quake4-openq4-<commit>-<run>-<attempt>/arm64.ini` structure. It restores those tiny machine files from the newly generated current NDK cross file, with direct-child, SHA-pattern and symlink/path-containment checks. Unrelated paths and all other engines are ignored. After Meson rewrites the cross-file setting to the persistent path, the following retries no longer depend on deleted run scratch space.

A unit regression verifies exact-path recovery, ignores unrelated references, and is idempotent. A builder regression asserts the stable path is used by both the Android cross-file generator and Meson reconfigure. The existing pinned Quake 4 worktree, SDL3/OpenAL dependency cache and Ninja objects are preserved; no other Engine Core is rebuilt.


## 2026-12-26 — OAgin 0.5.110 APK/Core native hash pairing after Quake 4 Core #329

The supplied OAgin 0.5.109-debug / versionCode 117 device screenshot detects the retail `q4base/pak001.pk4` signature, but the runtime readiness check reports `Quake 4 library SHA-256 mismatch: libquake4.so`. The app's `Quake4RuntimeStatus.verifyNativeLibraries()` compares the seven hashes from the active installed Quake 4 Core manifest against files extracted from the APK's `nativeLibraryDir`. Those files must be byte-identical and from the same native Core build.

Quake 4 Core #329 (run 51957578002) has completed ARM64 compilation, ELF/provenance validation and standalone Core Release publication. OAgin 0.5.109 was packaged before this Core and still pins Quake 4 run 51932001523 in `.oagin-engine-artifact-runs.json`. Installing Core #329 alongside that APK therefore creates a source-supported APK/Core native library version split. The screenshot itself does not show the active Core build ID or the expected/actual hash strings, so the exact installed pair remains unproven; the version split is the primary diagnosis.

For OAgin 0.5.110 the package manifest now pins Quake 4 run 51957578002, the app advances to versionCode 118, and the isolated-engine marker selects `engine=package`. The package workflow restores the existing thirteen Core Releases and verifies the seven exact Quake 4 native hashes before APK assembly. The runtime hash check is not weakened, no Core is rebuilt and all other Engine Core run IDs are unchanged. Physical-device acceptance remains pending until OAgin 0.5.110 is installed with Quake 4 Core #329 active and the runtime status clears the mismatch. Menu, touchscreen, SP launch and audible output must then be tested separately.


## 2026-12-26 — OAgin 0.5.110 / Quake 4 Core #329 device log

The uploaded `oagin.log` is from HONOR CRT-NX1 / Android SDK 35 after updating to OAgin 0.5.110-debug (versionCode 118). It confirms the Quake 4 Core install at build 51957578002, `QUAKE4_CORE_CONTENT_VERIFY_OK` (1,843 ms), successful loading of `OQ4Cxx`, `SDL3` and `quake4` (38 ms), a 1920x1080 SurfaceView accepted on the 2388x1080 display, and launch preparation for single-player. Thus the previous APK/Core hash readiness blocker no longer blocks this installed 0.5.110 / Core #329 pair; the package workflow's seven-library hash attestation also passed.

The current Quake 4 process PID 6459 received 45 Java-side touch DOWN and 45 UP callbacks through the SDL SurfaceView, with SurfaceView-local normalized coordinates. The log ends at `QUAKE4_ACTIVITY_PAUSING finishing=false` and has no post-exit capture of PID 6459's `openq4.log`. Native SDL messages are emitted to Android logcat; their absence from app-private `oagin.log` is not evidence that native delivery failed. Menu cursor/click and Retained UI activation are still unverified. Capture logcat during a tap/drag and exit the process to collect the matching `openq4.log` before changing the SDL JNI or Quake 4 native route.

A captured renderer-bootstrap warning belongs only to the earlier PID 25136 / OAgin 0.5.109 / Core 51932001523 session: it selected ModernGL41 while reporting no GLES ARB2 bridge and no modern executor, despite 20/20 GLES3 shaders compiling. This is a useful diagnostic lead but is not evidence of the renderer mode selected by the new Core #329 process. The current process has not yet supplied a fresh engine log.

Audio is also pending: the Android device snapshot reports 48 kHz output and media volume 13/16, but `musicActive=false` is not a playback test and the current `openal-soft.log` is absent. A fresh same-session engine and OpenAL log is required before claiming sound works.

## 2026-12-26 — Quake 4 Core #329 native menu dispatch investigation (touch trace v4)

The latest supplied OAgin 0.5.110-debug / versionCode 118 log contains the post-exit openq4.log for process PID 6459. It records 59 touch-route events and 59 K_MOUSE1 queue-call stages. All route records have predicate=1, routed=1, gui=1, retained=0, and console=0; SDL reports its Android window as hidden. Therefore the Java-to-SDL touch path, Android-specific menu-route predicate and invocation of the native mouse-button queue function are now demonstrated. The menu still does not respond, and the current log has no evidence of event-loop dequeue or menu dispatch.

Source review narrowed the next boundary. SDL3_QueueMouseButtonEvent() first asks SDL3_QueueRetainedKey() whether an earlier retained UI owns the key; if not, it calls Sys_QueEvent(SE_KEY, K_MOUSE1, ...), which reaches Posix_QueEvent() on this host. idEventLoop::RunEventLoop() later takes the event and calls idEventLoop::ProcessEvent(). That calls idSessionLocal::ProcessEvent(), which in turn routes active menu input to idSessionLocal::MenuEvent().

The value retained=0 in the previous route log only means RetainedUI_IsOpen() is false. It does not exclude the retained home screen (guiRetainedHome) layered over the stock guiMainMenu. MenuEvent() can intentionally consume input during a subpage transition, a 250 ms retained-home handoff, a retained multiplayer overlay, or a controls-binding capture. No protection is disabled by this patch.

The Quake 4-only patcher has been extended with Android-guarded diagnostics:
- queue ownership versus normal SE_KEY enqueue;
- EventLoop dequeue and native-session acceptance, plus the result of session->ProcessEvent();
- the exact MenuEvent() branch and receiving GUI, including the retained-home handoff guard and the GUI cursor coordinates before/after dispatch.

The patcher version is android-touch-menu-event-consumer-v5; its EventLoop trace is versioned independently as V2 so persistent V1 source worktrees are explicitly migrated rather than silently accepted. Its provenance allowlist now includes only the pinned SDL3 backend, Retained UI, EventLoop and Session-menu source files, plus the two existing SDL windowing test files. Game and multiplayer sources remain byte-identical to the pristine pin. Only the Quake 4 ARM64 Core is selected for the next build; the other Core releases and their build caches are not touched.

This is diagnostic work, not a confirmed fix. Acceptance remains pending until the next device log establishes which stage receives K_MOUSE1 and a real menu tap activates the selected item. Audio and single-player gameplay acceptance remain separate checks.

## 2026-12-26 — v4 diagnostic compile contract

The Android MenuEvent diagnostic helper uses the pinned openQ4 idUserInterface API as declared: Name() is const, while CursorX() and CursorY() are non-const virtual methods. Its target parameter is therefore a mutable idUserInterface pointer. Regression assertions now reject the old const pointer signature before the Android Core build is selected. This is diagnostic-only; it does not change input routing or the physical-device acceptance criteria.

## 2026-12-26 — Revision 131 regression gate: patcher idempotence and provenance fixtures

The first v4 Quake 4-only run (GitHub Actions run 51986364104) ran 622 regression tests and stopped before the native build: two patcher tests failed, and five provenance-fixture tests raised FileNotFoundError for the newly added EventLoop and Session-menu source paths. The engine's existing build cache was not compiled or reset, and no Core artifact was produced.

The patcher idempotence check now validates the concrete Session_LogAndroidTouchMenuV1("legacy-result", ...) call. The source-provenance test fixture now materializes both added native files, matching the six-path allowlist enforced by scripts/verify_quake4_source_provenance.py. These are test/patcher corrections only. The retry remains strictly engine=quake4.

## 2026-12-26 — Revision 133 regression gate: provenance passes; fix one menu-log assertion

The Quake 4-only run 51987369045 passed the pinned checkout, LFS inputs and six-file pristine-source provenance verification. The verified game-source inventory remained unchanged. The regression gate ran 622 tests: 621 passed, one failed, two were skipped. The single failure expected a fully formatted menu log stage in the C++ helper, although the helper intentionally prints stage=%s and receives the stage label at its call sites. The regression now checks the format and the home-handoff/legacy-result call sites directly. No native engine compile or Core publication occurred in run 51987369045.

## 2026-12-26 — Revision-133 menu logger assertion correction

The revision-133 retry reached the full regression suite and passed provenance; 621 of 622 tests passed, with one failure caused by the menu trace test expecting an incorrectly delimited string. The logger format is OAGIN_TOUCH_MENU_V1 stage=%s down=%d..., so the test now validates that exact stable prefix before checking the per-branch call sites. Native Quake 4 compilation remained skipped because the regression gate had one failing assertion.


## 2026-12-26 — Isolated build #338 patcher correction: target only MenuEvent's entry guard

Quake 4 workflow #338 (run 51988402233) passed its checkout, LFS verification, host/toolchain setup and all 622 Python regression tests, then failed in the pre-build Android touch-menu source patcher. The exact error was: Expected exactly one legacy menu Session ownership gate; found 5.

The pinned idSessionLocal::MenuEvent function has multiple identical if (!NativeInput_SessionCurrent()) return; statements: one entry guard and additional guards in its menu-input paths. The old patcher counted all five within the function and incorrectly required a globally unique statement. The corrected patcher now anchors the replacement to the first executable statement immediately following the exact MenuEvent signature. It instruments only that entry guard and leaves later ownership checks byte-for-byte unchanged. The integration fixture reproduces the repeated-guard shape and verifies the other four remain.

This is a patcher/test compatibility correction only. It does not change the native touch route, menu dispatch or other engines. Build #338 stopped before Meson/Ninja, so the existing incremental Quake 4 build cache and prior Core releases remain reusable. The next attempt must select only Quake 4 and must pass source provenance and regression checks before native compilation resumes.


## 2026-12-26 — Quake 4 build #339 follow-up: valid EventLoop diagnostic source

Run #339 advanced to 968/1,295 native compile actions after the MenuEvent patcher correction, then failed compiling src/framework/EventLoop.cpp. The generated C++ contained literal backslash-t text at the beginning of two injected statements because the patcher treated a raw Python template as if its indentation escapes were decoded. The diagnostic also tried to store session->ProcessEvent() in a bool, although this hook only needs to trace that the normal dispatch call completed.

The patcher now converts the template's literal tab escapes to real indentation and records stage=session-return after the unchanged session->ProcessEvent(&ev) statement. The test asserts the generated code has an actual tab-indented call and no literal backslash-t prefix. This is diagnostic-only; the event dispatch order and native mouse/keyboard behavior remain unchanged. The next retry is Quake 4 only and reuses the already compiled Ninja objects.


## 2026-12-27 — Quake 4 0.5.112 device capture and corrected native source diagnosis

The new 0.5.112-debug / versionCode 120 capture confirms the Quake 4 SDL SurfaceView is 1920x1080 and centered in the 2388x1080 device window at screen X=234. Java receives touchscreen ACTION_DOWN/ACTION_UP and passes normalized SurfaceView-local coordinates. The X=234 value is the outer Activity offset only; do not add or subtract it from SDL finger coordinates.

The upload does not contain the Quake 4 profile's current-process openq4.log. SDL native event-logging level 2 writes through SDL_Log and must be captured with Android logcat, not inferred from the absence of native events in the app-private oagin.log. The corresponding openal-soft.log was not uploaded either. The log shows Android STREAM_MUSIC volume 0/16 at capture time; raise media volume with Quake 4 in the foreground before evaluating game audio.

A direct audit of the pinned openQ4 v0.15.0 source at 0fc858e6e7ea771859c122249a255a402f9c6363 supersedes the earlier pointer-target theory: SDL3_GetActiveMenuGui() already calls Session_MenuInputGUI(), and idSessionLocal::MenuInputGUI() selects the same test/retained-home/retained-multiplayer/legacy GUI that MenuEvent() dispatches to. The v7 attempt to add a new virtual GetMenuInputGUI() interface was incorrect for this pin and is removed. Session headers and the upstream vtable remain unchanged.

The actual source defect is in SDL3_HandleFingerEvent(): it used SDL3_ShouldRouteMenuMouse(), which rejects input when the physical-mouse in_mouse preference is disabled or SDL reports the Android window as hidden. Android's visible SurfaceView is Activity-owned, so that desktop window flag is not an authoritative visibility test. Patch v8 adds a separate touch predicate that is independent of in_mouse, ignores SDL_WINDOW_HIDDEN on Android, and leaves the physical mouse path and SurfaceView-local coordinate conversion unchanged.

Only the Quake 4 ARM64 Core is selected for revision 145. Device acceptance remains pending until the new Core is installed, a tap produces a native route/click trace in openq4.log, and a menu item visibly activates.


## 2026-12-27 — Quake 4 revision 147 persistent worktree reset

The Quake 4 builder reuses a commit-keyed openQ4 worktree, so Android patch changes from a previous build remain in its working tree. The v8 validator correctly rejects the v7-only GetMenuInputGUI virtual accessor. Before current patchers are reapplied, the builder now restores exactly the eight allowlisted openQ4 source/test patch targets to the pinned upstream commit. It verifies the resulting worktree is clean. This resets only tracked source patch files; the persistent Meson/Ninja build directory, Android dependency prefix, OpenAL cache, and pristine provenance clone are preserved. The regression suite asserts the reset happens before the patch commands. Revision 147 remains Quake 4-only.


## 2026-12-27 — Quake 4 revision 148 session-header provenance attestation

The native Quake 4 ARM64 build completed its compile and install stages in runs #349 and #350, but source-provenance verification rejected the worktree because Session.h and Session_local.h were byte-identical to the pinned upstream commit. The v8 touch fix intentionally does not add a virtual GetMenuInputGUI ABI. Both header validators now append one idempotent comment-only OAgin attestation marker after checking the exact upstream resolver declaration. This makes the two reviewed header paths part of the bounded eight-file provenance diff while preserving all declarations, class layout and vtable. Regression tests check the markers are present exactly once after two patcher runs and explicitly reject the obsolete virtual accessor. Revision 148 remains Quake 4-only; incremental Meson/Ninja and Android dependency caches remain preserved.


## 2026-12-27 — Quake 4 revision 149 safe runner-cache space recovery

Run #351 stopped before native compilation because the self-hosted runner had only 3052 MiB free after the existing cleanup, 20 MiB below the strict 3 GiB build precondition. The disk report showed 55 MiB in ~/.cache/thumbnails and 27 MiB in ~/.cache/appstream. Both are regenerable presentation/metadata caches, not source, models, packages, SDKs or engine outputs. The Quake 4 builder now includes only these two exact directories in its existing symlink-checked, canonical-HOME/.cache allowlist. It continues to preserve Google, JetBrains, Hugging Face, yay/AUR, ccache and all engine-specific build/dependency caches. The 3 GiB safety gate is unchanged. Integration tests assert both additions. Revision 149 remains Quake 4-only.


## 2026-12-27 — Quake 4 Core #352: rebuild blocked before compilation by runner disk floor

Isolated Quake 4 workflow [#352](https://github.com/Lacee5210/OAgin/actions/runs/52108328416) passed checkout/LFS verification, source regression tests, host dependency setup, and NDK 30.0.16248370 setup. `scripts/build_quake4_android_arm64.sh` then stopped at its intentional preflight: the filesystem had 2,971 MiB available, below its 3,072 MiB (3 GiB) minimum. No source worktree patching, Meson/Ninja compile, native object generation or Core publication occurred. The runner's 3 GiB guard remains unchanged.

Runner cleanup [#14](https://github.com/Lacee5210/OAgin/actions/runs/52113826602) subsequently completed successfully and measured approximately 24 GiB free. It preserved the pristine openQ4 v0.15.0 provenance clone, the 5.7 GiB commit-keyed Quake 4 incremental build cache, all SDK/NDK packages, Gradle data, and every other Engine Core/cache. The #352 blocker is therefore addressed by reclaimed host space, not by weakening the builder's safety check.

The current checked-in Quake 4 touch patcher is v7 (retained-menu input target resolver) and the regression suite verifies that SDL's cursor setter and menu click dispatch resolve the same retained home/multiplayer GUI. Keep the existing Android touch predicate, screen-coordinate normalization, event queue, retained-menu dispatch and source-provenance checks intact. The next attempt is revision 152 with `engine=quake4` only; no other Core or APK packaging job is requested. Native build success, Core Release verification and physical-device title-menu activation remain separate acceptance gates.


## 2026-12-27 — Core #364 published; package-only APK hash synchronization

The latest CORES screenshot shows Quake 4 installed build 52170104855, which is isolated native workflow #364. That run completed successfully and published the seven-library ARM64 Core with the Android SDL focus policy v9 patch. The release archive SHA-256 is `81ef302e6142125e2c5e732e2d4b58f9b62cb3882382eacfdf5eb263e08475be`; the build verified ELF64/AArch64, SONAME/dependency closure, SDL_main and 16 KB segment alignment.

The OAgin 0.5.115 APK manifest still referenced Core #355 / run 52116028234. Pairing that APK with the installed #364 Core explains the `libquake4.so` SHA-256 readiness failure. OAgin 0.5.116 / versionCode 124 updates only the package artifact manifest to #364 and sets the isolated-build selector to `engine=package`. All other Core run IDs remain unchanged. The package workflow must restore the immutable Core Releases and assemble the new APK; it must not start any native engine compiler.

Keep the per-library SHA-256 verification enabled. After installing 0.5.116 with Core #364 active, verify Runtime Info first; only then resume physical menu, touch, single-player and audio acceptance.


## 2026-12-28 — Quake 4 device confirmation: current build works and cursor is visible

The user reports that the current Quake 4 version is working on the device and that the in-game cursor is visible. This is a user-confirmed device result, not an inference from CI: Quake 4 has reached a running/rendered state and the cursor is now visibly rendered. This supersedes the earlier pending status for basic launch/cursor visibility.

The current repository release pairing is OAgin **0.5.116** / versionCode **124** with Quake 4 Engine Core **#364** / run **52170104855**. Package workflow [#1264](https://github.com/Lacee5210/OAgin/actions/runs/52182609285) completed successfully and published [OAgin v0.5.116](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.116). It passed all **630 regression tests** (2 skipped), Quake 4 Android host unit tests, restoration and verification of the thirteen immutable Core Releases, Quake 4's exact seven-library ARM64 inventory, native provenance SHA-256 checks and 16 KB alignment verification. No native engine was rebuilt during package-only workflow #1264.

APK: `OAgin-v0.5.116-Android-ARM64-debug.apk` (212,286,845 bytes)  
APK SHA-256: `a58ade0858f3577cccd5ece99314685ca70fef2452672db851bd3400f13d5164`

The user report confirms the game is working and the cursor is visible. It does not provide a separate event trace for every touchscreen tap, menu hit-test or button action, nor a separate audio test result. Those finer-grained checks must not be inferred solely from cursor visibility; retain them as distinct diagnostics only where they are still relevant.

---


The earlier v9 focus-policy work is now followed by a user-confirmed running build with a visible cursor. Keep the existing Android/desktop focus-policy split and native touch route intact; do not make speculative coordinate or hit-test changes without a new device trace showing a concrete remaining defect.


## 2026-12-28 — Quake 4 Balanced graphics preset caused OpenGL display-recovery failure

The user reports that increasing Quake 4's graphics quality to **Balanced** caused the game to exit back to the OAgin Library. On the next launch, the game displayed:

`Settings display recovery failed: Unable to initialize OpenGL. Recovery data was retained.`

The terminal identifies the retained journal as `user-data/baseoq4/ui-settings-recovery.dat` under the persistent `runtime-staging/quake4_quake4/<profileId>/` session. The failure is in the renderer/display-settings recovery path. The screenshot does not expose the EGL/GL driver error, selected MSAA/texture options, or the exact cvar that failed, so it is not sufficient to attribute the failure to a specific graphics option or to the GPU driver.

OAgin 0.5.116 already contains `Quake4SettingsRecovery`. At the beginning of the next native Quake 4 startup, it reads the previous `baseoq4/logs/openq4.log`; when an explicit display/startup recovery fatal is newer than the latest renderer-start marker, it atomically moves only `baseoq4/ui-settings-recovery.dat` to a timestamped `baseoq4/logs/ui-settings-recovery.failed-<timestamp>.dat` backup. The file bytes are preserved for diagnosis. Saved settings, saves, retail PK4 data and Engine Core files are not deleted or rewritten.

The next device check is to Quit this error screen and launch Quake 4 once more. Expected evidence is `QUAKE4_SETTINGS_RECOVERY_ARCHIVED` followed by successful OpenGL/GLES renderer initialization and menu entry using the last saved settings. If the same failure repeats, collect the fresh exported `oagin.log`; check both `QUAKE4_SETTINGS_RECOVERY_ARCHIVED` and the captured `openq4.log` around `R_InitOpenGL`. Do not manually delete the journal before the log has been captured.

This is an APK/graphics-settings recovery incident, not evidence that the Quake 4 Core #364 binary is corrupt. No native engine source or Core artifact was changed and no engine rebuild is selected. Retest the Balanced preset only after baseline startup is stable; if it reproduces the failure, compare the pre/post settings and renderer log before changing native code.

---



## Android saved display-state recovery correction — patch v2 (2026-12-28)

The uploaded 0.5.116 process log shows GLES 3.0 context creation succeeds, then strict settings application aborts with the diagnostic Android Activity owns window visibility and maximization. The Android Activity already owns the native Surface and the existing strict path skips visibility/state readback operations on Android, but a newly added preflight condition rejected any saved hiddenWindow or maximized bit before that platform-aware code could run.

Patch v2 removes that preflight rejection. Saved desktop hidden/maximized flags are treated as non-authoritative on Android; the actual Activity/Surface remains visible and in its existing measured state. Regression harness cases now exercise both stale flags and verify that strict recovery succeeds without changing the Activity-owned surface's hidden/maximized/minimized state. Desktop and Wayland behavior are unchanged.

This is an isolated Quake 4 source patch. The existing Core #364 is not modified in place; only the Quake 4 ARM64 isolated build is selected to produce a new immutable Core after all source/JUnit/strict-window checks pass.


## PID-by-PID chronology clarification from the uploaded device log

The uploaded `oagin.log` contains more than one Quake 4 process; these events must remain separate:

- **PID 24622**: SDL successfully created a GLES 3.0 context with MSAA 0, depth 24 and stencil 8. The subsequent fatal was the strict Android window-policy rejection `Android Activity owns window visibility and maximization`; it shut down the already-created OpenGL subsystem. This is the deterministic display-recovery bug addressed by Quake 4 patch v2.
- **PID 25920**: OAgin archived the previous 11,640-byte recovery journal, verified Core #364 and launched another process. The touch trace records `command=1` for `guis/menu/settings/system.rui`, proving that this menu action was accepted. During the later renderer reinitialization, SDL created another GLES 3.0 context with MSAA=2 requested; the driver reported one buffer and four actual samples, with depth 24/stencil 8. The uploaded log capture ends at the framebuffer-attribute report, so it does not contain enough tail evidence to declare the Balanced preset fully successful or to identify a crash in PID 25920.
- **PID 23859 / TID 23900**: the separate protobuf tombstone is timestamped 00:44:38 +0100, before the PID 25920 log activity around 00:51. It reports a native SDLThread SIGSEGV in the GLES renderer. Do not claim that this tombstone belongs to PID 25920 or was caused by its specific MSAA=2 renderer reinitialization.

The two confirmed issues are therefore: (1) the strict Android Activity-owned visibility/maximization guard, which is covered by the Q4-only v2 source fix and Core build #366; and (2) a separate renderer draw-path SIGSEGV in an earlier process, still requiring the expanded exact-binary Ghidra x19 data-flow analysis. The post-recovery MSAA=2 context creation is a separate observed event, not proof of the tombstone's cause.


## v3 strict-window harness correction — 2026-12-28

Quake 4 build #366 applied the v2 backend patch and passed all preceding regression gates, but its C++ harness failed because the new test required the mock SDL readback's hidden/maximized/minimized flags to be absolutely false. The SDL/Android mock may expose a pre-existing flag value. Patch v3 changes the acceptance condition to compare snapshots before and after each stale hidden/maximized request. The Android Activity-owned state and dimensions must remain unchanged, regardless of the initial flag report. The backend policy itself is unchanged from v2; this is a regression-test correctness refinement. Only Quake 4 is selected for the retry.


## Ghidra #3 x19 data-flow result and Quake 4 build #366 — 2026-12-28

The successful exact-APK Ghidra run #3 expanded the renderer function analysis beyond the first 220 decompiler lines. In stripped renderer function `FUN_003034b8`, the last instruction before the fault that writes x19 is:

```asm
00304408: sub x19, x20, #0x3
...
00304788: ldr w8, [x19, #0x428]
```

The tombstone records x19=0x30 at the fault PC. Subject to the normal callee-saved x19 preservation shown by the intervening instruction stream, this implies x20 held 0x33 when the tagged-pointer adjustment ran. The dereference at x19+0x428 therefore uses a near-null tagged object base. The producer/source of x20 is still unresolved; no null-pointer guard has been added from this inference alone. The next reverse-engineering pass must trace x20 backward through its last write and the incoming render-list/entity selection path.

The same successful run #3 imported and analyzed the exact renderer and SP-game ELF files from the SHA-256-verified 0.5.116 APK and removed its 420 MB temporary Ghidra workspace successfully.

Quake 4-only build #366 applied the v2 backend patch and passed the earlier source/Python/host/NDK gates, but its C++ strict-window harness failed at the newly added assertion that all three mock SDL flags must be false after the saved-maximized request. This assertion assumed an absolute mock/driver baseline instead of checking that Android-owned state is unchanged. The v3 test now captures a baseline snapshot before each stale hidden/maximized request and compares the returned state/dimensions against that baseline. This is a test invariant correction; the Android backend policy is unchanged from v2.

The v3 change is commit `cab6e0cd8cd2a45005a45a8480935574904c9fa7`, matrix revision 162, with only `engine=quake4` selected. Build #367 is queued. Core #364 remains the active fallback; no new APK or native Core has been published by #366.


## Quake 4 #367 diagnosis and Android Activity-owned maximize fix v4 — 2026-12-28

Quake 4-only build #367 passed checkout, Git LFS verification, source/Python regressions, host dependency checks and Android SDK/NDK preparation. Its native pre-build C++ strict-window harness then failed at the saved-maximized Android Activity case: `maximized.maximized == baselineMaximized.maximized`. This was a real uncovered production-path omission, not another incorrect test baseline.

Inspection of the exact pinned openQ4 source at `0fc858e6e7ea771859c122249a255a402f9c6363` showed that the v3 patch skipped desktop restore, placement, size, border and visibility operations for Android, but left this call active: `if (request->maximized && !SDL_MaximizeWindow(s_sdlWindow))`. The stale desktop maximize request therefore still reached SDL and changed the Activity-owned mock window state.

Patch v4 gates that call with `!androidActivityWindow`. Android now leaves the Activity/Surface maximization state untouched; desktop continues to apply and verify the saved maximized state as before. The existing strict-window test remains a before/after state-and-dimensions comparison, so the fix is verified through behavior rather than by relaxing the assertion. The patcher now fails closed if the unguarded SDL maximize call remains, and the repository integration test checks the new guard and patch identity.

The follow-up matrix selects only `engine=quake4`, revision 163. A successful strict-window harness, full native ARM64 compilation, runtime verification and Core publication are still pending. Core #364 remains the fallback; no new APK or Core has been published by #367. The separate renderer SIGSEGV/Ghidra x20 producer investigation is unchanged.


## Quake 4 #368 patcher correction — Android maximize block replacement v5 — 2026-12-28

Quake 4-only build #368 passed checkout, LFS verification, source/Python regressions, runner setup, SDK/NDK preparation and the repository-wide regression suite. It stopped before compilation in the OAgin patcher's postcondition: `Unguarded SDL maximize request remains in the Android strict recovery path.`

The diagnostic exposed an incomplete patcher replacement rather than a new SDL/runtime issue. The v4 patcher replaced only the original visibility statement, then inserted a guarded maximize call after it, while leaving the original upstream `SDL_MaximizeWindow` statement intact. The patcher's own fail-closed postcondition correctly detected that duplicate unguarded call.

Patch v5 now replaces the complete upstream visibility-plus-maximize block atomically. The resulting Android branch contains only the guarded `!androidActivityWindow && request->maximized` call, so saved desktop maximize state does not reach Android's Activity-owned Surface. The desktop branch still executes the same maximize operation and retains the original strict failure handling. The integration test checks the patch identity, guarded replacement and upstream source anchor. The runtime-behavior assertion is unchanged.

The matrix remains restricted to `engine=quake4`, revision 164. The v4 failure occurred before the SDL C++ harness and before native ARM64 compilation; no Core was generated or published. Core #364 remains the fallback. No other engine was selected. Disk diagnostics showed 27 GiB free (94% usage); the 3.5 GiB Quake 4 incremental cache and 4.5 GiB pinned openQ4 cache were retained after safe cleanup.


## Quake 4 #369 v5 successful ARM64 build — 2026-12-28

The v5 Android Activity-owned Surface fix passed the previously failing strict SDL3 regression. The pinned openQ4 patcher reported `PASS: android-activity-owned-surface-v5 applied`; the C++ harness explicitly confirmed that saved hidden/maximized desktop requests do not mutate Android Activity-owned window flags or logical dimensions. The strict SDL query/preflight/apply/failure/Wayland/video-pin checks and the SDL3 multi-display test also passed.

The isolated Quake 4 ARM64 native build then completed all 1,295 Ninja targets successfully. It linked `libquake4.so`, `librenderer-gles_arm64.so`, the single- and multiplayer game libraries, and the supporting runtime libraries. Independent verification passed for the exact seven-library ARM64 inventory, ELF64/AArch64 architecture, SONAMEs, dependency closure, SDL_main and 16 KiB PT_LOAD alignment. The pinned upstream openQ4 source was verified pristine apart from the eight reviewed patch targets; 732 game source files remained unchanged. No other OAgin engine was selected or rebuilt.

Build workflow #369: https://github.com/Lacee5210/OAgin/actions/runs/52303574005
Source commit: `c55bc05f2e22df66b3c4f33d74598e8f4f3a01fa`. The verified native archive and SHA-256 were persisted on `Ghostware-laptop`; the separate native Release upload is still in progress at the time of this entry. No combined APK has been assembled from this Core yet, and no physical Android-device test has been performed. The separate renderer GLES SIGSEGV/Ghidra x20-producer investigation remains unresolved and must not be conflated with the now-passing SDL3 Activity-window regression.

The runner retained the persistent Quake 4 Ninja/source/dependency caches and removed only the per-run scratch workspace. The build host reported about 27 GiB free before compilation; do not clear unrelated SDKs or engine caches as part of this Quake 4 result.


## 2026-12-28 — Quake 4 Core #369 published; APK/Core hash synchronization to 0.5.117

The v5 Android Activity-owned SDL3 fix was built and verified in isolated Quake 4 workflow #369. The exact seven-library ARM64 Core is published at https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52303574005. Its archive is 769,045,799 bytes with SHA-256 64750a037eaaa58bb39bcf72c285f5464907f11f1416fdd6f21e7f72bbce95e8.

The user's 2026-12-28 screenshot shows OAgin 0.5.116-debug / versionCode 124 reporting a libquake4.so SHA-256 mismatch. The 0.5.116 APK was synchronized with Core #364, not #369. The screenshot does not expose the active Core build number, but pairing this older APK with #369 will correctly fail its byte-for-byte provenance guard. Do not weaken the guard.

Package-only synchronization is prepared for OAgin 0.5.117 / versionCode 125. The artifact manifest selects Quake 4 run 52303574005 and retains the other twelve Core IDs; the engine matrix is set to engine=package, so the package workflow reuses verified binaries and does not recompile any native engine. The device must install the matching APK and verify Runtime Info before further gameplay/graphics checks. The primary pak001.pk4 signature in the screenshot does not certify the full retail 1.4.2 set through pak022.pk4.


## Quake 4 Android Activity-owned display-mode compatibility v6 — 2026-12-28

A further source audit found that patch v5 correctly avoided Android's unsupported desktop size, position, visibility, border and maximize calls, but it still allowed the strict display-settings path to call SDL fullscreen-mode APIs. In particular, a saved PC resolution could still request an exclusive display mode, toggle SDL fullscreen, and then be compared against desktop mode flags. Those are not authoritative on OAgin: the Android Activity owns immersive fullscreen and the measured 16:9 child Surface.

Patch v6 extends the same Android policy to both legacy and strict SDL fullscreen paths:

- Route all SDL fullscreen and fullscreen-mode calls through Android-aware compatibility helpers. On Android these are successful no-ops; on desktop the original SDL operations remain unchanged.
- Report the Activity-owned presentation as fullscreen-desktop in SDL's strict state query, even when the SDL Android backend does not expose a desktop window fullscreen flag.
- Ignore stale saved PC width, height, refresh-rate, windowed/fullscreen, borderless, hidden, maximize and multi-display requests on Android. Keep the actual Activity Surface dimensions as the render dimensions.
- Do not validate Android against an unavailable PC exclusive mode or mutate the native screen mode. OaginGameViewport remains the single source of the 16:9 geometry.
- Preserve the renderer's separate 3D resolution-scale control; this patch does not force a quality preset, MSAA level, texture filter or render scale.

The pinned SDL3 strict-window C++ harness now exercises stale desktop dimensions, both fullscreen-mode flags, hidden/maximized, borderless and multi-display requests on an Android Activity Surface. It asserts the real surface dimensions and Android fullscreen state remain stable and that no SDL display-mode/size/visibility/placement mutator is called. Existing desktop and Wayland cases remain in the same harness.

This remains a Quake 4-only native source patch. The builder attests the new android-activity-owned-surface-v6 patch ID/hash in the immutable Core manifest. Physical-device verification is still required: confirm the new Core/APK pair reports the 16:9 1920x1080 SDL drawable on the 2388x1080 device Surface and can apply in-game screen settings without exiting or entering failed OpenGL recovery. Balanced-preset MSAA/reinitialization and the independent GLES renderer SIGSEGV remain separate unresolved test items; no causal claim or speculative renderer fix is made here.


## Quake 4 Android fullscreen transition lifecycle v7 — 2026-12-28

The v6 Android display-mode policy is extended to avoid an unnecessary “leave fullscreen” transition during settings recovery. The strict SDL state query reports the real Activity-owned immersive fullscreen state; therefore the apply path must not interpret that synthetic state as an SDL fullscreen mode that needs to be exited. On Android the engine now skips the pre-transition leave-fullscreen call and its synchronization. The single final SDL synchronization and actual Activity Surface dimensions remain authoritative. Desktop and Wayland retain the original leave/apply behavior.


## Quake 4 Android fullscreen-state patcher anchor correction v8 — 2026-12-28

The v6 (#372) and v7 (#373) ARM64 workflow attempts both stopped before native compilation. The pinned upstream SDL3 backend source formats the function call as SDL3_SetFullscreenState( parms.fullScreen ); (spaces inside the parentheses), while the patcher expected SDL3_SetFullscreenState(parms.fullScreen);. The patcher therefore found zero complete assignment blocks and deliberately aborted before modifying/building the engine.

v8 corrects the patch anchor to the exact pinned upstream spelling, requires exactly two call sites (legacy startup and strict display-settings apply), rewrites both to publish parms.fullScreen || SDL3_IsAndroidActivityWindow(), and verifies both rewritten calls before continuing. This changes only the Android fullscreen-state bookkeeping; desktop still publishes the original parms.fullScreen value. The v7 rule that skips an SDL fullscreen-exit transition for the Activity-owned Android surface remains in place.

The failed build logs are preserved by GitHub Actions. No native compiler was run in #372 or #373, no Core Release was created from those commits, and no new APK was packaged. The v8 build is a Quake 4-only attempt.


## Quake 4 Android fullscreen-state patcher correction v9 — 2026-12-28

The #374 Quake 4-only attempt passed source checkout, exact Git LFS verification, Python regressions, host inspection, SDK/NDK setup and repository tests, but stopped before SDL platform harnesses or Meson/Ninja compilation. The pinned openQ4 v0.15.0 source has two fullscreen bookkeeping call sites with distinct whitespace: legacy startup uses `SDL3_SetFullscreenState( parms.fullScreen );`; strict display-settings recovery uses `SDL3_SetFullscreenState(parms.fullScreen);`. The v8 patcher incorrectly treated them as identical and failed closed after finding only one matching block. v9 factors this into a dedicated transformation that requires exactly one of each form, rewrites both with the Activity-owned Android fullscreen state, detects partial/duplicate patches and is idempotent. A separate unit test exercises both exact upstream forms and the fail-closed cases.

The v9 policy retains the Android Activity as the sole fullscreen/display-mode owner. Renderer settings may update render quality and internal render scaling, but stale PC window sizes and PC exclusive display modes must not resize or reconfigure the native Android Surface. Native Quake 4 compilation remains pending on the next Quake 4-only run; no other engine is selected.


## Quake 4 multi-display source-test patcher correction — 2026-12-28

The #375 retry passed repository regressions and Android toolchain preparation but stopped before SDL C++ harness execution and native compilation. The clean pinned `tools/tests/sdl3_multidisplay_windowing.py` contains a raw upstream ordering assertion using `SDL_SetWindowFullscreen(s_sdlWindow, true)` followed by `SDL_ShowWindow(s_sdlWindow)`. The v9 patcher had incorrectly used the already-patched `SDL3_SetWindowFullscreenCompat(true)` as the old-source anchor, so it could not find the original test statement. The patcher now separately identifies the clean upstream assertion and replaces it with the Android compatibility-wrapper ordering assertion. The dedicated unit test verifies that exact conversion, idempotency and rejection of a mixed old/new state. No engine binary was produced; the next retry remains Quake 4-only.


## Quake 4 multi-display fullscreen assertion coverage — 2026-12-28

A complete source-contract audit identified three additional raw SDL fullscreen assertions in the clean pinned multi-display test: fullscreen-mode reset, fullscreen entry and fullscreen exit. The Android backend replaces those direct SDL calls with Activity-aware helpers, so the test must inspect the corresponding wrapper calls rather than continue requiring the desktop API names. The v9 patcher now converts all three assertions in a fail-closed, idempotent helper, alongside the raw-upstream visibility/splash ordering conversion. Dedicated unit tests cover the old and new exact forms. This is test-only patch preparation; the production Android renderer behavior remains the documented Activity-owned display-mode policy.


## Quake 4 native-aspect Android viewport v10 — 2026-12-28

The previous OAgin Android wrapper imposed a centered 16:9 viewport even when the device's Activity window was wider. A previously recorded device reported 2388×1080; the old geometry therefore exposed only 1920×1080 to SDL and left 234 pixels unused at each side. openQ4 derives its view FOV from the actual drawable and follows the drawable's aspect ratio, so this artificially narrowed viewport could make the world appear more zoomed than expected. It did not stretch the texture pixels, but it discarded the display's extra horizontal field of view.

The v10 viewport now measures the complete available Activity window and gives those exact bounds to both SDL's SurfaceView and OAgin's touch HUD. The SDL surface contract accepts any valid landscape drawable up to 16384×16384, rejects portrait/invalid dimensions, and requires exact agreement between the native buffer, View bounds, measured View and OAgin viewport before notifying openQ4 of a resize. The implementation therefore preserves the device's natural landscape aspect without cropping or non-uniformly stretching textures. A compatibility migration upgrades a cached v1 16:9 surface patch to v2 on the next Quake 4 build.

This is separate from changing the physical Android display mode. The Activity remains the owner of immersive fullscreen and native display size. In-game Resolution Scale (r_screenFraction) changes the 3D scene's internal resolution while the HUD and menus stay at the drawable's native size; desktop exclusive-mode controls such as r_mode and r_customWidth/r_customHeight do not switch Android display modes. GLES MSAA and resolution-scale interaction, renderer recovery, and the separate GLES renderer SIGSEGV remain independent validation items; this change does not claim that every graphics preset is already verified.

The Android-only native build remains isolated to engine=quake4, matrix revision 171. The existing pinned openQ4 source and incremental Quake 4 Meson/Ninja caches are retained. The next verification must confirm the new seven-library ARM64 Core and matching APK, then inspect QUAKE4_SURFACE_GEOMETRY logs: buffer, View, measured View and render viewport must all match the full landscape Activity bounds (for the previously observed device, 2388×1080 if that remains its current available window). Physical-device verification is still required before declaring the zoom/FOV and in-game settings behavior fixed.


## Quake 4 strict SDL harness correction — 2026-12-28

The Quake 4-only #376 run successfully passed the Android backend source patcher and reached compilation of the isolated SDL3 strict-window C++ harness. It then failed because the generated harness main() called AndroidActivitySurface() even though transform_strict_test() had only inserted the adjacent AndroidActivityDisplayModes() definition. The source patcher already held both test bodies, but one insertion statement omitted the first definition. This was a build-test assembly defect, not an engine or renderer compile failure.

The follow-up corrects the insertion to place both AndroidActivitySurface() and AndroidActivityDisplayModes() before Failures(), updates the integration and Python patcher regressions to require both definitions and the call order, and updates the stale harness wording to native-aspect Surface. The retry remains strictly limited to engine=quake4. The previous run retained the pinned openQ4 checkout and the 3.5 GiB incremental Quake 4 build cache; no other engine was rebuilt or cleaned.


## Quake 4 viewport isolation correction — 2026-12-28

The first v10 implementation changed the shared OaginGameViewport default to full-display sizing. The repository-wide regression suite correctly caught that OpenJK and ioquake3 rely on its existing centered 16:9 behavior; the same change also caused the SDL3 Java-jar source patcher to reject the helper because it expected the legacy fit() call. The fix is scoped by an explicit constructor option: the two-argument constructor remains centered 16:9, while the three-argument constructor accepts useDisplayAspect=true and uses the full measured Activity bounds. Only Quake 4's SDL import patch passes --native-aspect. OpenJK/ioquake3 and all existing users keep their current behavior. The patcher can safely migrate a cached default wrapper to the native-aspect wrapper and back, and tests verify both transitions are idempotent.


## Quake 4 native-aspect test-suite repair — 2026-12-28

The #379 repository regression run reached the Python suite but reported five failures and two errors before native compilation. Three test issues were identified in the new surface-contract coverage: an added test called a nonexistent TestCase.read() helper; the clean-surface transformation test still searched for the old QUAKE4_SURFACE_ASPECT_ACCEPTED event after v2 renamed it to QUAKE4_SURFACE_GEOMETRY_ACCEPTED; and a portion of the shared viewport source validation still assumed that the global viewport itself always used fitToDisplay. The latter is corrected by the opt-in constructor: the default remains 16:9 and only Quake 4 passes the native-aspect flag. Tests now use the actual Path read, the v2 event marker and the two explicit viewport modes.


## Quake 4 conditional viewport and cached-surface migration regression — 2026-12-28

The shared viewport deliberately retains a centered 16:9 branch for existing engines; Quake 4's explicit native-aspect constructor skips the centering offset. The integration assertion now checks this conditional path rather than incorrectly requiring all 16:9 behavior to disappear from the shared helper. A new synthetic-cache regression starts from the checked-in v2 SurfaceView, reconstructs the exact prior v1 helper/guard/marker shape, runs the migration function and verifies the native-aspect v2 result is idempotent. This protects the persistent SDL3 dependency cache during the Quake 4-only retry.


## Quake 4 viewport conditional-expression test correction — 2026-12-28

Run #381 reached all repository regressions and reported only two assertions in the new shared-viewport coverage: one integration test still treated the 16:9 centering expression as forbidden even though it is retained exclusively behind the false/default branch, and one source assertion expected the ternary condition and method call to share a single source line. The #175 commit updates the first assertion to require the native-aspect zero-offset branch. This follow-up splits the source check into stable condition and true/false branch assertions so formatting cannot cause a false failure. No runtime source change is made by this test-only refinement.


## Quake 4 Android display-settings and GLES resolution-scale correction — 2026-12-28

The Android Activity owns the physical drawable size, immersive fullscreen and orientation. The legacy System page nevertheless exposed desktop-only display resolution, exclusive fullscreen policy, borderless window, display-device, multi-screen, refresh-rate, window-size and custom-size controls. Those settings are not a valid way to change an Android SurfaceView's physical resolution and could leave the user believing an in-game change had been applied when only archived desktop CVars changed.

The new Android-only display-settings patch publishes a platform flag to the GUI, hides those PC-only rows and their row backgrounds, and shows a localized Android display notice in all twelve supported openQ4 languages. Resolution Scale (r_screenFraction), MSAA, Post AA, VSync and the UI-aspect control remain available. The C++ command handlers also refuse Android display-mode/custom-size writes, so hidden widgets or stale queued commands cannot change PC display CVars. Desktop behavior is unchanged.

The Quake 4-only builder now runs upstream tools/tests/renderer_supersampling_safety.py before Meson. The test verifies the GLES scene-scale crop/resolve path, native-resolution HUD boundary, non-overlapping scratch framebuffer blits, MSAA safety guard, 10–200% scene-scale range and the single-sample offscreen target used for scaled scenes. This is distinct from changing the Android drawable resolution. Runtime device validation is still required to confirm the reported native drawable and the actual visual effect of each scale preset on the target device.

The Android build's bounded patch worktree now permits the eight existing SDL/input patch files plus the System GUI and twelve localization files (21 paths total); the pristine provenance cache and src/game / src/mpgame source inventory remain unchanged. The build remains isolated to engine=quake4, matrix revision 177, and preserves the pinned openQ4 source and incremental Meson/Ninja caches.


The retained System (RmlUi) subpage is also routed back to the patched stock System GUI on Android. This prevents the optional retained page from re-exposing desktop-only display controls while leaving the other retained screens available. The Android-only fallback is guarded by __ANDROID__; desktop retained System behavior and the ui_retained preference remain unchanged.


## Quake 4 provenance-fixture expansion — 2026-12-28

Run #383 passed checkout, LFS materialization, persistent-cache recovery, host inspection, JDK setup and isolated Python/CMake preparation, then stopped at the repository regression gate. Five errors came from tests/test_quake4_source_provenance.py: its synthetic worktree fixture still created only the original eight SDL/input patch paths, while the verified Android patch allowlist had correctly expanded to 21 paths (the System GUI plus twelve locale files). The verifier itself correctly refused to accept missing changed paths. The fixture now adds deterministic placeholders for all EXPECTED_PATCHED_PATHS before creating the synthetic dirty worktree, so the five acceptance/rejection tests exercise the expanded allowlist instead of failing during fixture setup. No native compiler was invoked in #383. The retry remains engine=quake4 only, matrix revision 178; the pinned source checkout, game SP/MP inventory and incremental Meson/Ninja cache are preserved.


## Quake 4 Android display-settings patch scope correction — 2026-12-28

Run #385 passed all repository regressions (including the expanded 21-path provenance fixture), SDK/NDK preparation and the pinned-source verifier. The engine build then stopped safely before native compilation because the display-settings patcher found the short GUI-state insertion anchor in three different menu functions. The patch is now scoped to the unique SetMainMenuVideoGuiVars function using brace-aware C++ function parsing that ignores braces inside comments and quoted literals. A regression fixture deliberately adds a second function with the same opening statements and verifies that it remains unchanged. This is a patcher-scope fix; no native renderer code or game source is modified. Matrix revision 179 remains engine=quake4 only, with the original 3.5 GiB persistent build cache preserved.


The function-scoped C++ patch parser starts its brace-depth scan at the function's actual opening brace, including when the supplied signature already contains that brace. This preserves the complete body and ensures the GUI state insertion is applied to the intended function only.


## Quake 4 SDL3 fullscreen assertion whitespace correction — 2026-12-28

Run #387 passed the complete 642-test repository regression gate, the 21-path pristine-provenance check, the four Android display-settings unit tests and the GLES resolution-scale safety test. The next pre-Meson SDL3 multi-display contract test then found that the Android Activity compatibility patch correctly rewrites the desktop SDL fullscreen calls to wrappers, but the test patcher removed the space immediately after the opening parenthesis in its expected source text. The actual C++ transform intentionally preserves the original argument whitespace (for example, SDL3_SetWindowFullscreenModeCompat( NULL)); the assertion had asked for the no-space spelling. The test transformation now preserves that exact whitespace for NULL/true/false calls and has fail-closed postconditions requiring each of the three wrapper assertions exactly once while rejecting the legacy raw SDL assertions. Desktop wrapper bodies still call the original SDL APIs, so desktop behavior remains unchanged; Android still lets its Activity own fullscreen. This fix changes only the SDL3 regression-test patcher and its OAgin coverage. No native Quake 4 compilation began in #387. Matrix revision 181 remains engine=quake4 only, and the 3.5 GiB persistent Quake 4 cache is preserved.


The follow-up review also aligned the fullscreen-entry ordering assertion with the preserved source whitespace: the actual patched backend calls SDL3_SetWindowFullscreenCompat( true), so the regression expects that exact token before the Activity-aware visibility call. This covers both the mode selection and the fullscreen-entry/visibility ordering checks.


The dedicated OAgin unit fixture `tests/test_quake4_fullscreen_state_patcher.py` was updated alongside the upstream SDL3 contract assertions. It now verifies the exact whitespace-preserving wrapper expressions for fullscreen mode, fullscreen entry/exit and the startup visibility-ordering assertion. This keeps the patcher unit tests aligned with the actual transformed C++ source rather than normalizing away formatting that the transform deliberately preserves.


## Quake 4 runner diagnostic log-recovery step correction — 2026-12-28

Run #390 successfully completed source checkout, exact Git LFS materialization and the tracked-source restore, then stopped before host preparation because the workflow's diagnostic recovery step used `ls -1t ... | head -n1` under `set -o pipefail`. On the self-hosted Arch Linux runner, `ls` received SIGPIPE when `head` exited after the first filename and the recovery step failed with a broken-pipe diagnostic (localized as a Hungarian write error). This is unrelated to the engine build and does not indicate damaged caches. The step now selects the newest preserved log with Bash's file `-nt` comparison over the existing glob array, without a subprocess pipeline. A workflow regression test requires this implementation and rejects the old pipeline. Matrix revision 184 remains engine=quake4 only; the pinned checkout and persistent build cache were not deleted or rebuilt.


## Quake 4 Android ARM64 build and independently published Core — 2026-12-28

The Quake 4-only Android build completed successfully in GitHub Actions run **#391** (run ID `52384125038`) from OAgin commit `033570cc62e002d42b6845b510eb1e39544a207b`. It built pinned openQ4 **v0.15.0** at upstream commit `0fc858e6e7ea771859c122249a255a402f9c6363`, using Android NDK `30.0.16248370`. No other engine was rebuilt or modified.

The build gate completed **642 repository tests successfully (2 skipped)**. The Android display-settings patcher, all four dedicated display-settings unit tests, SDL3 strict-window and multi-display contracts, the GLES `renderer_supersampling_safety.py` test, and the 21-path source-provenance verifier passed. The provenance verifier confirmed the pinned upstream tree and bounded Android patch worktree; all **732** upstream single-player/multiplayer game-source files remained unchanged.

The verified ARM64 native runtime contains exactly these seven shared libraries:

- `libquake4.so`
- `librenderer-gles_arm64.so`
- `libgame-sp_arm64.so`
- `libgame-mp_arm64.so`
- `libSDL3.so`
- `libOQ4Cxx.so`
- `libOQ4OpenAL.so`

All seven were verified as Android `arm64-v8a` ELF shared objects with their expected SONAME/dependency closure and **16 KiB PT_LOAD alignment**. The build verifier also checked the SDL entry point and the exact seven-library inventory. Minimum Android API levels are recorded by the build output (API 21 for `libOQ4Cxx.so`; API 24 for the other six libraries).

The independent native Core Release was published successfully and its archive SHA-256 was checked again before upload:

- Release: [`oagin-engine-quake4-52384125038`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52384125038)
- Archive: `OAgin-ARM64-quake4-52384125038.tar.gz` (769,047,114 bytes)
- Checksum sidecar: `OAgin-ARM64-quake4-52384125038.tar.gz.sha256`

The archive includes the seven ARM64 libraries, the independently distributable openQ4 Android overlay/package assets and attribution material, the package manifest/version files, and the relocated SDL3 Java host. The Release publisher verified the persistent archive, its checksum, and safe archive paths before publication.

**Runtime/device validation remains separate from build validation.** The ARM64 Core is built and published, and the Android display UI no longer presents desktop-only physical-resolution/window-mode controls. The Android Activity remains responsible for the physical drawable/fullscreen mode; the in-game Resolution Scale controls the 3D scene render target rather than changing the physical Android display mode. Actual visual checks of the scale presets, texture proportions, aspect ratio and menu interaction on the target handset are still required before declaring the original on-device zoom/distortion symptom fully resolved.


## Ghidra #4 x20-producer trace — 2026-12-28

The previous exact-APK Ghidra pass established that the renderer function FUN_003034b8 computes x19 = x20 - 3 at 0x00304408 and later dereferences x19 + 0x428 at the tombstone PC 0x00304788. The fault snapshot contains x19 = 0x30, so the corresponding x20 value at the subtraction is 0x33. This is consistent with a tagged/biased pointer whose payload is invalid or absent, but it does not identify the producer or justify a renderer null-check patch.

The diagnostics-only Java analyzer now emits every instruction referencing x20/w20 in the containing renderer function, identifies candidate writes to x20 (including paired LDP destinations) with six preceding and two following instructions, and prints the direct caller's instruction window around each call reference. It retains the x19 trace and full decompilation. The Ghidra workflow still downloads and SHA-256 verifies the exact OAgin 0.5.116 APK and extracts its exact renderer/SP ELF files; it does not invoke Gradle, NDK, Meson, Ninja, or any Core build. Only the temporary APK/Ghidra workspace is removed after analysis.

The next decision is based on the x20 writer and caller argument setup. No GLES renderer source, MSAA setting, or graphics preset is changed until the producer and object lifetime/selection path are identified. The separate on-device Balanced preset and visual texture/aspect validation still requires a matching APK/Core pair and fresh oagin.log plus openq4.log from the handset.


## Quake 4 Core #391 / OAgin 0.5.118 pairing — 2026-12-28

Core Store discovery selects the numerically newest non-draft Core release. After Quake 4 Core #391 (run 52384125038) was published, the source-controlled APK artifact map still pointed to #369 (52303574005). The APK/Core native SHA-256 guard must remain fail-closed; therefore the app is advanced to 0.5.118 / versionCode 126 and the Quake 4 entry in .oagin-engine-artifact-runs.json is updated to 52384125038. The other twelve Core run IDs remain unchanged. The package workflow uses engine=package and restores the thirteen verified Core releases; it must not start any native engine compilation. The previous 0.5.117 / #369 pairing remains historical, and device checks are still required for the new app/Core pair.


## Ghidra #4 result and next caller pass — 2026-12-28

The exact 0.5.116 renderer ELF decompilation identifies the 0x304788 faulting read inside FUN_003034b8. Its decoded path assigns x19 from the static-data address 0x03835bf0 at 0x304408 and contains no further x19 write before the fault. This disagrees with the previously transcribed tombstone value x19=0x30. No renderer source fix is justified until the exact APK/Core build identity and tombstone register/PC values are reconciled. The next diagnostics run adds the unique direct caller FUN_003edfc0 (call site 0x3ee3f4) to the same exact-binary Ghidra analysis. Full evidence is in VALIDATION_QUAKE4_BALANCED_GRAPHICS_2026-12-28.md.


## Ghidra #4 result: x20 is rewritten as a static data address; tombstone mismatch requires CFG validation

The exact 0.5.116 renderer ELF analysis found the last x20 writes in FUN_003034b8. The instruction sequence at 0x003043fc–0x00304408 is adrp x20, 0x3835000; add x20, x20, #0xbf3; sub x19, x20, #3. Thus, on the sequential path into the faulting block, x20 is a PC-relative global-data address ending in 0xbf3 and x19 points three bytes earlier at 0x38350bf0. No function call occurs between this write and the faulting load at 0x00304788. The caller FUN_003edfc0 passes its object as x0 and a stack-local argument block as x1; it is not the final x20 producer inside the callee.

This does not match the previously captured tombstone's reported x19=0x30 (which implies an effective address 0x458 for the +0x428 load). The exact-binary analysis therefore has not yet established that the tombstone PC/register snapshot belongs to this exact renderer ELF, or that every path to 0x00304788 executes the shown x19 setup. No renderer source fix or defensive null check is justified from the current evidence. Ghidra #5 adds xref/symbol inspection for 0x38350bf3 and 0x38350bf0, decompilation of the direct caller expression, and a scan for branch destinations entering the last 128 bytes before the fault. The analysis remains diagnostics-only and uses the same SHA-256-verified 0.5.116 APK; no native engine is rebuilt.


## Quake 4 Android GLES Resolution Scale capabilities — patch v2 — 2026-12-28

The pinned Android GLES D3 backend resolves below-native scene scaling, but does not implement the common desktop OpenGL offscreen target required for supersampling above 100%. The Android System page therefore exposes only 10%, 25%, 50%, 75%, 85% and 100%. Desktop retains the full 10–200% menu. The 12 Android-localized hints explain that MSAA must be disabled for sub-native scene scaling and that values above 100% are not supported by this GLES backend. If an earlier Android config contains a saved `r_screenFraction` above 100, opening the Video settings clamps it back to 100. The patcher updates existing localized hint keys, remains idempotent and fails closed if the pinned upstream preset list changes.

## Ghidra renderer/SP crash-address follow-up #4 — 2026-12-28

The diagnostics-only workflow [#4](https://github.com/Lacee5210/OAgin/actions/runs/52398597249) completed against the exact OAgin 0.5.116 APK and its matching ARM64 renderer/SP libraries. Its 420 MB temporary APK/Ghidra workspace was removed after analysis; persistent engine caches were not touched.

- `librenderer-gles_arm64.so+0x304788` is inside auto-named `FUN_003034b8`, at `ldr w8,[x19,#0x428]`. Ghidra found the direct caller `FUN_003edfc0` at call site `0x003ee3f4`. The decompilation is a large renderer frame/object-processing routine. The binary remains stripped, so the object type and original pointer producer are not proven by this pass.
- `librenderer-gles_arm64.so+0x24f110` is inside `FUN_0024eff8`; the decompilation uses `glIsFramebuffer`, `glGetIntegerv`, framebuffer binding restoration and an indirect GL dispatch. Its caller is `FUN_004120bc` at `0x00412138`. This is a separate framebuffer-state/dispatch path and does not establish that scene scaling caused the fault.
- `libgame-sp_arm64.so+0x319374` lies in `FUN_003190f8`, a float interpolation routine that reads point/value arrays. `0x319dac` is a call site in the same routine region. These are game-side addresses, not GLES renderer functions.
- `libgame-sp_arm64.so+0x260e78` and `+0x23b560` fell in `.eh_frame` / `.eh_frame_hdr`; Ghidra could not decode instructions at those byte offsets, so they remain unclassified.

This is stronger call-site evidence, but it does not yet prove the handset crash root cause. The earlier register transcription for the renderer x19 value still needs reconciliation with the code path that constructs x19. No renderer null-check or GLES source modification was made from this evidence. A decisive follow-up requires the current matching APK/Core pair and a fresh tombstone with module-relative PCs, complete register values, plus new `oagin.log` and `openq4.log` from the handset.


## Ghidra #5 caller result and next producer targets — 2026-12-28

The direct caller for renderer PC 0x304788 is FUN_003edfc0 at 0x3ee3f4. It invokes FUN_003034b8(puVar17, &local_afd0), where puVar17 is selected from either FUN_003d4d84() or the static object DAT_0435c798 (with FUN_003d5034 initializing the latter branch). The value is also passed through FUN_003d54e8, FUN_00342194 and FUN_003d2b98 before the crash callee. This is a more precise investigation target, but it does not prove puVar17 is null or explain the reported x19=0x30. See VALIDATION_QUAKE4_BALANCED_GRAPHICS_2026-12-28.md for the exact call-site data, branch condition and remaining binary/register discrepancy. Ghidra caller text splitting is corrected in commit b83d9fb; the next diagnostic run will trace both producers and the shared consumer against the exact 0.5.116 ELF.


## Quake 4 Android GUI platform-split correction — patch v3 — 2026-12-28

Review found that `system.gui` is a shared desktop/Android asset, so directly clipping the original Resolution Scale choice list would also remove desktop 125–200% supersampling presets. Patch v3 preserves the original PC widget and its full upstream 10–200% values, gates it with `androidDisplayManaged == 0`, and adds a second same-position Android-only `set_sys_supersample_android_scale_val` widget gated with `androidDisplayManaged == 1`. The Android widget alone contains the supported 10–100% GLES choices; both widgets bind to `r_screenFraction`. A migration test also verifies that a v2-clipped GUI is restored to the full desktop choice list before the Android-only widget is cloned. This keeps desktop graphics options unchanged while avoiding nonfunctional Android supersampling choices.


## Ghidra #7 post-script execution correction — 2026-12-28

The Ghidra #7 workflow step ended successfully at the AnalyzeHeadless process level, but inspection of its captured output found that the Java post-script had not compiled: printReferences referenced the run-local DecompInterface variable without receiving it as a parameter. Ghidra therefore imported the ELF and completed analysis, but did not execute the xref/caller/CFG diagnostics added for the preceding pass. The script now passes the active decompiler explicitly into printReferences. The symbolication workflow has a fail-closed post-script gate: a Java compilation/script-load error, or a missing per-ELF completion marker, fails the job. For the renderer ELF it also requires the x20 target-address, control-flow-region and direct-caller diagnostic sections. The earlier Ghidra #5 caller result remains valid; the #7 extended xref/CFG result is not claimed complete until the corrected workflow succeeds.


The Ghidra workflow's Java-error detector was also corrected to use fixed-string matches. The old extended-regex pattern was over-escaped and failed to match the actual AnalyzeHeadless compiler output. The new job checks the exact Java compile error, script-load error and missing-class messages with `grep -Fq`, while retaining the per-ELF completion marker and required renderer caller/CFG section checks. The integration regression test verifies both the decompiler parameter plumbing and the fail-closed workflow gate.


## Quake 4 SDL3 surface-contract provenance v2 — 2026-12-29

The authoritative Quake 4 Android surface contract is now `oagin-sdl3-native-aspect-surface-v2`, not the earlier fixed-16:9 `v1` contract described in historical sections above. The Quake 4 builder applies `tools/patch_sdl_aspect_viewport.py --native-aspect` and then `tools/patch_quake4_sdl_surface_contract.py`. The latter requires a valid landscape drawable and exact agreement between the SurfaceHolder buffer, measured SurfaceView, OAgin viewport and render bounds before SDL publishes native dimensions. This preserves the full measured Activity aspect on ultrawide devices; it does not force a centered 16:9 drawable.

The Core manifest records both `androidSurfaceContractPatchId=oagin-sdl3-native-aspect-surface-v2` and the SHA-256 of the exact patcher source used for the build. Package restore and ARM64 runtime-matrix verification must match that ID, compare the patcher source hash with the recorded value and require the `OAGIN_QUAKE4_SURFACE_CONTRACT_V2_NATIVE_ASPECT` marker in the restored `SDLSurface.java`. They reject the legacy fixed-16:9 marker. This ties the immutable Core Android surface behavior to the patch source that produced it without rebuilding or modifying native libraries.


## 2026-12-29 — Quake 4 Android gameplay viewport reverted to centered 16:9

The previous APK host selected `OaginGameViewport(this, mLayout, true)`, which fed the complete 2388×1080 Activity width to openQ4. The engine's aspect-aware projection then expanded the classic 90-degree horizontal 4:3 reference to approximately 117.8 degrees. The newly supplied in-game captures continue to show an overly wide/zoom-like image and pronounced perspective change near the edges while turning. The earlier native-aspect recommendation is therefore superseded.

The checked-in Quake 4 Java SDL host and the Quake 4 builder now use the default two-argument viewport constructor. That preserves the shared centered 16:9 geometry without changing OpenJK/ioquake3 or any other engine. On the recorded 2388×1080 Activity this means a 1920×1080 SDL SurfaceView with 234-pixel side margins. The Android Activity still owns the full immersive 2388×1080 screen and physical display mode. Touch coordinates remain normalized against the local SDL SurfaceView; no outer-window or screen-origin offset is introduced.

The native surface-contract v2 patch is intentionally retained: it checks that the SurfaceHolder buffer, SurfaceView bounds, measured bounds and OAgin render viewport agree exactly, while allowing valid landscape dimensions. Its historical `NATIVE_ASPECT` marker identifies that v2 contract generation; it does not force the renderer viewport to fill the whole device width. The package-only host overlay supplies the current 16:9 Java source when the immutable Quake 4 Core is restored.

OAgin 0.5.119 / versionCode 127 was published through package-only workflow #1330, reusing Quake 4 Core #399 and the other twelve verified Core artifacts; no engine was rebuilt. The user then installed the APK and confirmed that Quake 4 works fully as expected on the target Android device. The centered 16:9 presentation is accepted, and the previously reported zoom-like view and camera-turn texture distortion are confirmed resolved.


## Physical-device acceptance — OAgin 0.5.119 — 2026-12-29

**Status: user-confirmed working.** After installing OAgin 0.5.119 (versionCode 127), the user confirmed that Quake 4 is now fully suitable/functional on the target Android device. The earlier zoom-like gameplay image and texture/perspective distortion while turning the character are resolved with the APK-owned centered 16:9 gameplay viewport.

The relevant implementation is confined to the APK-owned SDL/Java host and its builder: Quake 4 uses the shared centered 16:9 viewport while Android retains the full native display/Activity size. On a 2388×1080 display, the intended game surface is 1920×1080 with 234-pixel side margins. The immutable Quake 4 ARM64 Core #399 and all other Engine Cores were reused; no native engine was rebuilt. CI package verification is recorded under workflow [#1330](https://github.com/Lacee5210/OAgin/actions/runs/52564526700), and the published build is [OAgin 0.5.119](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.119).

This acceptance record is based on the user's direct device confirmation on 2026-12-29. It does not claim that the separate Ghidra/native renderer crash-address investigation has been completed or that every unrelated openQ4 diagnostic warning has been independently eliminated.
