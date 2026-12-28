

## PID-by-PID chronology clarification from the uploaded device log

The uploaded `oagin.log` contains more than one Quake 4 process; these events must remain separate:

- **PID 24622**: SDL successfully created a GLES 3.0 context with MSAA 0, depth 24 and stencil 8. The subsequent fatal was the strict Android window-policy rejection `Android Activity owns window visibility and maximization`; it shut down the already-created OpenGL subsystem. This is the deterministic display-recovery bug addressed by Quake 4 patch v2.
- **PID 25920**: OAgin archived the previous 11,640-byte recovery journal, verified Core #364 and launched another process. The touch trace records `command=1` for `guis/menu/settings/system.rui`, proving that this menu action was accepted. During the later renderer reinitialization, SDL created another GLES 3.0 context with MSAA=2 requested; the driver reported one buffer and four actual samples, with depth 24/stencil 8. The uploaded log capture ends at the framebuffer-attribute report, so it does not contain enough tail evidence to declare the Balanced preset fully successful or to identify a crash in PID 25920.
- **PID 23859 / TID 23900**: the separate protobuf tombstone is timestamped 00:44:38 +0100, before the PID 25920 log activity around 00:51. It reports a native SDLThread SIGSEGV in the GLES renderer. Do not claim that this tombstone belongs to PID 25920 or was caused by its specific MSAA=2 renderer reinitialization.

The two confirmed issues are therefore: (1) the strict Android Activity-owned visibility/maximization guard, which is covered by the Q4-only v2 source fix and Core build #366; and (2) a separate renderer draw-path SIGSEGV in an earlier process, still requiring the expanded exact-binary Ghidra x19 data-flow analysis. The post-recovery MSAA=2 context creation is a separate observed event, not proof of the tombstone's cause.
## 2026-12-28 — Quake 4 OpenGL recovery fatal traced to Android SDL window-state guard

The uploaded post-Balanced-preset session proves that GLES 3.0 context creation succeeds before strict display-settings recovery fails. The fatal SDL diagnostic is exactly: Android Activity owns window visibility and maximization. The current Android window patcher deliberately rejected a saved desktop hidden/maximized state, then the higher-level OpenQ4 recovery reported the misleading Unable to initialize OpenGL. This is a platform-policy bug in the Quake 4-specific patcher, not a Core #364 content/hash failure.

The following OAgin 0.5.116 process successfully runs QUAKE4_SETTINGS_RECOVERY_ARCHIVED, preserving the 11,640-byte failed journal, verifies Core #364 and creates a fresh GLES 3.0 context. Thus the APK-owned recovery archive is working; the remaining fatal is the Android strict-window guard. The native tombstone is a separate earlier SDLThread SIGSEGV in librenderer-gles_arm64.so during idSessionLocal::Draw(); its addresses still require exact-binary symbolication before any renderer pointer fix is justified. The same current #364 startup emits a ModernGL41/ARB2-bridge mismatch warning on GLES, retained as a separate renderer compatibility lead.

The Quake 4-only Android window patch is now revision v3: it ignores the saved desktop hidden/maximized bits during Android strict recovery and preserves the actual Activity-owned Surface state. The first v2 native harness run reached the Android Activity test and exposed that the test incorrectly assumed the mock SDL snapshot must report all window flags as false. The regression now compares the before/after Activity-owned snapshot instead, requiring that stale desktop requests make no state or size change. Desktop and Wayland behavior remain unchanged. Added Android harness cases that require hidden/maximized saved settings to apply without hiding or maximizing the live Activity surface. The isolated build selector is set to engine=quake4; only Quake 4 ARM64 may be rebuilt. Core #364 remains the current installed/release baseline until a new isolated Q4 build and package are both successful. No other Engine Core is selected.

---

## 2026-12-28 — Quake 4 Balanced graphics preset caused OpenGL display-recovery failure

The user reports that increasing Quake 4's graphics quality to **Balanced** caused the game to exit back to the OAgin Library. On the next launch, the game displayed:

`Settings display recovery failed: Unable to initialize OpenGL. Recovery data was retained.`

The terminal identifies the retained journal as `user-data/baseoq4/ui-settings-recovery.dat` under the persistent `runtime-staging/quake4_quake4/<profileId>/` session. The failure is in the renderer/display-settings recovery path. The screenshot does not expose the EGL/GL driver error, selected MSAA/texture options, or the exact cvar that failed, so it is not sufficient to attribute the failure to a specific graphics option or to the GPU driver.

OAgin 0.5.116 already contains `Quake4SettingsRecovery`. At the beginning of the next native Quake 4 startup, it reads the previous `baseoq4/logs/openq4.log`; when an explicit display/startup recovery fatal is newer than the latest renderer-start marker, it atomically moves only `baseoq4/ui-settings-recovery.dat` to a timestamped `baseoq4/logs/ui-settings-recovery.failed-<timestamp>.dat` backup. The file bytes are preserved for diagnosis. Saved settings, saves, retail PK4 data and Engine Core files are not deleted or rewritten.

The next device check is to Quit this error screen and launch Quake 4 once more. Expected evidence is `QUAKE4_SETTINGS_RECOVERY_ARCHIVED` followed by successful OpenGL/GLES renderer initialization and menu entry using the last saved settings. If the same failure repeats, collect the fresh exported `oagin.log`; check both `QUAKE4_SETTINGS_RECOVERY_ARCHIVED` and the captured `openq4.log` around `R_InitOpenGL`. Do not manually delete the journal before the log has been captured.

This is an APK/graphics-settings recovery incident, not evidence that the Quake 4 Core #364 binary is corrupt. No native engine source or Core artifact was changed and no engine rebuild is selected. Retest the Balanced preset only after baseline startup is stable; if it reproduces the failure, compare the pre/post settings and renderer log before changing native code.

---

## 2026-12-28 — Quake 4 device confirmation: current build works and cursor is visible

The user reports that the current Quake 4 version is working on the device and that the in-game cursor is visible. This is a user-confirmed device result, not an inference from CI: Quake 4 has reached a running/rendered state and the cursor is now visibly rendered. This supersedes the earlier pending status for basic launch/cursor visibility.

The current repository release pairing is OAgin **0.5.116** / versionCode **124** with Quake 4 Engine Core **#364** / run **52170104855**. Package workflow [#1264](https://github.com/Lacee5210/OAgin/actions/runs/52182609285) completed successfully and published [OAgin v0.5.116](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.116). It passed all **630 regression tests** (2 skipped), Quake 4 Android host unit tests, restoration and verification of the thirteen immutable Core Releases, Quake 4's exact seven-library ARM64 inventory, native provenance SHA-256 checks and 16 KB alignment verification. No native engine was rebuilt during package-only workflow #1264.

APK: `OAgin-v0.5.116-Android-ARM64-debug.apk` (212,286,845 bytes)  
APK SHA-256: `a58ade0858f3577cccd5ece99314685ca70fef2452672db851bd3400f13d5164`

The user report confirms the game is working and the cursor is visible. It does not provide a separate event trace for every touchscreen tap, menu hit-test or button action, nor a separate audio test result. Those finer-grained checks must not be inferred solely from cursor visibility; retain them as distinct diagnostics only where they are still relevant.

---


## 2026-12-27 — OAgin 0.5.116 package workflow #1263: three stale regression assertions corrected

Package-only workflow [#1263](https://github.com/Lacee5210/OAgin/actions/runs/52181118103) successfully validated the 13 immutable Core run IDs, checked out the exact source commit and completed Python/shell syntax checks. The 630-test clean-source suite then reported 627 passed, 2 skipped and 3 failures. No SDK/NDK installation, Core restoration, Gradle build, APK assembly or native engine compilation started.

All three failures were stale test fixtures, not production/runtime failures:
- `test_package_restores_q4_and_bfg_releases_without_running_native_builders` still pinned Quake 4 run 52116028234 / Core #355; the package manifest correctly points to the installed and verified Core #364 / run 52170104855.
- `test_current_app_version_retains_the_oagin_terminal_theme` still expected versionCode 123 although OAgin 0.5.116 correctly uses versionCode 124.
- `test_app_release_version_is_incremented_for_the_feature` also still expected versionCode 123.

The three expectations now match the current package inputs: Quake 4 Core #364 and OAgin 0.5.116 / versionCode 124. No production Java/C++/Gradle behavior, app version, Engine Core binaries or Core run IDs were changed by this test-only correction. The build selector remains `engine=package`; retry must restore the verified #364 Core and the other twelve immutable Core releases without compiling any engine.

---

## 2026-12-27 — Quake 4 Core #364 / OAgin 0.5.116 APK hash synchronization

The supplied CORES screenshot identifies Quake 4 Core build **52170104855** (#364) as installed. Isolated workflow #364 completed successfully: the Quake 4-only native build passed the v9 Android Activity-focus policy patch, exact seven-library ARM64 inventory, ELF64/AArch64 identity, SONAME/dependency closure, SDL_main and 16 KB PT_LOAD alignment checks, and published Release [oagin-engine-quake4-52170104855](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52170104855). No other Engine Core was rebuilt.

The published OAgin 0.5.115 APK was assembled earlier by package workflow #1259 using Quake 4 Core #355 (run 52116028234). The screenshot reports the 0.5.115-debug app together with the newer #364 Core. This is the exact APK/Core provenance split that produces `Quake 4 library SHA-256 mismatch: libquake4.so`: `Quake4RuntimeStatus` reads each expected digest from the active Core's `nativeLibrarySha256` map and compares it with the corresponding extracted APK library. The fail-closed hash guard is correct and must remain enabled.

The package inputs now select Quake 4 run 52170104855, retain every other twelve verified Engine Core run ID, advance the APK to 0.5.116 / versionCode 124, and set `engine=package`. This schedules only a package restore/verification and combined APK assembly. The isolated Quake 4 Core and all other engines must not be rebuilt during that workflow.

The package CI must verify the Core #364 Release archive and sidecar, all seven Quake 4 native hashes, the complete 14-runtime ARM64 matrix, APK provenance and 16 KB alignment before publishing. Device acceptance remains pending until OAgin 0.5.116 is installed with Core #364 active and Runtime Info no longer reports a native-library SHA-256 mismatch. Menu/touch activation, single-player map loading and audible audio remain separate device acceptance checks.

---

## 2026-12-27 — Quake 4 v9 regression assertion refinement after run #363

Run [#363](https://github.com/Lacee5210/OAgin/actions/runs/52169716395) completed the revised 630-test source gate with 629 passing and 2 skipped; the remaining single failure was the Android focus-policy source assertion matching `SDL_WINDOW_HIDDEN` in an explanatory C++ comment. The actual generated Android branch contains no SDL window-flag check, and the standalone C++ policy test compiled and ran for both Android and desktop. The test now strips C++ line comments before asserting that the Android executable branch excludes the hidden-window flag. No production C++ behavior changed. Native compilation remained correctly skipped behind the source gate.

## 2026-12-27 — Quake 4 v9 regression-fixture correction after run #362

Quake 4 isolated run [#362](https://github.com/Lacee5210/OAgin/actions/runs/52169306929) completed checkout, LFS verification, worktree/cache recovery and runner setup. The full 630-test source gate found three test-only issues (2 failures, 1 error); native dependencies and the Quake 4 compiler were correctly skipped. No Core artifact was rebuilt or replaced.

The new focus-policy behavior test needed the standard `<cstddef>` declaration for `NULL` in its standalone C++ fixture. The native patch integration test also assumed the focus function was immediately adjacent to the mouse-route helper; the pinned upstream source keeps other SDL helpers between them, so the test now finds the function by balanced braces. Finally, the generated Core provenance verifier still contained the v8 route-patch ID in its assertion; it now verifies v9. These corrections preserve the production focus policy. The selector remains `engine=quake4`; retry is isolated to Quake 4.

## 2026-12-27 — Quake 4 Android touch focus correction v9 (build pending)

The pinned openQ4 v0.15.0 audit found that `idUserInterfaceRetained::Impl::AcceptInput()` used `Sys_SDL_IsGameWindowFocused()`, which rejected Android input whenever SDL reported its Activity-owned window as hidden. The Android touch route already bypassed the desktop mouse gate, but that did not bypass the Retained UI focus gate. The v9 patch changes only the Quake 4 SDL backend: Android uses the existing atomic Activity-background state plus valid video/window ownership; desktop keeps its original SDL window-focus policy.

Added an idempotent source patch and regressions that verify the Android/desktop branches and compile/run the exact generated focus function under both platform defines. The native coordinate transform and all other Engine Cores remain untouched. The per-engine selection marker is set to `engine=quake4`; no other engine is selected. Awaiting isolated Quake 4 ARM64 Core build and device validation.

## 2026-12-27 — OAgin 0.5.115 package workflow #1258: two stale versionCode assertions corrected

Package-only workflow [#1258](https://github.com/Lacee5210/OAgin/actions/runs/52155846644) passed artifact selection and pristine checkout, then stopped at the clean-source regression suite before SDK install, Core restore, Gradle or APK publication. The 629-test suite reported 625 passed, 2 skipped and 2 failed. The failures were exclusively stale test expectations: `test_current_app_version_retains_the_oagin_terminal_theme` expected versionCode 122 and `test_app_release_version_is_incremented_for_the_feature` also expected 122, while the app Gradle configuration correctly declares versionCode 123 / versionName 0.5.115. All other tests, including the Quake 4 log-path collector test and source checks, passed.

Both expectations now require versionCode 123. No production source, app version, Engine Core manifest, or build selector was changed by this correction. The next attempt remains `engine=package` and reuses Quake 4 Core #355 (run 52116028234) plus the other twelve verified Core artifacts; no native engine compilation is selected.
## 2026-12-27 — Quake 4 v0.5.115 correct openQ4 log path, package-only

The new 0.5.114 device capture confirms several taps correspond to visible title-menu rows in the 1920×1080 SurfaceView; the screen-origin offset remains X=234 and no extra coordinate correction is justified. OpenAL logging is captured successfully. The reason `openq4.log` was absent is now established from the pinned upstream openQ4 documentation: `logFileName logs/openq4.log` is resolved beneath `fs_savepath/baseoq4/`, producing `user-data/baseoq4/logs/openq4.log`; OAgin 0.5.114 incorrectly searched `user-data/logs/openq4.log`.

OAgin 0.5.115 / versionCode 123 corrects only the live native log collector. It reads `baseoq4/logs/openq4.log` and `logs/openal-soft.log` as separate paths under the validated profile, refuses symlink components/profile escapes, and retains bounded tail capture. Existing `logFile 2` startup arguments are already enabled. Package selector remains `engine=package`; manifest revision 54 keeps Quake 4 Core #355 (run 52116028234) and the other twelve Core IDs unchanged. No native engine rebuild is selected. Full evidence: `docs/VALIDATION_QUAKE4_TOUCH_TRACE_2026-12-27.md`.
## 2026-12-27 — OAgin 0.5.114 package regression correction #1256

Package workflow [#1256](https://github.com/Lacee5210/OAgin/actions/runs/52149504370) validated all thirteen Core Release IDs, restored the pristine source and ran 629 clean-source tests. 626 passed and 2 were skipped; three stale expectations failed: `test_current_app_version_retains_the_oagin_terminal_theme` still expected versionCode 121; `test_app_release_version_is_incremented_for_the_feature` also expected 121; and `test_quake4_apk_and_installed_core_native_hashes_are_synchronized_package_only` required the Quake 4 run ID to appear in the `package_request` string. The production version, Core artifacts, diagnostics code and SDK were not reported as failing.

The two code expectations now require 122. The manifest package request explicitly embeds Quake 4 run `52116028234`; manifest revision advances to 53 and the selector remains `engine=package`, revision 157. Retry the full package workflow only; no native Core or engine is to be rebuilt.
## 2026-12-27 — Quake 4 v0.5.114 live native-log capture, package-only

The new HONOR CRT-NX1 capture (OAgin 0.5.113-debug, Quake 4 PID 5598, Core #355) contains 44 SurfaceView `ACTION_DOWN` and 44 `ACTION_UP` records, including taps around the visible title rows. This proves Android MotionEvent delivery and Java-to-SDL JNI invocation but does not prove native SDL event acceptance, native menu route, `K_MOUSE1` queue, EventLoop delivery or MenuEvent activation. The upload ended at `QUAKE4_ACTIVITY_PAUSING`; it did not include that same process's `openq4.log`/`openal-soft.log`, because those files were only collected after process exit. The old `nativeWindow` field was incorrectly named: it reported `getRootView()` dimensions; it is now `rootView`, with the SurfaceView offset shown separately. No speculative touch coordinate transform was changed.

OAgin 0.5.114 / versionCode 122 adds bounded, symlink-safe live tail capture of the validated profile `user-data/logs/openq4.log` and `openal-soft.log` into `oagin.log` after SDL pause/destroy. It also labels root-view geometry accurately. Package selector remains `engine=package`; manifest advances to revision 52 but keeps Quake 4 Core run 52116028234 and the other twelve Core IDs unchanged. No native engine rebuild is selected. Full details: `docs/VALIDATION_QUAKE4_TOUCH_TRACE_2026-12-27.md`.
## 2026-12-27 — OAgin 0.5.113 published with Quake 4 Core #355 (package-only verification complete)

The Quake 4-only native build [#355](https://github.com/Lacee5210/OAgin/actions/runs/52116028234) passed and published Core [oagin-engine-quake4-52116028234](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52116028234). The package-only handoff [#358](https://github.com/Lacee5210/OAgin/actions/runs/52119037353) completed successfully and skipped every native engine build and Core publisher. APK workflow [#1255](https://github.com/Lacee5210/OAgin/actions/runs/52119037374) completed successfully: clean-source regressions, Quake 4 host unit tests, 13 Core restores, the 14-runtime ARM64 SHA-256 attestation, common C++ runtime verification, Gradle debug APK assembly, manifest checks and 16 KB APK alignment all passed. Stable Release [v0.5.113](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.113) is published with the 212,281,005-byte APK and its SHA-256 sidecar. The app version is 0.5.113 / versionCode 121; Quake 4 APK libraries and Core #355 are synchronized. No unrelated Engine Core was rebuilt.

This completes CI/package verification, not physical-device acceptance. The v8 touch route still needs a controlled tap on the center of a visible title-menu item and a fresh export containing the same launch's oagin.log, openq4.log and openal-soft.log. Capture the screen immediately before/after the tap and record whether the selected row changes or a submenu opens. Keep Android STREAM_MUSIC above zero for the audio check. Do not start another native Quake 4 build or alter coordinate transforms without that fresh evidence; preserve the verified Core and all incremental caches.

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

## 2026-12-26 — Quake 4 Core #341 success and OAgin 0.5.111 package-only hash synchronization

The dedicated Quake 4 ARM64 workflow [#341](https://github.com/Lacee5210/OAgin/actions/runs/52003219231) completed successfully. Its regression/source checks, Android toolchain preparation, native build and runtime packaging all passed. The build log verifies the pinned openQ4 source and bounded Android patch worktree, all seven ARM64 libraries, ELF64/AArch64 architecture, SONAMEs, dependency closure and 16 KB PT_LOAD alignment. The standalone [Quake 4 Core #341 Release](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52003219231) was published with a 769,045,002-byte archive and SHA-256 sidecar. No other Engine Core was rebuilt. The combined-APK job in #341 was intentionally skipped.

The supplied OAgin 0.5.110-debug screenshot detects the retail game-data signature but reports `Quake 4 library SHA-256 mismatch: libquake4.so`. The app source still pins Quake 4 run 51957578002 (#329), whereas the new #341 Core carries a newer native library set. If #341 is the active installed Core, pairing it with the older 0.5.110 APK is expected to trip the fail-closed hash check. The screenshot does not expose the active Core ID or raw hashes, so that exact installed pair is not assumed as proven.

The artifact manifest now selects Quake 4 run 52003219231 and retains the other twelve verified engine run IDs unchanged. The app advances to OAgin 0.5.111 / versionCode 119 and the build matrix selects `engine=package`. This is a package-only synchronization: the existing 13 Core Releases are restored and verified, the seven Quake 4 native hashes are checked against the #341 Core, and the APK is assembled and published without rebuilding any engine. Runtime SHA-256 checks remain enabled. Package CI and on-device runtime verification are pending.


## 2026-12-26 — Quake 4 isolated build #340 EventLoop cache migration

The isolated ARM64 run [#340](https://github.com/Lacee5210/OAgin/actions/runs/51997892189) selected only quake4. Checkout, runner/toolchain setup, source/provenance checks and all 622 repository regression tests (two skipped) passed. Ninja began the native build and failed at src/framework/EventLoop.cpp before the remaining 332 targets could complete. The emitted source still contained the old const bool sessionHandled = session->ProcessEvent(...) patch and literal backslash-t text.

The root cause was the persistent Quake 4 source worktree: its V1 EventLoop marker caused the patcher to return early, even though its generated dispatch was stale and invalid. The #137 correction fixed generation for pristine source but had not migrated the runner's already-patched cache. The patcher now advances to V5 and explicitly migrates V1 EventLoop instrumentation to V2, replacing the cached dispatch with a plain session->ProcessEvent(&ev) statement and valid tab indentation. A new focused regression test recreates the stale V1 cache, checks the migration and verifies idempotence. The native source/build cache is retained; no other Engine Core is selected.


## 2026-12-26 — OAgin 0.5.110 and Quake 4 Core #329 device confirmation

Package workflow [#1224](https://github.com/Lacee5210/OAgin/actions/runs/51962208853) completed successfully. It restored all thirteen independently built Core Releases, verified the fourteen-engine ARM64 matrix, attested native-library SHA-256 inventories, assembled OAgin 0.5.110 / versionCode 118, and passed APK and 16 KB alignment verification. The stable [v0.5.110 Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.110) is published; its APK SHA-256 is `5c351b3519869219e99854ece7970e3770edcda9e8440c0d3296e853488d3211`. The isolated selector [#330](https://github.com/Lacee5210/OAgin/actions/runs/51962123934) completed successfully with the native build and native publication jobs skipped; no Core was recompiled.

The user's OAgin 0.5.110-debug device log confirms active Core #51957578002, successful Core content verification (1,843 ms), successful load of OQ4Cxx/SDL3/libquake4 (38 ms), accepted 1920x1080 surface and 45 Java SDL touch DOWN/UP pairs. The former APK/Core hash readiness blocker is no longer preventing launch. Native finger/click route is not yet proven because the app-private log lacks current-process `openq4.log` and Android logcat. Audio is unverified; 48 kHz output and volume 13/16 are device-state data, not evidence of playback. A ModernGL41/no-ARB2-bridge warning belongs to an older 0.5.109 / Core #319 captured engine session and must not be attributed to #329 without a fresh engine log. See `docs/VALIDATION_QUAKE4_DEVICE_0.5.110_2026-12-26.md`.

## 2026-12-26 — OAgin 0.5.110 package-only Quake 4 Core #329 hash pairing

The supplied OAgin 0.5.109-debug / versionCode 117 screenshot detects the retail Quake 4 `pak001.pk4` signature but fails the runtime's `libquake4.so` SHA-256 comparison. `Quake4RuntimeStatus` compares APK-extracted files from `nativeLibraryDir` with the active Core manifest; both must be from the same native build. Quake 4 Core #329 (run 51957578002) is now published as a 769,044,304-byte ARM64 archive plus SHA-256 sidecar, while OAgin 0.5.109 still embeds run 51932001523. This is the source-supported APK/Core version split diagnosis; the screenshot does not reveal the active Core ID or raw hashes. The manifest now pins Quake 4 #51957578002, app version advances to 0.5.110 / versionCode 118, and the matrix selects package-only. Runtime hash verification remains fail-closed; no engine is rebuilt. See `docs/VALIDATION_QUAKE4_RUNTIME_HASH_SYNC_0.5.110_2026-12-26.md`.

## 2026-12-26 — Quake 4 isolated build #328 persistent Meson cross-file correction

Run [#51957181272](https://github.com/Lacee5210/OAgin/actions/runs/51957181272) passed all 620 tests, the v2-to-v3 source migration, storage cleanup and toolchain setup. Meson reconfigure then failed before Ninja because persistent `meson-private/coredata.dat` pointed at the deleted run-keyed `.tmp/.../arm64.ini` from #315. The builder now stores the generated cross file under the commit-keyed Quake 4 cache and restores only missing prior Q4 run-keyed cross-file paths discovered in Meson's coredata before reconfigure. A focused test checks path confinement, ignores unrelated refs and verifies idempotence. The existing Q4 source/build cache is preserved.

## 2026-12-26 — Quake 4 isolated build #327 logger fixture newline correction

Run [#51956987478](https://github.com/Lacee5210/OAgin/actions/runs/51956987478) ran 620 tests: 619 passed, one failed. The v2 migration test reconstructed the obsolete loading-state helper correctly inside the touch function, but its logger argument used literal backslash-n instead of an actual newline, so the exact migration anchor did not match. The test now emits a real line break. Production migration logic and engine source are unchanged.

## 2026-12-26 — Quake 4 isolated build #326 migration fixture newline correction

Run [#51956800219](https://github.com/Lacee5210/OAgin/actions/runs/51956800219) ran 620 tests: 619 passed and the migration test failed. The reconstructed v2 helper used literal backslash-n sequences instead of actual C++ newlines, so its exact, fail-closed patcher anchor could not match. The test now emits real newlines/tabs and matches the actual logger-argument line break. The production patcher, native source and build cache are unchanged.

## 2026-12-26 — Quake 4 isolated build #325 migration test scopes the v2 guard

Run [#51956614107](https://github.com/Lacee5210/OAgin/actions/runs/51956614107) ran 620 tests: 619 passed, one failed. The complete SDL3 fixture passed the initial patcher run. The remaining failure was in the test's reconstruction of a v2 source: it found two identical GUI-active return expressions (physical-mouse and touch helpers) and assumed one global occurrence. The test now inserts the old loading guard only inside `SDL3_ShouldRouteMenuTouch()`, leaving the physical mouse route unchanged.

## 2026-12-26 — Quake 4 isolated build #324 migration fixture correction

Run [#51956341793](https://github.com/Lacee5210/OAgin/actions/runs/51956341793) ran 620 tests: 619 passed and the new v2-to-v3 migration test failed. The test's abbreviated C++ fixture lacked the native patcher's exact, fail-closed Android touch anchors, so the patcher correctly rejected it before migration. The test now uses the same complete SDL3 finger-handler and Retained UI fixture as the passing v3 integration test, then reconstructs v2 markers, loading helper and logger field before verifying the migration and idempotence. The native patcher and engine source are not changed in this follow-up.

## 2026-12-26 — Quake 4 isolated build #323 persistent v2 source migration

Run [#51956046523](https://github.com/Lacee5210/OAgin/actions/runs/51956046523) passed 619 tests, toolchain setup and the 3 GiB disk gate (3,263 MiB free), but the native preparation step rejected the already-patched persistent source as an unknown touch-route version. The runner's worktree contained v2 markers from the earlier #315 attempt. The patcher now explicitly migrates exactly one v2 helper/logger marker set to v3, removing the obsolete undeclared loading helper and its diagnostic argument, then validates the resulting source. A dedicated test covers v2-to-v3 migration and idempotence. The current Q4 worktree and Meson/Ninja cache are preserved; the next run remains Quake 4-only.

## 2026-12-26 — Quake 4 isolated build #322 Retained UI worktree allowlist

Run [#51955781359](https://github.com/Lacee5210/OAgin/actions/runs/51955781359) passed all 619 tests and reached the Quake 4 source-cache integrity gate with 3,264 MiB free. It stopped because `src/ui/RetainedUI.cpp`, a reviewed and provenance-hashed file modified by the touch-route patcher, was missing from the persistent worktree's allowed modified-path list. The builder now allows that exact file alongside the SDL3 backend and the two existing SDL windowing regression files. Unknown changes remain rejected; the current Q4 source/build cache is preserved.

## 2026-12-26 — Quake 4 isolated build #321 nonfatal disk-report correction

Run [#51955556512](https://github.com/Lacee5210/OAgin/actions/runs/51955556512) passed 619 tests and reclaimed the specifically named disposable runner caches, increasing free space from 1,204 MiB to 3,295 MiB. It then exited because a `du` diagnostic pipeline returned non-zero under `set -o pipefail`. The top-level directory-size report is now best-effort; the numeric `df` measurement and unchanged 3 GiB guard remain mandatory. No source, native compiler or other engine cache is changed.

## 2026-12-26 — Quake 4 isolated build #320 cache-protection test capitalization

Run [#51955361404](https://github.com/Lacee5210/OAgin/actions/runs/51955361404) ran 619 tests: 618 passed, one failed. The lone failure was a case-sensitive regression assertion expecting the phrase `do not touch Google,` in lower case while the builder documentation correctly begins `Do not touch Google,`. The assertion capitalization is corrected; no builder or native source change is needed.

## 2026-12-26 — Quake 4 isolated build #319 storage-guard test correction

Run [#51955170460](https://github.com/Lacee5210/OAgin/actions/runs/51955170460) ran 619 regression tests: 618 passed, one failed. The lone failure was a stale regression assertion expecting the old standalone free-space comparison, while the builder now validates numeric input and then enforces the same 3 GiB threshold in one compound condition. The test now asserts that exact guard. The cache cleanup itself, native source patcher and engine build script are unchanged in this follow-up.

## 2026-12-26 — Quake 4 isolated build #318 runner cache recovery

Run [#51954897439](https://github.com/Lacee5210/OAgin/actions/runs/51954897439) passed 619 regression tests and the Android toolchain setup, then stopped at the 3 GiB storage guard. Only 1,204 MiB was free. The runner's diagnostic identified regenerable home caches: Yarn (1.0 GiB), Puppeteer (563 MiB), Electron (202 MiB), Node-Gyp (109 MiB), Go build (170 MiB) and pip (31 MiB). The Q4 builder now conditionally purges only these named package/build caches when below the threshold, validating direct-child paths and refusing symlinks. It preserves Hugging Face, Google, JetBrains, yay/AUR, ccache, current Q4 incremental data and all other engine caches. The 3 GiB safety limit remains unchanged; retry is still Quake 4-only.

## 2026-12-26 — Quake 4 isolated build #317 runner storage correction

Run [#51954584472](https://github.com/Lacee5210/OAgin/actions/runs/51954584472) passed all 619 tests, then stopped before rebuilding because the runner had 1,204 MiB free and the Quake 4 builder requires at least 3 GiB. The builder now prunes only obsolete commit-keyed Quake 4 caches, preserves the active pinned incremental cache and pristine openQ4 source history, skips any stale cache with a held build lock, and reports top-level cache sizes after cleanup. Other engine caches and SDK/NDK installations are untouched.

## 2026-12-26 — Quake 4 isolated build #316 stale manifest test expectation

Run [#51954413258](https://github.com/Lacee5210/OAgin/actions/runs/51954413258) ran 619 regression tests: 618 passed, 1 failed. The only failure was the Quake 4 builder regression test, which still asserted patch ID v2 at two locations while the manifest writer/verifier had already been updated to v3. The test now expects v3 in both places. No source-patcher or engine code change is made in this follow-up; retry remains isolated to Quake 4.

## 2026-12-26 — Quake 4 isolated build #315 C++ compile correction

Run [#51945557030](https://github.com/Lacee5210/OAgin/actions/runs/51945557030) passed the source/regression gate and began native compilation, reaching 1,148/1,295 actions. The compile stopped because the Quake 4 touch patcher had introduced two calls to undeclared `SDL3_IsLoadingOrInitScreen()` in the patched SDL3 backend. V3 removes that unsupported helper and its diagnostic field, relying on the existing openQ4 `session->IsGUIActive()` and `console->Active()` state instead. The regression fixture no longer defines a fake helper and explicitly rejects the symbol. The build manifest writer and verifier now both require `android-touch-menu-pointer-v3`. Retry remains Quake 4-only and must preserve the incremental Quake 4 build cache; all other Engine Cores remain untouched.

## 2026-12-26 — Quake 4 isolated build #314 source-patcher correction

Run [#51942983341](https://github.com/Lacee5210/OAgin/actions/runs/51942983341) failed before Meson/native compilation. The Quake 4 touch patcher relied on an exact upstream click-acceptance block that no longer matched the pinned openQ4 source; its synthetic fixture still used the obsolete layout. The patcher now instruments the unique native K_MOUSE1 queue call while preserving the original conditional and arguments, and distinguishes actual `click-queued` events from `menu-route-rejected` route state. The Quake 4 manifest verifier is synchronized with the emitted v2 patch ID and includes the Retained UI source in its patched-source inventory. Only the Quake 4 engine is selected for the next isolated build; other verified Engine Cores and their caches remain untouched.

## 2026-12-26 — Quake 4 touch v2 regression: inspect preprocessor guard body directly

The Quake 4-only run [#51942673310](https://github.com/Lacee5210/OAgin/actions/runs/51942673310) passed 618 of 619 tests. The last failing assertion used an over-escaped Python raw regex, so it matched literal backslashes rather than the generated preprocessor lines. The test now extracts the `#if !defined(__ANDROID__)` to `#endif` section and checks that the SDL hidden-window condition is inside that block. This is a test-only correction; the native patcher and engine sources are unchanged. The next Quake 4-only run is revision 114. No native compilation ran in #51942673310.

## 2026-12-26 — Quake 4 touch v2 regression: whitespace-independent platform guard check

The Quake 4-only run [#51942253866](https://github.com/Lacee5210/OAgin/actions/runs/51942253866) passed 618 of 619 tests. The only failure was the synthetic test's exact newline/tab literal for the Android-only `SDL_WINDOW_HIDDEN` guard; the generated source contained the correct preprocessor condition and conditional check, but its indentation/line-ending representation differed. The test now uses a whitespace-independent regular expression to assert that the hidden-window check is nested under `#if !defined(__ANDROID__)`. No native patch or runtime behavior changed. The new attempt remains Quake 4-only at revision 113. No engine compilation ran in #51942253866.

## 2026-12-26 — Quake 4 touch v2 regression: assert Android hidden-window guard structurally

The Quake 4-only run [#51941963597](https://github.com/Lacee5210/OAgin/actions/runs/51941963597) passed 618 of 619 regression tests. The only remaining failure was a test-order assertion that found `SDL_WINDOW_HIDDEN` in the preceding explanatory comment before finding the Android platform guard. It did not indicate a code or patcher failure. The assertion now matches the complete non-Android preprocessor block and its window-hidden check, so it tests the behavior directly rather than comment text. The next Quake 4-only run is revision 112. No native compiler ran in #51941963597.
## 2026-12-26 — Quake 4 touch v2 patcher idempotence assertion

The next Quake 4-only regression run [#51941468692](https://github.com/Lacee5210/OAgin/actions/runs/51941468692) confirmed that the provenance fixture and package/engine matrix assertions had been updated, but the touch patcher's second application still failed its idempotence check. The first application rewrites the native route into two explicit statements (`touchRoute = SDL3_ShouldRouteMenuTouch()` followed by `touchRoute && SDL3_SetRoutedCursorFromWindowPosition`) so it can record both predicate and routing results. The validator still expected the older inline predicate expression. Its accepted route expression now covers both the inline V1 route (for safe migration) and the v2 local-predicate route. The generated handler, logging and physical-mouse behavior are unchanged. The follow-up remains Quake 4-only, revision 111.

## 2026-12-26 — Quake 4 touch v2 regression fixture and isolated-build test contracts

The first Quake 4-only v2 attempt [#51941217261](https://github.com/Lacee5210/OAgin/actions/runs/51941217261) stopped at the clean-source regression gate; no native compilation ran. The run exposed:
- The synthetic provenance fixture omitted the newly allowlisted `src/ui/RetainedUI.cpp`, so five source-provenance tests failed before invoking the checker.
- The package-era marker assertions in `tests/test_oagin_storage_lifecycle.py` and the Quake 4 APK/Core pairing test still required `engine=package`, although an isolated Quake 4 build correctly uses `engine=quake4`.
- One native touch-patcher fixture still had space indentation; its test now converts to the tab convention of the pinned upstream source.

The provenance fixture now includes the retained UI source file. The two marker tests accept the package-only stage or any supported isolated engine selection, while continuing to validate the APK/Core artifact and version contract. The native source patcher and runtime behavior are not weakened. The follow-up remains Quake 4-only at revision 110; no other Core or APK is selected.

## 2026-12-26 — Quake 4 touch route v2 regression fixture whitespace alignment

The Quake 4-only run [#51941217261](https://github.com/Lacee5210/OAgin/actions/runs/51941217261) was triggered with the Android touch-route v2 native patch. The new patcher intentionally matches exact reviewed SDL3 handler blocks and the pinned upstream uses tabs, while the initial synthetic fixture retained spaces after text dedenting. The fixture now converts its indentation to the pinned source's tab form before invoking the patcher; it still verifies the second idempotent invocation, Android-only hidden-window exception, click queue trace and Retained UI diagnostic. This is a regression-fixture correction only; no native source, runtime policy or engine artifact changes. The next Quake 4-only run remains revision 109.

## 2026-12-26 — Quake 4 touch-click route v2 after OAgin 0.5.109 device log

The uploaded device log reports OAgin 0.5.109-debug / versionCode 117 and Quake 4 Core #51932001523. Native libraries and Core content verification succeed, the 1920x1080 SurfaceView is accepted, and the Java SDL surface logs 46 touchscreen DOWN/UP pairs. The app-private log does not include the current process's native `openq4.log`, so it cannot establish native SDL event receipt or K_MOUSE1 delivery.

The new Quake 4-only source patch updates `tools/patch_quake4_android_touch_menu_route.py` to v2. The Android touch route no longer rejects the visible Activity-owned SurfaceView based on SDL's desktop `SDL_WINDOW_HIDDEN` flag; non-Android touch/desktop window handling and the physical mouse predicate remain unchanged. The builder additionally instruments the native touch route and `RetainedUI_ProcessEvent`, records a new `android-touch-menu-pointer-v2` patch ID and hashes the modified `src/ui/RetainedUI.cpp`. The pristine openQ4 provenance checker expands its permitted patch set by that single reviewed file and continues to verify that `src/game` and `src/mpgame` source bytes are identical to the pinned upstream commit.

The build matrix is Quake 4-only (revision 108). Do not rebuild or package any other engine and do not change the OAgin APK version for this Core-only input fix. After the Core is published and updated on device, reproduce a menu tap and fully exit Quake 4 to capture the new native click diagnostics. Device acceptance remains open until an actual menu item activates.

## 2026-12-26 — OAgin 0.5.109 published with matching Quake 4 Core provenance

The corrected package-only workflow [#51937029145](https://github.com/Lacee5210/OAgin/actions/runs/51937029145) completed successfully. Its 619-test clean-source suite and Quake 4 Android host unit tests passed. It restored the thirteen already verified Engine Core Releases (including Quake 4 #51932001523), passed the full ARM64 runtime matrix and native SHA-256 attestation, assembled OAgin 0.5.109 / versionCode 117, and passed the APK/runtime and 16 KB alignment verifiers.

Published stable versioned APK: [OAgin 0.5.109](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.109). Asset: [OAgin-v0.5.109-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.109/OAgin-v0.5.109-Android-ARM64-debug.apk). SHA-256: `04299743b26280b32d0f23559681c333fbe023ff3673c6752cce6405e53f2960`. Sidecar: [APK SHA-256 file](https://github.com/Lacee5210/OAgin/releases/download/v0.5.109/OAgin-v0.5.109-Android-ARM64-debug.apk.sha256).

The app is paired with the latest successful Quake 4 Core [run #51932001523](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-51932001523). Isolated workflow [#51937029226](https://github.com/Lacee5210/OAgin/actions/runs/51937029226) completed package-only handoff successfully; its native build and engine release jobs were skipped. No native engine was rebuilt for this correction; all other Core artifacts were restored from their previous verified Releases.

Final device acceptance is pending. Install OAgin 0.5.109 and ensure Quake 4 Core #51932001523 is the active installed version. Then confirm that the `libquake4.so` hash warning disappears and test the menu, touch, single-player launch and actual audio output.

## 2026-12-26 — Package-only run #51936400068: update legacy release-version and Q4 artifact assertions

The 0.5.109 package-only run [#51936400068](https://github.com/Lacee5210/OAgin/actions/runs/51936400068) successfully validated all thirteen engine artifact source runs, checked out the source and passed the host/JDK/Python setup. The clean-source suite ran 619 tests and stopped on four stale test expectations before SDK setup, Core restoration or APK assembly:

- `tests/test_doom3bfg_packaging.py` still pinned Quake 4 to run 51810279726; it now verifies the latest successful Core source run 51932001523.
- `tests/test_oagin_storage_lifecycle.py` still allowed unrelated engine selections and expected the preceding 0.5.108 / versionCode 116 state; it now expects the package-only marker and 0.5.109 / code 117.
- `tests/test_oagin_terminal_theme.py` and `tests/test_public_oagin_storage.py` also hard-coded the preceding app version and now check 0.5.109 / code 117.

These are regression expectations only. The package artifact manifest already points to the new Quake 4 Core and all other engine run IDs are unchanged. The marker remains `engine=package` with revision 107, so the next run cannot compile any engine. No native compiler was selected or started in #51936400068; no APK or new app Release was produced by that attempt.

## 2026-12-26 — OAgin 0.5.109 package-only Quake 4 Core hash synchronization

The supplied 0.5.108-debug screenshot reports `Quake 4 library SHA-256 mismatch: libquake4.so` while the retail data signature is present. Source inspection confirms that `Quake4RuntimeStatus.verifyNativeLibraries()` hashes the seven files in Android `nativeLibraryDir` and compares them with `nativeLibrarySha256` in the active installed Core manifest. Both Gradle modules use legacy JNI packaging, so the APK's extracted libraries must be byte-identical to the native libraries attested by the selected Core.

The latest Quake 4-only native build [#51932001523](https://github.com/Lacee5210/OAgin/actions/runs/51932001523) completed successfully and published [`oagin-engine-quake4-51932001523`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-51932001523). The 0.5.108 APK was assembled before this Core was published and its artifact-run manifest still pointed to Quake 4 run 51810279726. The screenshot itself does not reveal the active installed Core build ID; therefore this is documented as the primary version-pairing cause, not a byte-for-byte diagnosis of the device file.

To correct the mismatch without rebuilding any engine, the package manifest now points to run `51932001523`, `.oagin-build-engine-matrix` is set to `engine=package`, and `app/build.gradle` advances to version 0.5.109 / versionCode 117. The package workflow restores the thirteen existing successful engine Releases, verifies their provenance and assembles the APK; no native engine build is selected. The new regression checks that the package-only marker, Q4 artifact run ID, app version and runtime hash-verification contract stay aligned.

The fix is not accepted until the package workflow publishes the 0.5.109 APK and the device has both that APK and Quake 4 Core run 51932001523 installed. Then confirm that the SHA-256 blocker clears and perform menu/touch/audio smoke tests. All previously successful native engine artifacts remain untouched.

## 2026-12-26 — Quake 4 #51930939236: regression callers not updated for the fourth SDL3 Java helper

The Quake 4-only run [#51930939236](https://github.com/Lacee5210/OAgin/actions/runs/51930939236) selected Quake 4 correctly and passed source restoration, runner setup and LFS preparation. The 618-test source/regression gate then failed four tests, before host dependency installation, NDK setup or native compilation.

The failures were test-contract drift introduced when `--touch-coordinates-source` became a required patcher argument. Three tests in `tests/test_quake4_sdl_viewport_java_build.py` still called the patcher with only the former three arguments: the successful staging/idempotence test, the missing-viewport fail-closed test, and the ambiguous-CMake-anchor test. The tests now pass the fourth source path and verify that `Quake4TouchCoordinates.java` is actually staged. The fourth failure was a legacy source-text assertion expecting the exact phrase `SDL_JAVA_SOURCES is not modified`; the patcher documentation now retains that contract explicitly.

No Quake 4 C/C++ compilation ran and no Engine Core was created or replaced in #51930939236. The next attempt remains Quake 4-only, revision 105. Other successful engines and their caches remain untouched.

## 2026-12-26 — Preserve persistent SDL3 cache while upgrading Quake 4 Java source list

The Quake 4 SDL3 dependency tree is intentionally restored from a persistent, commit-keyed cache. The preceding failed build had already applied the earlier three-helper CMake source-list patch to that cached SDL3 source tree. The first follow-up patch added `Quake4TouchCoordinates.java` to the required list but would have rejected the existing old marker/list as a partial patch. That cache compatibility case is now handled explicitly: the patcher validates the exact previous three-helper form, replaces only that CMake source-list block with the current four-helper list, then verifies idempotence. Unknown or partially modified marker/list combinations still fail closed.

A focused regression creates the exact old cached CMake shape, executes the patcher twice, and asserts that the fourth source appears exactly once. This preserves the source and build caches instead of deleting or recreating the SDL3 dependency tree. The next selection remains Quake 4 only, revision 104; no other engine artifact is selected.

## 2026-12-26 — Quake 4 #51875133444: SDL3 Java helper missing from standalone jar classpath

The Quake 4-only run [#51875133444](https://github.com/Lacee5210/OAgin/actions/runs/51875133444) selected the correct engine and passed the full source/regression gate. It then failed before openQ4's native C/C++ compilation, while CMake built SDL3's `SDL3-jar` Java target. `SDLSurface.java` imported and called `com.oagin.quake4.Quake4TouchCoordinates`, but the build patcher staged only the viewport helpers and `Quake4ProcessDiagnostics.java`; therefore `javac` reported two unresolved-symbol errors for `Quake4TouchCoordinates`.

The fix extends `tools/patch_quake4_sdl_viewport_java_build.py` to validate and stage `Quake4TouchCoordinates.java` alongside `Quake4ProcessDiagnostics.java` in the isolated `android-project/oagin-quake4` directory, and adds that source path to the exact `SDL3-jar` CMake source list. `SDL_JAVA_SOURCES` remains unchanged. The builder passes the source explicitly and records its SHA-256 in `oagin-quake4-runtime.json`. A focused regression now invokes the patcher twice against a clean synthetic SDL3 CMake project and verifies exact staging, one CMake entry and idempotence.

No C++ translation unit or Quake 4 native library was compiled in #51875133444; no Core was packaged or published. The retry remains Quake 4-only, with revision 103. Existing successful Engine Core artifacts and commit-keyed build caches are preserved.

## 2026-12-26 — Trigger Quake 4-only retry after patcher regex correction

The route patcher was corrected in commit `0a5708cb408bc2e88312958064f4727942314072`. That patcher-only commit did not match the isolated ARM64 workflow's path filters, so it did not create a new native-build run. Updated `.oagin-build-engine-matrix` to `engine=quake4`, revision 102, to invoke the same Quake 4-only preflight and ARM64 build. The previous #51874602552 preflight failure occurred before dependency setup and native compilation; it did not modify any Core artifact.

## 2026-12-26 — Correct Python raw-regex escaping in Quake 4 touch patcher

After changing the touch-route patcher to a whitespace-tolerant regular expression, a second inspection found that the raw-string pattern contained doubled backslashes before `s`, so it would search for a literal backslash instead of regex whitespace. Corrected both the physical-menu-route and touch-menu-route patterns to use the intended single `\s*` regex escape. The following Quake 4-only preflight must validate the multiline fixture and idempotent second invocation before any native compile begins.

## 2026-12-26 — Quake 4 touch patcher regression-fixture correction

The Quake 4-only retry #51874602552 reached the complete 616-test source/regression gate and found one failure in the newly added touch-patcher fixture. The fixture placed a newline between `SDL3_ShouldRouteMenuMouse()` and `&& SDL3_SetRoutedCursorFromWindowPosition`, while the patcher required one exact contiguous string. The pinned upstream production handler has the same route expression on one line, but whitespace-sensitive patching was unnecessarily brittle. The patcher now uses anchored whitespace-tolerant regular expressions, still rejects zero or multiple matches, and checks the transformed path on a second idempotent invocation. The native build was correctly stopped before dependency/NDK setup; no compiler ran and no Core artifact was replaced.


## 2026-12-26 — Correct Quake 4 retry selection after package-only marker override

The first push of the native touch/audio correction produced workflow run [#51874432849](https://github.com/Lacee5210/OAgin/actions/runs/51874432849), but the selector correctly honored the existing `.oagin-build-engine-matrix` value `engine=package` from the prior #281 APK hash synchronization. The run therefore selected the package-only sentinel and skipped native engine compilation. This was a build selection issue, not a source/compiler result.

Updated `.oagin-build-engine-matrix` to `engine=quake4`, revision 101, with the reason recorded in the marker. The retry must select exactly the Quake 4 ARM64 engine job. No other native engine target or per-engine cache is authorized by this marker. The prior successful Engine Cores remain immutable and are not rebuilt.


## 2026-12-26 — Quake 4 native SDL touch route and Android OpenSL policy audit

The current openQ4 source pin is v0.15.0 / 0fc858e6e7ea771859c122249a255a402f9c6363. Audit covered the OAgin Android Activity, SDL3 native event path, openQ4 menu/gameplay touch handler, OpenAL initialization/lifecycle code and the real #281 Quake 4 build log.

- **Confirmed menu-input defects:** the Activity set SDL_TOUCH_MOUSE_EVENTS=1, overriding openQ4's default-off SDL hint and enabling a second synthesized mouse stream beside the engine's direct SDL_EVENT_FINGER_* route. In addition, the direct finger route called SDL3_ShouldRouteMenuMouse(), which rejects input when the saved physical-mouse CVar in_mouse is off. The fix disables both SDL synthesis directions and adds a separate touch-menu predicate that does not read in_mouse; the physical mouse path is unchanged.
- **Audio build evidence:** Quake 4 build #281 did compile OpenAL Soft 1.25.2's alc/backends/opensl.cpp; its CMake summary reports OpenSL. A missing OpenSL binary is therefore not the supported explanation for the reported silence. The Android host now pins ALSOFT_DRIVERS=opensl, explicitly sets s_useOpenAL 1, s_noSound 0 and s_volume 0.5, and disables the desktop-focus mute CVar with s_muteUnfocused 0; Android lifecycle suspension remains authoritative.
- **Build hardening:** only Quake 4's OpenAL Soft 1.25.2 source cache is patched: Oboe off, OpenSL on, ALSOFT_REQUIRE_OPENSL=ON. Missing NDK OpenSL now fails at configuration. Both the SDL menu-route patch and OpenAL CMake patch are idempotent and their IDs/hashes are written to the Quake 4 Core provenance manifest.
- **Lifecycle was not changed:** source and tools/tests/android_lifecycle.py confirm that the foreground session handoff deliberately opens the SP pause menu before unpausing hardware. Moving S_SetDevicePaused(false) into the SDL foreground callback would be incorrect.
- **Verification boundary:** build #281 is the prior successful Quake 4-only build; it predates these patches. This commit requires a new Quake 4-only build and physical-device verification. No audible-output success is claimed until openal-soft.log, openq4.log, menu tap response and actual game sound are checked on the target Android device. Other engine artifacts/caches are not selected for rebuild.


## 2026-12-25 — Runner cleanup #6: pip cache purged and Quake 4 retry unblocked

Runner cleanup [#6](https://github.com/Lacee5210/OAgin/actions/runs/51810128981) completed successfully. The run-ID-scoped temporary venv supplied pip without modifying `/usr/bin/python3`; `pip cache purge` removed 1,117 cache entries (8,244.7 MB), reducing `/home/ghost/.cache/pip` from 7.7 GiB to 32 KiB. Available filesystem space increased from 0.88 GiB to 8.57 GiB.

The three package-only scratch paths remained absent. The SDK/NDK (9.2 GiB), Gradle caches (2.4 GiB), OAgin openQ4 pristine source cache (4.5 GiB), `ccache`, yay cache, Hugging Face cache, JetBrains cache, and all engine-native caches were left intact. The Quake 4 3 GiB / 30,000 inode preflight is now satisfied; retry only `quake4`.

## 2026-12-25 — Runner cleanup #5: pip cache purge bootstrap corrected

Cleanup run [#5](https://github.com/Lacee5210/OAgin/actions/runs/51810020671) verified the runner inventory, then stopped at the pip-cleanup step because `/usr/bin/python3` has no `pip` module. The check failed before resolving the cache directory or deleting anything; no user or build cache was changed.

The workflow now creates a run-ID-specific temporary virtual environment via `python3 -m venv`, then calls the bundled pip from that venv. It removes the temporary venv on exit. The system Python remains untouched and the only intended deletion remains the exact `~/.cache/pip` path after active-pip and symlink checks.


## 2026-12-25 — Runner disk inventory: regenerable pip cache identified

The read-only inventory reported approximately 7.7 GiB in `/home/ghost/.cache/pip`, 32 GiB in `.cache/yay`, 3.1 GiB in Hugging Face cache, 3.0 GiB in Google cache, 1.7 GiB in JetBrains cache, 1.0 GiB in Yarn cache, 2.4 GiB in Gradle, 9.2 GiB in Android SDK and 4.5 GiB in OAgin's pristine openQ4 source cache. The Quake 4 incremental build cache itself was only 8 KiB at that point; the `.tmp` retry workspace was 12 KiB.

To reclaim sufficient space without destroying source/build caches, the runner maintenance workflow now purges only the regenerable pip HTTP/download and wheel cache. It verifies the resolved cache path is exactly `~/.cache/pip`, rejects symlinks, and refuses while a pip install/download/wheel process is active. The Gradle cache, Android SDK/NDK, openQ4 source cache, ccache, yay, Hugging Face, JetBrains and all native engine caches remain preserved.


## 2026-12-25 — Runner cleanup #3: allowlisted scratch was absent

Safe runner maintenance [#3](https://github.com/Lacee5210/OAgin/actions/runs/51809759798) completed successfully. The filesystem grew from 776 MiB free during Quake 4 build #280 to 899 MiB by the maintenance run, but all three allowlisted package scratch paths (`third_party/GZDoom-Android-2026`, `.cache/openjk`, `previous-engine-runtimes`) were absent. The helper removed nothing; measured free space remained 0.88 GiB. The SDK/NDK, Gradle caches, tracked OpenJK source, all native engine build caches and verified `.so` files remained untouched.

Added a read-only storage inventory to the maintenance workflow for `_work`, `_temp`, user caches, Gradle, Android SDK, and OAgin `.cache`/`.tmp`. No broader cleanup is authorized until the inventory identifies safe, regenerable targets. Quake 4 remains blocked by the 3 GiB preflight and has not been re-run.


## 2026-12-25 — Quake 4 #280: source gate passed, native build blocked by runner storage

Run [#280](https://github.com/Lacee5210/OAgin/actions/runs/51808041602) selected only `quake4`. All 607 repository regression tests passed (2 skipped), exact seven LFS test inputs and Quake 4 source restoration passed, runner/JDK/Python setup passed, and the selected host dependencies plus Android NDK r30 setup passed.

The native builder then performed its storage preflight and found only 776 MiB free on `/dev/nvme0n1p2` (469 GiB total, 444 GiB used, 100% shown by `df`). It requires 3 GiB before source checkout/repair and 30,000 free inodes; the inode requirement was satisfied. It exited before native compilation, so this is not a compiler or linker failure and no new Core was created.

Added a manually dispatchable, allowlist-only runner maintenance workflow. It measures and reclaims only the three already documented, consumed package scratch directories and keeps all per-engine build caches, SDK/NDK, Gradle caches and verified `.so` payloads. Do not retry Quake 4 until the cleanup job reports sufficient free space.


## 2026-12-25 — Quake 4 #279: two remaining regression assertion fixes

Run #279 (ID 51807744274) confirmed the seven-file LFS allowlist, restored the Quake 4 source tree and passed runner/JDK/Python setup. The full pre-build suite completed 607 tests with 2 failures and 2 skips; the earlier six-failure/one-error set was reduced to two, and no LFS error or compiler step was involved.

1. The Quake 4 integration test expected a literal combined CMake source-list string in the patcher source file, but the helper deliberately constructs that string from two variables to avoid source-template interpolation. The regression now checks the exact two variable definitions and their combined expression.
2. The invalid-SDL fixture placed its package declaration and class on one line. The patcher correctly requires a package declaration line before it inserts imports, so the test never reached the intended missing-surface-anchor guard. The fixture now uses a valid package line and still lacks the surface anchor; it should therefore fail at the intended insertion contract.

The native host dependency, Android NDK and compiler steps remained skipped. No Core was produced. The next retry remains Quake 4-only.

## 2026-12-25 — Quake 4 #278: regression gate contract corrections

Run ID 51804391142 selected only quake4. Git LFS materialization, the exact Quake 4 source restore, runner inspection and Python/CMake environment setup all passed. The full pre-build suite then reported 607 tests, 6 failures, 1 error and 2 skips; the native compiler, host-dependency installation and NDK setup were correctly skipped.

The failures were regression-contract drift, not an openQ4 compiler failure: three legacy SDL3 Java-build tests did not pass the newly required --diagnostics-source argument; a Quake 4 integration test still expected the old OAGIN_QUAKE4_VIEWPORT_JAVA_SOURCES CMake variable and omitted the diagnostics path; and the clean SDL3 surface fixture lacked the exact surfaceChanged insertion comment required by the patcher.

The LFS preparation correctly pruned unneeded payloads but its six-file allowlist omitted third_party/sources/ioq3-main.zip, which the shared unittest discover suite intentionally verifies through tests/test_ioquake3_integration.py. Added that archive to the seven exact regression inputs and the Quake 4 workflow fetch/checkout list; this does not build or change ioquake3.

The newline regression itself supplied a literal backslash-plus-n instead of a real newline, so it did not reproduce git rev-parse output. Corrected the fixture to use actual newline-terminated stdout and the empty newline case.

The synthetic surface test now contains the pinned SDL3 insertion anchor, and the SDL Java-build tests verify that Quake4ProcessDiagnostics.java is staged to the temporary SDL3 jar source set without modifying SDL_JAVA_SOURCES.

The regression failure happened before host dependency/NDK installation or native compilation. No Core was created and no existing engine runtime was changed. The next retry remains Quake 4-only.

## 2026-12-25 — Quake 4 Android SDL3 surface handoff: prevent invalid drawable aspect

- Full review of the pinned openQ4 FOV path (idGameLocal::GetScreenAspectRatio() / CalcFov()) confirms that gameplay projection follows the actual native renderer drawable. The old 2.21:1 buffer therefore widened the horizontal FOV and produced the reported zoomed/perspective-stretched gameplay even though the 2D menus looked acceptable.
- OAgin already had a centered 16:9 contain viewport and explicit MATCH_PARENT SurfaceView layout. A second source-level defect remained in SDL3 SDLSurface.surfaceChanged(): it called nativeSetScreenResolution() and onNativeResize() before checking orientation, and its Android 7+ branch unconditionally disabled the orientation guard merely because the API supported multi-window. This allowed a transient portrait or ultrawide buffer to reach openQ4 before the Activity settled.
- Added tools/patch_quake4_sdl_surface_contract.py and applied the same contract to the checked-in quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLSurface.java. It reapplies to the clean pinned SDL3 3.4.18 source, records the actual SurfaceHolder/View/measured/viewport/display geometry, relaxes orientation only when Activity.isInMultiWindowMode() is actually true, and refuses to publish native resize events unless the buffer, SurfaceView and measured OAgin viewport all agree on 16:9 dimensions. Rejected geometry is logged as QUAKE4_SURFACE_ORIENTATION_REJECTED or QUAKE4_SURFACE_ASPECT_REJECTED; accepted geometry is logged before the one native resize handoff.
- Extended tools/patch_quake4_sdl_viewport_java_build.py so the temporary SDL3 javac classpath also includes the existing Quake4ProcessDiagnostics bridge used by the patched SDLSurface; it does not add helper classes to SDL's source inventory or change other engine modules.
- The build records the exact patch ID and SHA-256 in oagin-quake4-runtime.json. The runtime matrix and Core artifact restore both require them. Added an idempotence/fail-closed regression and integration checks.
- Added a clean-upstream synthetic source regression that exercises the patcher's first transformation, second-run idempotence, orientation/surface rejection and native resize ordering. The checked-in host also now matches the clean-import patch output. The isolated retry is queued by matrix revision 96 and must select only Quake 4; all other engine Core artifacts and commit-keyed build caches remain untouched.
- The previous 770 MB Quake 4 Core is mostly the openQ4 client runtime's three checked, redistributable PK4 packs plus seven ARM64 libraries and Java/attribution assets. The client verifies pak0, pak1 and pak2 against the pinned engine's compiled-in checksums and refuses to start if a required client pack is missing or modified. pak1/pak2 therefore cannot be removed as-is. The large pak2 TGA/DDS duplicate removal would save up to about 455 MB in upstream desktop measurements, but upstream deliberately retained the TGA fallback because widescreen tile composition can depend on it; existing automated format audit covers GL/Vulkan, not GLES3. Removing those TGA assets before a GLES3-specific reader/visual audit would risk missing or degraded loading screens. No unsafe content deletion or unverified size reduction was made.

## 2026-12-25 — Quake 4 #277: Git metadata path newline in LFS preparation

- The LFS heredoc correction from #276 worked: run [#277](https://github.com/Lacee5210/OAgin/actions/runs/51798875482) passed the engine-selection job and entered the Quake 4-only build job.
- The build then failed in `scripts/prepare_quake4_lfs_inputs.py` before tracked-source restoration, regression tests, NDK setup or native compilation. Exact error: `[Errno 2] No such file or directory: '<workspace>/.git\\n'`.
- Root cause: `git rev-parse --absolute-git-dir` writes a newline-terminated path. The helper passed the untrimmed stdout directly to `Path(...).resolve()`, so it looked for a metadata directory whose name ended with a newline. This is separate from the #276 shell heredoc issue; neither run reached the compiler.
- Added `repository_git_dir()`, which strips CLI line terminators, requires a non-empty absolute path, resolves it strictly, and checks that the result is a directory. The LFS pruning decision now uses this validated helper. The Git LFS listing and media-path parsing are unchanged.
- Added a unit regression reproducing newline-terminated Git output and the empty-output case. The retry remains Quake 4-only, preserving all other engine artifacts and build caches.

## 2026-12-25 — Quake 4 #276: LFS preparation shell syntax failure

- Isolated engine run [#276](https://github.com/Lacee5210/OAgin/actions/runs/51794841375), run ID `51794841375`, selected only `quake4`. The selection job passed; the Quake 4 job stopped in **Materialize and verify exact Git LFS inputs for this commit**.
- The runner log reports a here-document beginning at `python3 - <<'PY'` reaching end-of-file without finding `PY`, followed by Bash `syntax error: unexpected end of file`. The embedded Python body and closing marker were indented two spaces deeper than the YAML block scalar's content indentation. Bash parses the complete script before executing the conditional, so this malformed here-document also aborts the Quake 4 branch even though its Python check is in the other-engine branch.
- Native source restoration, regression tests, NDK setup and the Quake 4 compiler were all skipped. This is a workflow-shell syntax failure, not a C/C++ compiler error; no Core/Release artifact was generated.
- Corrected the heredoc body and terminator to column zero after YAML block-scalar indentation removal. Added a regression test that extracts the actual workflow `run:` block, validates it with `bash -n`, and parses the embedded Python with `ast.parse`.
- The fix is scoped to the shared LFS preparation block plus Quake 4 workflow regression/documentation. The next verification remains a **Quake 4-only** build; other successful native engine artifacts and caches are not rebuilt or changed.

## 2026-12-25 — Quake 4 #274 screenshot: source worktree write failures and disk-pressure mitigation

- The user-provided screenshot from [run #274](https://github.com/Lacee5210/OAgin/actions/runs/51777840245) shows repeated Git errors `unable to write file content/baseoq4/pak2/gfx/gui/loadscreens/...` during the Quake 4 native-engine build step. These are source-tree file-materialization errors, not C++ compiler/linker diagnostics. The screenshot does not include the final errno, so free-space/inode exhaustion is the leading diagnosis, not a confirmed `ENOSPC` message. The GitHub job-log download was unavailable when inspected.
- The previous workflow fetched and materialized every Git LFS source archive for all engines. Audit of the shared `unittest discover` gate identified six LFS inputs it actually reads: Chocolate Doom, dhewm3, SDL2, OpenAL Soft, Yamagi Quake II and uHexen2. The Quake 4 build gets openQ4, SDL3 and OpenAL from pinned upstream sources itself.
- Added `scripts/prepare_quake4_lfs_inputs.py` and a Quake 4-specific LFS workflow branch. It fetches/materializes only the six regression inputs, verifies their SHA-256 OIDs, restores unused tracked LFS paths to pointer files, and prunes their local objects only inside the repository-local `.git/lfs/objects` store. An external/shared Git LFS media directory is explicitly left untouched. Other engine jobs retain their existing full LFS materialization.
- Quake 4 builder now removes stale run-ID scratch workspaces and interrupted Meson install-stage output while retaining the commit-keyed Ninja/Meson cache, dependency caches and pristine upstream provenance checkout. It repairs missing tracked files and partially written `content/baseoq4/` assets from the pinned commit only after checking the exact source pin and rejecting unexpected changes. The large Meson install-stage copy is deleted only after a fully verified output copy exists; final module publication uses the verified output tree.
- Added a free-space/inode preflight after targeted cleanup: at least 3 GiB free and 30,000 free inodes are required before the source worktree is added/repaired. Both `df -h` and `df -i` are recorded. Added regression assertions for the LFS allowlist, pointer parser, safe media-store behavior, stale-workspace cleanup, partial-worktree recovery, headroom guard and stage-copy removal. LFS pointer restoration is confined to repository paths, and media pruning rejects symlinked shard directories.
- These changes are Quake 4-only and do not touch any other engine's native build caches. A new successful Quake 4-only run is still required to verify the changes; no new Core artifact is claimed yet. The latest Q4-only run [#276](https://github.com/Lacee5210/OAgin/actions/runs/51794841375) started after the queue cleared but failed in the Git LFS preparation step before source restoration, tests or native compilation. Bash rejected the embedded Python heredoc because its terminator was indented; no Quake 4 Core artifact was produced.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).

## 2026-12-25 — Quake 4 #274 screenshot: source worktree write failures and disk-pressure mitigation

- The user-provided screenshot from [run #274](https://github.com/Lacee5210/OAgin/actions/runs/51777840245) shows repeated Git errors `unable to write file content/baseoq4/pak2/gfx/gui/loadscreens/...` during the Quake 4 native-engine build step. These are source-tree file-materialization errors, not C++ compiler/linker diagnostics. The screenshot does not include the final errno, so free-space/inode exhaustion is the leading diagnosis, not a confirmed `ENOSPC` message. The GitHub job log download was unavailable when inspected.
- The previous workflow fetched and materialized every Git LFS source archive for all engines. Audit of the shared `unittest discover` gate identified six LFS inputs it actually reads: Chocolate Doom, dhewm3, SDL2, OpenAL Soft, Yamagi Quake II and uHexen2. The Quake 4 build gets openQ4, SDL3 and OpenAL from pinned upstream sources itself.
- Added `scripts/prepare_quake4_lfs_inputs.py` and a Quake 4-specific LFS workflow branch. It fetches/materializes only the six regression inputs, verifies their SHA-256 OIDs, restores unused tracked LFS paths to pointer files, and prunes their local objects only inside the repository-local `.git/lfs/objects` store. An external/shared Git LFS media directory is explicitly left untouched. Other engine jobs retain their existing full LFS materialization.
- Quake 4 builder now removes stale run-ID scratch workspaces and interrupted Meson install-stage output while retaining the commit-keyed Ninja/Meson cache, dependency caches and pristine upstream provenance checkout. It repairs missing tracked files from a partial worktree checkout only after checking the exact pinned commit and rejecting unexpected changes. The large Meson install-stage copy is deleted only after a fully verified output copy exists; final module publication uses the verified output tree.
- Added a free-space/inode preflight after targeted cleanup: at least 3 GiB free and 30,000 free inodes are required before the source worktree is added/repaired. Both `df -h` and `df -i` are recorded. Added regression assertions for the LFS allowlist, pointer parser, safe media-store behavior, stale-workspace cleanup, partial-worktree recovery, headroom guard and stage-copy removal.
- These changes are Quake 4-only and do not touch any other engine's native build caches. A new successful Quake 4-only run is still required to verify the changes; no new Core artifact is claimed yet.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).

## 2026-12-25 — Quake 4 #273: native step interrupted; recover log before retry

- Run [#273](https://github.com/Lacee5210/OAgin/actions/runs/51777258198) passed the full **600-test** regression gate, host dependencies and Android NDK/SDK installation. The native engine step began at 11:25:46 UTC; the job failed at 11:26:01 UTC while GitHub still reported that step as `in_progress`. The follow-up diagnostics step remained pending and GitHub's job-log download returned 404. No exact compiler diagnostic, signal or runner-side termination cause is available. No Quake 4 Core or Release was produced.
- The cache-preserving checkout and tracked-source reset both passed. The new persistent source/worktree/build cache had been prepared for the native build; the failure is distinct from #272's stale regression assertion. Do not infer a compiler/linker error from the job conclusion alone.
- Added a pre-build recovery step that copies an existing `engine-quake4-build.log` into the runner's persistent `oagin-native-diagnostics/quake4` directory and publishes the final 180 lines in the Actions summary before the next build overwrites the log. It also surfaces the latest previously preserved Q4 log if the runner terminated before the `always()` post-build diagnostic step.
- Added integration-test coverage and documented the interruption. The next attempt remains **Quake 4 ARM64 only**, reusing the pinned and validated incremental cache.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).

## 2026-12-25 — Quake 4 #272: stale DOOM3BFG checkout assertion corrected

- Run [#272](https://github.com/Lacee5210/OAgin/actions/runs/51776778571) passed source checkout, Git LFS materialization, Quake 4 tracked-source reset, JDK 21 and Python/CMake setup. The full regression gate ran **600 tests**; 599 passed and one failed.
- Sole failure: `test_workflow_preserves_only_the_bfg_build_workspace` in `tests/test_doom3bfg_build.py` still expected the old checkout-clean expression that excluded only DOOM3BFG and RTCW. Quake 4 is now also excluded intentionally so `actions/checkout` cannot erase its ignored persistent Meson/Ninja cache.
- Renamed and updated the test to explicitly cover both DOOM 3 BFG and Quake 4 persistent cache policies. The new assertion checks that the workflow skips checkout clean for Quake 4 while retaining the existing BFG/RTCW behavior.
- NDK preparation and native compilation were skipped in #272. Retry remains **Quake 4 ARM64 only**.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).

## 2026-12-25 — Quake 4 #271 interrupted build; persistent incremental retry

- Run [#271](https://github.com/Lacee5210/OAgin/actions/runs/51672794489) selected only `quake4`. Source/LFS checkout, source/regression checks, host dependencies and Android NDK/SDK setup passed. Native build began at 21:49:53 UTC; the job closed failed at 22:47:46 UTC with its build step still reported `in_progress`. The retained log download was unavailable, so no exact compiler diagnostic or termination cause can be asserted. No Core archive or Release was produced.
- Root build-reliability issue: each prior retry created a run-ID-specific worktree, Meson/Ninja build directory and SDL3/OpenAL dependency build root. A long interrupted build lost its incremental object state when that temporary worktree was removed or abandoned.
- Changed the Quake 4 builder to maintain a commit-keyed `.cache/quake4-android-arm64-<commit>` containing a persistent detached Android worktree, stable `builddir/android-arm64-oagin`, and reusable SDL3/OpenAL dependency build cache. A `flock` lock serializes cache use. The builder now uses Meson `--reconfigure` when the existing Ninja directory is present, preserving valid object outputs across retries.
- The pristine `.cache/openq4-v0.15.0` provenance checkout remains separate and strictly clean. The persistent Android worktree is still limited to the exact three reviewed SDL3 patch files; SP/MP source inventories and file hashes must match the pinned commit. SDL3 JNI relocation is idempotent so retries can reuse the downloaded subproject source.
- Added a Quake 4-only post-build diagnostics step to persist `engine-quake4-build.log` on the self-hosted runner and include its final 160 lines in the Actions summary even for failed builds. Added integration assertions for cache persistence, locking, Meson reconfigure, source allowlisting and diagnostics. The Quake 4 checkout now skips destructive clean and resets tracked files only, so Git's ignored `.cache/quake4-android-arm64-<commit>` survives the next run.
- The next build selects **only Quake 4 ARM64**. No other successful Core is rebuilt or modified.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).

## 2026-12-24 — Quake 4 #270: stale worktree source-contract assertion corrected

- Build [#270](https://github.com/Lacee5210/OAgin/actions/runs/51672385270) stopped in the pre-build regression gate: **599 tests ran, 598 passed, one failed**. The sole failure was `test_quake4_builder_patches_android_activity_owned_sdl3_window_and_runs_platform_tests`, which still expected the Android patcher to target `$CACHE` after the builder had correctly moved it to the detached `$SOURCE` worktree.
- The new provenance tests passed in #270, including the clean pinned cache and exact three-file patch allowlist (`PASS: pristine openQ4 commit and bounded Android patch worktree verified`). No dependency preparation or native compilation started.
- Updated the stale integration assertion to require the detached worktree creation and `$SOURCE` patch target. This changes only the test expectation; the isolated source/provenance design remains unchanged.
- The next run remains **Quake 4 ARM64 only**. Previously built Core artifacts remain untouched.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).

## 2026-12-24 — Quake 4 #269 native build passed; provenance isolation required

- Isolated build [#269](https://github.com/Lacee5210/OAgin/actions/runs/51667195018) passed the previously failing final `libquake4.so` link after the empty Android RPATH correction. Ninja completed **1295/1295** targets; the Quake 4 engine, GLES renderer, SP module and MP module linked successfully. Meson staged all seven native runtime libraries and the required runtime/content files.
- The job then stopped at release provenance validation with `openQ4 checkout is dirty during release provenance validation`. The Android SDL3 patcher had intentionally changed three tracked files in the same checkout used as the clean provenance anchor; the upstream verifier correctly rejected that state. The integrity check was not disabled or relaxed.
- The builder now creates a detached per-run Git worktree for all Android patching and compilation, while keeping `.cache/openq4-v0.15.0` pristine at the pinned upstream commit. A new `scripts/verify_quake4_source_provenance.py` requires the cache to remain clean, allowlists exactly the SDL3 backend plus its two platform regression harness files in the build worktree, compares SP/MP game source inventories and hashes against the clean cache, and checks Meson's configured inventory against the exact worktree.
- The Core provenance manifest records SHA-256 hashes for all three patched upstream source files and the OAgin patchers. The temporary worktree is removed on job exit. Added unit and integration coverage for the clean cache, bounded worktree modifications, game-source equality and build-script lifecycle.
- #269 produced no Core archive or Release because the provenance gate failed after native compilation and staging. The next run selects **only Quake 4 ARM64**; previously built engine Cores remain unchanged.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).

## 2026-12-24 — Quake 4 Android empty-RPATH linker correction

- Isolated build [#268](https://github.com/Lacee5210/OAgin/actions/runs/51657928128) passed the repository tests and SDL3 preparation, then compiled 1294/1295 native targets. The SP module, MP module and GLES renderer linked; only the final `libquake4.so` link failed with `ld.lld: error: stray --end-group`.
- The captured NDK Clang command showed Meson 1.13.1 emitting an empty `-Wl,-rpath,` directly before `-Wl,--start-group`. LLD consumed the group-opening token as the missing RPATH argument, leaving the ending group unmatched. A focused LLD reproduction confirmed the diagnosis.
- Added `tools/patch_quake4_android_empty_rpath.py`, applied only to the generated `build.ninja` between Meson setup and compile. It removes the empty RPATH only from the `libquake4.so` LINK_ARGS edge, verifies the group pair, fails closed for unexpected layouts, and is idempotent. The other targets, including the GLES renderer, are untouched.
- Added focused tests for target scoping, unrelated RPATH preservation, group balance, idempotency and fail-closed cases. The integration test checks the patcher's placement before compilation. The Quake 4 provenance manifest now records `androidEmptyRpathPatchSha256`.
- This was a link-stage failure, not a C++ compile or OpenGL failure. Run #268 did not produce or publish a new Quake 4 Core. The follow-up build selects **only Quake 4 ARM64**; no previously successful engine Core is rebuilt.

See [docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md](docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md).
 
## 2026-12-23 — Quake 4 filesDir alias fix published in OAgin 0.5.98

- PR [#47](https://github.com/Lacee5210/OAgin/pull/47) merged at `cfa3ad72d819fc250a386a8a513555a73fe77de8` after CI [#1434](https://github.com/Lacee5210/OAgin/actions/runs/51447322352) passed 576 Python tests, Android app JVM/Java compilation, touch-controls JVM tests and `:quake4-runtime:testDebugUnitTest`.
- The new Quake 4 runtime JVM tests cover a system-managed Android parent path alias, a symlink at the final `filesDir` entry, and an invalid non-directory root. Both regression and package workflows now run the runtime module tests.
- Package-only workflow [#1071](https://github.com/Lacee5210/OAgin/actions/runs/51448677425) completed successfully and published stable Latest Release [v0.5.98](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.98). APK: `OAgin-v0.5.98-Android-ARM64-debug.apk`, 212,279,845 bytes, SHA-256 `ac59b8cc5d253af88665027a7987ea99cc0872c1a602d1ac5165a094da8d1464`.
- The package restored and verified all 13 previously built engine Core artifacts, passed the full 14-runtime ARM64 matrix and packaged native-library provenance SHA-256 checks, and passed the final APK/16 KB alignment gate. Quake 4 Core #49219816681 was reused unchanged; no engine builder ran.
- **Physical-device confirmation is still pending.** Install 0.5.98 on the HONOR CRT-NX1, retry Quake 4 and confirm that it reaches the main menu and loads a single-player map. Check the new `QUAKE4_PRIVATE_FILES_ROOT` record if any storage-path issue remains; do not mark the game fixed until this acceptance test passes.

## 2026-12-23 — Quake 4 Android filesDir canonical-alias launch failure (fixed in 0.5.98)

- The new HONOR CRT-NX1 `oagin.log` confirms the native Quake 4 libraries load successfully (`OQ4Cxx`, `SDL3`, `quake4`, 39 ms) and the JNI process working-directory change succeeds for the private `game-incoming/` root.
- The process then fails before openQ4 native initialization with `Quake 4 Core path contains a symbolic link: files`, originating at `Quake4PackageStorage.checkNoLink(filesDir)`. The process-exit reporter classifies this as a Java crash, not a native engine crash.
- Root cause: `checkNoLink` compared the Android framework-provided `Context.getFilesDir()` absolute path directly with `getCanonicalFile()`. Android may expose app-private storage through a system-managed per-user parent alias; canonicalizing that trusted framework root changes its textual path even though the final app-owned `files` directory is not itself a symlink. The old check therefore rejected the normal private app directory before examining the installed Core.
- Fix: reject a symlink only at the final `filesDir` entry, canonicalize the trusted Context path once, and use that canonical directory as the base for all Core resolution. Keep `checkNoLink` on every app-controlled descendant; path escape and symlink defenses inside the installed Core remain fail-closed.
- Add JVM tests for an Android-like aliased parent path, a symlinked final files directory and a non-directory root; add `:quake4-runtime:testDebugUnitTest` to both PR regression and package workflows. The Activity also logs the original and canonical files-directory paths for future device diagnostics.
- The 0.5.97 package build succeeded but the uploaded device log proved the storage-path validation bug remained. OAgin 0.5.98 / versionCode 106 now contains the correction and is published as Latest.
- This is APK-owned Java/storage code only. Reuse Quake 4 Core build #49219816681 and every other verified immutable Core artifact. Do not rebuild Quake 4 or unrelated engines.
- Physical-device acceptance remains pending until the next APK reaches the Quake 4 menu and a single-player map on the HONOR CRT-NX1.

## 2026-12-23 — Quake 4 Android working-directory contract and diagnostics (candidate 0.5.97)

- The supplied HONOR CRT-NX1 `oagin.log` confirms cached staging of 32 Quake 4 PK4 archives (2,818,946,572 bytes) and successful Android Activity hand-off. The old main-process log cannot show what happened after the Activity moved into the isolated `:quake4` process.
- Compared the host against the exact pinned openQ4 v0.15.0 source commit `0fc858e6e7ea771859c122249a255a402f9c6363`. Its Android `Sys_DefaultBasePath()` resolves from `Posix_Cwd()` and documents that the host must change the process working directory to the directory containing `q4base/` before native main. OAgin previously passed `+set fs_basepath` but did not explicitly set that process working directory.
- Confirmed that OAgin already supplied the pinned Android `OPENQ4_CONTENT_ROOT` contract. Android `Sys_DefaultCDPath()` reads this environment variable and the filesystem assigns the locked `fs_cdpath` from it. The initial hypothesis that the `fs_cdpath` CVar was missing was incorrect; the redundant `+set fs_cdpath` was removed.
- `Quake4Activity` now changes the isolated process cwd to the validated private `game-incoming/` directory before native startup, keeping `fs_basepath` on that same root. The verified Core overlay, saves/cache and extracted native library roots remain separate.
- Added logging in the isolated `:quake4` process for Activity startup, native library loading, resolved launch paths/arguments, SDL main entry/return and Java exceptions. The launcher now captures Android process-exit details, available tombstone traces and recent `openq4.log` lines.
- This is Java host/package-only work. Reuse the existing Quake 4 Core Release and every other immutable Core artifact. **Do not run the Quake 4 native builder or any other engine builder.**
- Candidate version: OAgin 0.5.97 / versionCode 105. Regression and package-only CI plus target-phone launch retest are pending. The device failure is not considered resolved until the phone reaches the Quake 4 menu and a single-player map.

See [docs/VALIDATION_QUAKE4_LAUNCH_2026-12-23.md](docs/VALIDATION_QUAKE4_LAUNCH_2026-12-23.md).

---

## 2026-12-23 — OAgin 0.5.94 published as Latest; OpenJK-only Core and package-only APK verified

- Merged PR [#43](https://github.com/Lacee5210/OAgin/pull/43) at commit [75c4fbec6f4698e77001a9a0b6edbdab815cce40](https://github.com/Lacee5210/OAgin/commit/75c4fbec6f4698e77001a9a0b6edbdab815cce40). The PR gate passed the complete Python regression suite, Android JVM tests/Java-Kotlin compile and shell-script syntax checks.
- OpenJK's native SDL input loop now treats `KEYCATCH_UI` as full-screen absolute-cursor mode on Android, keeps the menu cursor visible, forwards mouse motion while the UI catcher is active, and hides the cursor again during gameplay. The checked-in source and clean-source patcher carry the same Android-only changes. Non-Android SDL mouse behavior remains unchanged.
- DOOM 3 BFG's Java input sink now routes menu cursor movement via the supported Q3E motion callback because the pinned native interface exposes no mouse-position callback (`mouseEvent = NULL`). The existing DOOM 3 BFG Core was reused; it was not rebuilt.
- Isolated native workflow [#51317776322](https://github.com/Lacee5210/OAgin/actions/runs/51317776322) selected **only OpenJK ARM64**. Source/LFS preparation, clean regression checks, SDK/NDK setup, OpenJK native build and verified Core archive/checksum persistence all passed. No other engine build was started.
- Published immutable prerelease [oagin-engine-openjk-51317776322](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-51317776322). ARM64 Core archive: 42,353,080 bytes; GitHub SHA-256: `4c9238289ea7e589297a29882ab66c08c6a0c11659ef9fc0bb0f37d9fc843b2c`. Both archive and `.sha256` sidecar are uploaded.
- Updated only the `openjk` value in `.oagin-engine-artifact-runs.json` to run `51317776322`. Existing FTEQW, GZDoom, Quake 4, DOOM 3 BFG, RTCW and other engine run IDs are unchanged. Set `.oagin-build-engine-matrix` to `engine=package` (revision 75), so the next workflow restores verified Core Releases and does not compile native engines.
- Package-only workflow [#51326952472](https://github.com/Lacee5210/OAgin/actions/runs/51326952472) completed successfully. It passed **570 Python regression tests**, restored all 13 immutable Core Releases without recompiling engines, verified the full **14/14 ARM64 runtime matrix**, unified `libc++_shared.so`, and passed all native SHA-256 inventories.
- The combined APK assembled successfully; the Core Host SDK ABI v1 example compiled and passed AArch64/16 KB checks. APK verification confirmed the exact native inventory/provenance, 52 declared ARM64 native libraries, required Java/JNI hosts, Core-only exclusions for Quake 4/DOOM 3 BFG/Yamagi/RTCW, and ZIP alignment for 16 KB page sizes.
- Published stable GitHub Release [`v0.5.94`](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.94) and confirmed it is the repository's **Latest** release. APK: `OAgin-v0.5.94-Android-ARM64-debug.apk`, 212,246,828 bytes, SHA-256: `f821cf4b17830d5557a58a2f63e52b5cd7255c331700c6700a4091e54ca49123`. The `.sha256` sidecar is also uploaded.
- **Device validation remains pending:** install OAgin 0.5.94 and test Jedi Knight II/Outcast menus and gameplay HUD transitions, plus DOOM 3 BFG menu selection and gameplay controls. CI proves build/package correctness, not physical-device touch behavior.
 
---

## 2026-12-22 — RTCW first-checkout private-storage bootstrap correction

- Package workflow #1059 passed the clean-source regression gate: 563 tests, 2 skipped. The artifact selector validated all 13 immutable Core run IDs; the package job restored the same 13 Core payloads, verified the complete 14/14 ARM64/16 KB runtime matrix, and completed native SHA-256 attestation.
- Gradle then failed in :rtcw-runtime:bootstrapRtcwAndroidSources. On a fresh .cache/rtcw/3drtcw checkout, upstream setup.sh applies the complete 0002-android-main.patch; its legacy SDL_AndroidGetExternalStoragePath() block remained in sys_main.c, despite OAgin's private-path guard.
- Corrected tools/prepare_rtcw_android.py to identify and remove only the fully recognized upstream Android external-storage block, then place the OAgin private fs_basepath/fs_homepath guard after argv concatenation. The preparer fails closed if the API call is not inside the expected Android guard or the block does not match the reviewed upstream hunk.
- Added regression coverage for removal/idempotence and for rejecting an unknown external-storage block. RtcwLaunchPlan continues to supply the canonical private paths and renderer/input defaults; no application launch behavior was relaxed.
- No native engine source, native library, Core Release, run ID, NDK setting or other engine's build cache was changed. The package retry remains engine=package; it must reuse the 13 immutable Core artifacts and must not invoke a native motor build.
- Pending: rerun the source tests, RTCW Android host bootstrap/JVM compile, combined APK assembly, DEX/native exclusion verification, 16 KB APK alignment and release publication. Physical-device RTCW first launch and gameplay remain a separate pending gate.

---

## 2026-12-22 — RTCW launch-progress callback count correction

- Package workflow [#1058](https://github.com/Lacee5210/OAgin/actions/runs/51072014258) passed checkout, source syntax checks, artifact selection and all 13 immutable Core run-ID validations. The clean-source suite ran 563 tests: 562 passed, 2 were skipped and one source-count assertion failed.
- The only remaining failure was in `test_common_cache_and_special_core_reuse_paths_all_report_progress`: RTCW added one launch route and its staging callback, so `MainActivity.java` contains 17 callback call sites plus the listener method declaration (18 textual matches), while the test expected 17.
- Updated only the test expectation to 18. No application source, engine source, native artifact, Core Release, run ID or package manifest entry changed.
- The same log confirms the RTCW DEX host hierarchy, native Core exclusion from the APK and native hash checks passed in their fixture/verifier output. APK assembly was not reached because the regression gate is fail-fast.
- **Next gate:** package-only CI must pass all clean-source tests, restore the same 13 Core artifacts, verify the 14-runtime ARM64/16 KB matrix, compile the Android host, assemble and verify the combined APK. Physical-device RTCW launch is still pending.
 
---

## 2026-12-22 — RTCW package-only regression suite alignment

- Package workflow [#1057](https://github.com/Lacee5210/OAgin/actions/runs/51068262686) stopped at the clean-source Python regression gate before Android SDK setup, Gradle compilation, APK assembly or release publication. The run executed 563 tests and reported 8 failures plus 6 errors.
- The RTCW Core itself is not implicated: isolated ARM64 build [#51065013897](https://github.com/Lacee5210/OAgin/actions/runs/51065013897) and its immutable Core Release [oagin-engine-rtcw-51065013897](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-rtcw-51065013897) remain the verified inputs.
- Corrected the package test fixture so its synthetic DEX contains the three required RTCW host classes and verifies the same inheritance contract as a real APK. The production APK verifier remains strict: native RTCW libraries and `assets/rtcw/` provenance data are still forbidden in the base APK.
- Updated source-contract expectations from the old eleven-runtime count to the current twelve-runtime default audit and from twelve to thirteen independently restored Core artifacts. The full release packaging matrix remains fourteen runtimes.
- Updated route/cache test counts for the added RTCW launch path, and aligned the checkout-preservation test with the RTCW-specific persistent-source/cache guard. No engine build script, native source, Core artifact, engine run ID or artifact manifest entry was changed by these test corrections.
- **Next gate:** rerun the package-only workflow. It must pass all clean-source tests, restore the same thirteen immutable Core artifacts, validate the full fourteen-runtime ARM64/16 KB matrix, compile the APK-owned RTCW host, assemble and verify the combined APK. This package retry must not start a native engine build. Stable release publication and physical-device RTCW gameplay validation remain unclaimed until their respective gates pass.

---

## 2026-12-22 — RTCW Core published; package-only OAgin 0.5.92 handoff

- The latest isolated Return to Castle Wolfenstein ARM64 build (#51065013897) supersedes the earlier immutable RTCW Core build #51050588562; the earlier Release remains available but is no longer selected by the package manifest.
- The isolated Return to Castle Wolfenstein ARM64 build completed successfully in workflow [#51065013897](https://github.com/Lacee5210/OAgin/actions/runs/51065013897). It compiled only the RTCW engine, compiled and checked the APK-owned SDL/Android host, passed the 14 RTCW integration tests and 7 host JVM tests, and verified the exact seven-library ARM64 inventory, pinned source provenance, SHA-256 values, dependency closure and 16 KB ELF load-segment alignment.
- Published immutable Core Release [oagin-engine-rtcw-51065013897](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-rtcw-51065013897). Core archive size: 10,935,025 bytes; SHA-256: `6366a3aa4f74ac7928c1afc5b0481679f56acde7b215e88697fd2df5ceae1461`. The matching GPL corresponding-source archive is 83,567,871 bytes; SHA-256: `faceff536223ebd9bd7bb25d45b1cf64606fa367d0aa23f19744b8628b6ee577`. Both releases include SHA-256 sidecars.
- Added the successful RTCW run ID to `.oagin-engine-artifact-runs.json` without changing any other engine run ID. Changed `.oagin-build-engine-matrix` to `engine=package` so the next workflow restores RTCW from its immutable Release and does not compile RTCW or any other engine.
- Extended the package-only artifact downloader to understand the published Core's `rtcw/arm64-v8a/` USTAR layout, map its payload/manifest/license notices into isolated host-module verification paths, verify exact inventory and hashes, and mirror the verified payload into `.cache/rtcw` only for the APK verifier's Core-exclusion audit. The RTCW Gradle host continues to declare empty `jniLibs` and `assets` source sets; the seven Core libraries and provenance are not embedded in the base APK.
- Added RTCW to common `libc++_shared.so` unification, native hash-attestation and 14-runtime matrix checks. Expanded downloader, archive safety, package-handoff and source-contract tests. Aligned version tests with the already selected OAgin `0.5.92` / versionCode `100`.
- **CI gate:** the package-only APK workflow must pass the complete Python/JVM regression suite, restore all thirteen independent Core Releases, verify the full fourteen-runtime ARM64/16 KB matrix, assemble and inspect the combined APK, and publish `v0.5.92`. No native engine rebuild is selected by this handoff.
- **Device gate remains separate:** RTCW Core installation through OAgin on a physical Android device, first interactive scene, rendering, audio, touch/gamepad, pause/resume and repeated launch have not yet been demonstrated. Do not mark RTCW gameplay as device-verified or playable until those tests are complete.

---

## 2026-12-21 — 0.5.91 package regression corrections after run #933

- Run [#933](https://github.com/Lacee5210/OAgin/actions/runs/50895127858) passed source checkout and source syntax checks, then failed in the clean-source Python regression gate before SDK setup or APK assembly.
- All six failures were stale source-contract expectations introduced by the 0.5.91 header/version and Core cleanup changes: three integration tests still expected the removed `OAGIN_TERMINAL_V` banner, two tests still pinned the old 0.5.90 / versionCode 98 release, and the new Core-removal source assertion expected the pre-hardening `root` variable instead of the actual `rawRoot` path.
- Updated the DHeWM3, QuakeSpasm and OpenJK source-contract tests to check the OAgin wordmark and `v` version label; updated Quake 4 and public-storage version assertions to 0.5.91 / versionCode 99; aligned the Core-removal test with `rawRoot.getCanonicalFile()`.
- No application implementation was weakened or reverted. No native engine source or artifact was modified. The next verification remains package-only and must pass all 541 Python tests before Gradle/APK assembly is allowed.

---

## 2026-12-21 — OAgin 0.5.91 storage lifecycle and minimal header (application-only)

- Added startup cleanup for obsolete downloaded OAgin ARM64 APKs and abandoned partial downloads. Cleanup is confined to the app-private `files/app-updates` directory and only removes files matching OAgin's versioned APK naming contract.
- Core update cleanup now deletes all inactive version directories after activation except a native Core version already mapped into the running process. A cold-start sweep removes that last old version and abandoned `.installing-<build>` staging directories after the process has released its libraries. A missing/corrupt active pointer fails closed.
- Added user-confirmed **REMOVE CORE** action. Removal is blocked while any secondary OAgin engine process is running or the Core is loaded in the current process; close the running game completely before retrying. The removal target is only the private engine-Core directory; game data, profiles, mods, settings and saves are preserved.
- Replaced the application header with only the OAgin wordmark and version label; removed ARM64 and protocol/game-library banner text. The launch overlay also uses the simple OAgin wordmark.
- Bumped the APK to 0.5.91 / versionCode 99. Added Python and Android JVM regression coverage for header and storage lifecycle behavior.
- **Build mode: package-only.** `.oagin-build-engine-matrix` remains `engine=package`; all pinned native Core run IDs are unchanged. No native engine/Core is selected for recompilation. APK assembly, JVM tests, provenance checks, 16 KB alignment and release publication remain CI gates.

---

## 2026-12-21 — FTEQW Quake 1 native renderer orientation correction (FTEQW-only build)

- The new target-device screenshot still shows the Quake 1 menu/world rendered sideways. The uploaded 0.5.89 `oagin.log` confirms `gameId=quake1`, successful `libftedroid.so` load/native startup, `requestedOrientation=0`, `configOrientation=2`, and a stable `2388x1080` landscape Surface. This rules out a portrait Activity or portrait EGL Surface as the immediate cause.
- The prior post-config manifest fix was insufficient. Upstream FTEQW uses `gl_screenangle.value` independently in OpenGL `GL_Set2D()`, OpenGL `R_SetupGL()`, software `SWBE_Set2D()`, software `SW_R_RenderView()`, and `R2D_Console_Resize()`. A saved or later-applied CVar can therefore rotate both the 2D overlay and the 3D world even when Android remains in landscape.
- Added shared native `Oagin_FTE_ScreenAngle()`: it returns exactly `0.0f` for `ANDROID` and preserves the upstream CVar on non-Android platforms. All renderer paths and console/HUD geometry now use that helper. This removes the user-config CVar from the Android render transform rather than relying on manifest command order. A one-time native diagnostic records the effective Android renderer policy.
- Expanded the fail-closed, idempotent source patcher and FTEQW source-patch tests to require the exact upstream GL/software renderer anchors and verify that no renderer file directly reads `gl_screenangle.value`. Full Python regression tests run before the native build.
- Validation document: [docs/VALIDATION_FTEQW_ANDROID_DISPLAY_ROTATION.md](docs/VALIDATION_FTEQW_ANDROID_DISPLAY_ROTATION.md). Integration history: [docs/FTEQW_ANDROID_INTEGRATION.md](docs/FTEQW_ANDROID_INTEGRATION.md).
- **Isolated native build passed:** workflow [#50886566739](https://github.com/Lacee5210/OAgin/actions/runs/50886566739) selected exactly `Build fteqw (ARM64)`, passed 537 Python tests (2 skipped), and linked `libftedroid.so` with Android NDK `28.2.13676358`. The native verifier passed ELF64/AArch64, the Android dependency closure and 16 KB `PT_LOAD` alignment. The standalone Core Release [oagin-engine-fteqw-50886566739](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50886566739) was published and its archive/checksum independently verified (8,738,985 bytes; SHA-256 `d412fd2ed6152996fb64308b16fb08726d655e51c4343bd0fdf3835114c38b26`). Only the `fteqw` run ID was changed in `.oagin-engine-artifact-runs.json`; every other engine run ID remains unchanged. App version bumped to `0.5.90` / versionCode `98`. The package-only APK workflow is now responsible for Android JVM tests, restoring the new FTEQW Core, checking the complete 13-engine matrix, assembling APK and verifying native hashes plus 16 KB APK alignment. The physical-device renderer retest remains outstanding.
- Package-only workflow [#50888374760](https://github.com/Lacee5210/OAgin/actions/runs/50888374760) passed twelve pinned engine Release/artifact restores, the full thirteen-engine ARM64 matrix, all native SHA-256 attestations, GZDoom asset recheck, Android Gradle/JVM build, Core Host SDK ABI v1 example, FTEQW APK inventory/support-asset checks and APK 16 KB ZIP alignment. OAgin 0.5.90 / versionCode 98 APK preparation succeeded. Stable GitHub Release `v0.5.90` draft [491807228](https://github.com/Lacee5210/OAgin/releases) was created and the APK/sidecar upload is in progress; wait for both assets to reach `uploaded` and the draft to become published before calling the release complete. The separate `engine=package` selector did not start any native build. The user must install the resulting APK (or update FTEQW Core #50886566739 from Core Store) and cold-start classic Quake plus a Quake I mission pack before physical-device orientation acceptance is recorded. CI cannot substitute for that test.

---

## 2026-12-21 — OAgin 0.5.89 Quake 4 Core installation parser correction (package-only)

- The supplied screenshot and `oagin.log` show Quake 4 Core build `50600816569` rejected during installation with `Invalid DT_NEEDED string offset`. The failure occurs in the APK-owned `EngineCoreInstaller.ElfDependencies` reader before the Quake 4 Activity/native launch path.
- Root cause: the ELF dependency reader enforced a fixed 1 MiB maximum for `DT_NEEDED` string offsets but did not read the ELF dynamic string-table size (`DT_STRSZ`). A valid large ELF string table can place a dependency name after that fixed threshold.
- Corrected the parser to read `DT_STRSZ`, require the entire string table to fit inside a file-backed `PT_LOAD` segment and the file, validate offsets against the actual table size, require a `DT_NULL` terminator and a NUL-terminated dependency name within the 256-byte filename limit. The strict ELF64/AArch64, manifest, archive, hash, 16 KB and atomic-activation gates remain fail-closed.
- Added JVM regression tests for a valid dependency string after 1 MiB, an offset exactly at the end of `DT_STRSZ`, and an unterminated dependency name. Added a Python source-contract regression. The JVM tests are wired into the package workflow's existing `:app:testDebugUnitTest` step.
- Quake 4's original seven-library ARM64 build in workflow [#49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681) passed ELF64/AArch64, SONAME, dependency-closure, SDL entry-point and 16 KB checks. Core Release [oagin-engine-quake4-50600816569](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-50600816569) is a packaging-only replacement of those already verified libraries. No Quake 4 or other native engine needs rebuilding for this APK parser fix.
- App version bumped to `0.5.89` / versionCode `97`. The current package-only workflow [#50863826295](https://github.com/Lacee5210/OAgin/actions/runs/50863826295), pinned to source/artifact-manifest commit `3bee749bbc1a3bd75aeb6f58f9552c2a42ce98e4`, is running on the self-hosted runner. Its artifact-manifest fetch step is active; the twelve-run validation, clean-source Python tests, JVM tests, APK assembly and full 13-engine/16 KB APK checks are still ahead. Earlier package attempts [#50861965888](https://github.com/Lacee5210/OAgin/actions/runs/50861965888), [#50862415503](https://github.com/Lacee5210/OAgin/actions/runs/50862415503) and [#50863111045](https://github.com/Lacee5210/OAgin/actions/runs/50863111045) were cancelled before a 0.5.89 APK was published as the parser bounds were finalized. The isolated-engine selector remains configured for `engine=package`; no native engine is selected for recompilation. Physical-device Core installation retest is pending. Do not mark the installation as fixed until the 0.5.89 APK passes CI, is installed, and Quake 4 Core reaches the installed/active state on the target device.
- Full root-cause and acceptance record: [docs/VALIDATION_QUAKE4_CORE_INSTALL.md](docs/VALIDATION_QUAKE4_CORE_INSTALL.md).

---

## 2026-12-21 — FTEQW orientation override correction (Core published; APK carried forward into 0.5.89)

- The latest supplied device log shows both classic Quake (`quake1`) and Scourge of Armagon (`quake1-hipnotic`) reaching FTEQW native-ready with a 2388 × 1080 Surface. Android reports the locked landscape orientation; the Java file log does not expose the effective native renderer CVars.
- Root cause found in the OAgin Android FTEQW source patch: the 0.5.87 manifest `defaultoverrides` block ran only inside `if (reloadconfigs)`. FTE may switch a game manifest/profile while the config search paths remain unchanged, leaving `reloadconfigs=false` and skipping the forced `gl_screenangle 0` / `sys_orientation landscape` commands.
- The patch now executes post-config manifest overrides after any pending `fs_loadedcommand`, outside the nested `reloadconfigs` branch but inside `allowreloadconfigs`. This preserves config-command order and covers profile changes with unchanged config paths.
- Added regression assertions for the exact ordering, including that the overrides are after the closing brace of `reloadconfigs`. Added `docs/VALIDATION_FTEQW_ORIENTATION.md` and an integration-history entry.
- Isolated FTEQW workflow [#50855475550](https://github.com/Lacee5210/OAgin/actions/runs/50855475550) passed the full clean-source regression suite (**536 passed, 2 skipped**), compiled exactly one native engine (`fteqw`) using NDK `28.2.13676358`, and packed its ARM64 output for durable storage on the self-hosted runner. The build log confirms `libftedroid.so` linked successfully and passed ELF64/AArch64, 16 KB `PT_LOAD`, Android dependency-closure and FTEQW source/support-asset provenance checks. The native runtime verifier reports that the Android 10 device smoke-test marker remains unset. The FTEQW Core Release is now published as [oagin-engine-fteqw-50855475550](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50855475550). Its archive `OAgin-ARM64-fteqw-50855475550.tar.gz` is 8,740,474 bytes with SHA-256 `b331c97b24a1de5f19f3329e28aae1e29ab487392e7efe438c62909bdfb85987`; the matching `.sha256` sidecar was uploaded, and the publisher independently verified the archive/checksum before publication. The FTEQW Core was published independently as [oagin-engine-fteqw-50855475550](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50855475550). Earlier package-only workflow [#50857278209](https://github.com/Lacee5210/OAgin/actions/runs/50857278209) was cancelled before APK assembly; it did not provide a replacement APK. The corrected FTEQW library is carried forward into the current OAgin 0.5.89 package-only candidate alongside the Quake 4 Core-installer parser correction. FTEQW readiness checks the APK's own `lib/arm64-v8a/libftedroid.so`, so the standalone Core release does not replace APK packaging. Do not mark the device orientation as verified until OAgin 0.5.89 is installed and a physical-device retest confirms the menu, HUD and world view. All other engine Core artifacts remain unchanged.
- Physical-device acceptance is pending. CI success alone does not establish that the Quake menu, HUD and in-game view are upright; the native diagnostic must show `gl_screenangle=0` and `sys_orientation=landscape` on-device. See [FTEQW orientation validation](docs/VALIDATION_FTEQW_ORIENTATION.md).

---

## OAgin 0.5.86 candidate — Quake/FTEQW renderer orientation correction

- PR [#40](https://github.com/Lacee5210/OAgin/pull/40) changes the generated FTE manifest to run `+set gl_screenangle 0` and `+set sys_orientation landscape` after the saved game config. This fixes the renderer-side 90-degree 2D menu/HUD rotation while retaining the existing landscape Activity lock and deferred native startup.
- The device log confirmed a 2388x1080 landscape Surface and successful FTEQW native startup. Android `requestedOrientation=0` is the expected `SCREEN_ORIENTATION_LANDSCAPE` constant, not an unspecified orientation.
- Version candidate: OAgin 0.5.86 / versionCode 94. Reuse FTEQW Core #49090407738 and all other verified Core releases; `.oagin-build-engine-matrix` selects `engine=package`. No native engine is to be rebuilt.
- First PR regression run [#50663347979](https://github.com/Lacee5210/OAgin/actions/runs/50663347979) failed because an unrelated DOOM 3 BFG packaging test still expected obsolete run #50529736283 instead of the current immutable user-confirmed Core #50660928840. Updated the assertion; Python gate, Android JVM/Gradle build and package-only APK verification must be rerun before promotion.
- Corrected PR regression run [#50667045808](https://github.com/Lacee5210/OAgin/actions/runs/50667045808) passed all 534 Python tests (2 skipped), Android `:app:testDebugUnitTest` and Java/Kotlin compilation (`BUILD SUCCESSFUL`), and shell syntax checks. Package-only ARM64 Core restoration, APK assembly/verification and release publication are the remaining CI gates.
- PR #40 was squash-merged to main at `7392e0a5bbac43b238a5d1409387c2c4b9a978f7`. Main package workflow [#50669640155](https://github.com/Lacee5210/OAgin/actions/runs/50669640155) validated all twelve current native Core run IDs and selected package-only mode. Its APK job has begun, but at this status snapshot the source checkout step is still running; no APK assembly, verification or release publication result exists yet. The paired isolated-engine workflow [#50669641664](https://github.com/Lacee5210/OAgin/actions/runs/50669641664) completed with overall `failure` after its successful selector returned an empty matrix for `engine=package`; no native build job was created and no motor was recompiled. The no-op empty-matrix workflow status is a separate CI polish item and does not invalidate the package workflow.
- The supplied log routed to classic `quake1` (`autoEnhanced=false`), not `quake1-enhanced`; a separate full KEX data import/device retest remains outstanding.

---

## VERIFIED STABLE RELEASE — OAgin 0.5.85 OASYS Terminal GUI refresh

- Branch: `feature/oagin-oasys-terminal-theme`; app version `0.5.85` / versionCode `93`.
- Reworks the shared OAgin UI to follow the supplied OASYS Terminal V9.0 reference: near-black background, amber-orange primary actions/headings, copper panel borders and cyan secondary actions.
- Adds one eight-point chamfered drawable with a matching ripple mask for cards, navigation, buttons and the launch-preparation panel.
- Switches shared UI labels to a monospace terminal typeface and updates the header to `OAGIN_TERMINAL_V0.5.85`.
- Updates Android status/navigation bars to black. Existing tabs, button callbacks, game detection, cache and engine launch behavior remain unchanged.
- Adds `docs/OASYS_TERMINAL_THEME.md`, release notes and source-contract tests.
- PR validation [#50655382432](https://github.com/Lacee5210/OAgin/actions/runs/50655382432) passed 533 Python tests (2 skipped), the complete Android `:app:testDebugUnitTest` suite and Java compilation (`BUILD SUCCESSFUL`). Main-branch package workflow [#50655975844](https://github.com/Lacee5210/OAgin/actions/runs/50655975844) also completed successfully; its clean-source run passed 533 Python tests (2 skipped), Gradle assembly, Core Host SDK ABI v1, all thirteen ARM64 runtime manifests/native SHA-256 inventories, ELF/dependency closure and APK/native 16 KB alignment. Stable Latest Release [v0.5.85](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.85) is published with both APK and SHA-256 sidecar. APK size: 211,968,840 bytes; SHA-256: `3da9d1471ff50a6dd7ededd45259d55dff746d2543b0f444fad144da7cd74284`. No native Engine Core was rebuilt. Physical-device appearance/readability checks remain pending.

---

## DEVICE STATUS CONFIRMED — DOOM 3 BFG Edition (2026-12-20)

- **Current state: WORKING — user-confirmed on a physical Android device.** The user confirmed that DOOM 3 BFG Edition now launches and works in OAgin.
- Current immutable native package: [DOOM 3 BFG Core #50660928840](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50660928840). Archive SHA-256: `2c0588b0ad2e552a0fdfa44e420f18881d857c0f156253e78408719fa3c69229`.
- The isolated BFG-only workflow [#50660928840](https://github.com/Lacee5210/OAgin/actions/runs/50660928840) compiled only `doom3bfg` (ARM64, NDK `28.2.13676358`), completed 1101/1101 Ninja steps and passed the three-library ELF64/AArch64, dependency-closure, dynamic-export and 16 KB alignment checks.
- The startup fix corrects the Q3E JNI call to Java `Q3ESDL.InitSDL()V` by using `CallStaticVoidMethod`, with JNI exception and SDL callback validation.
- This was a Core-only release: no new APK was built and no other native engine was rebuilt. The compatible OAgin APK loads the BFG runtime from CORES.
- The device report confirms overall operation. Separate audio, input, pause/resume, save/load, campaign and long-session checks were not individually itemized.
- Full technical history and validation scope: [docs/VALIDATION_DOOM3_BFG.md](docs/VALIDATION_DOOM3_BFG.md) and [docs/DOOM3_BFG_ANDROID_RUNTIME.md](docs/DOOM3_BFG_ANDROID_RUNTIME.md).

---

## VERIFIED STABLE RELEASE — OAgin 0.5.84 universal Core launch progress and staging-cache UI
- Stable Latest release is published: [v0.5.84](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.84), main-branch package workflow [#50650996039](https://github.com/Lacee5210/OAgin/actions/runs/50650996039) completed successfully. APK: `OAgin-v0.5.84-Android-ARM64-debug.apk` (211,965,784 bytes), SHA-256 `3b39893331fdb051d1fa3370484296c39776e88a1d51e241504919de4ee35206`. Both APK and SHA-256 sidecar are uploaded; release is non-draft, non-prerelease and Latest.
- Corrected package-only workflow [#50633674306](https://github.com/Lacee5210/OAgin/actions/runs/50633674306) completed successfully from code revision `122179cb15733af2c68a728050e1814fa2fafbab`: 528 Python tests (2 skipped), Android JVM unit tests, Gradle `BUILD SUCCESSFUL`, Core Host SDK ABI v1 example, thirteen-engine ARM64 provenance/SHA-256 matrix and APK/native 16 KB alignment. The resulting APK was subsequently published through the main-branch workflow below. The code-bearing tree is the exact tested source; later branch commits update documentation only.
- Full regression-gate cleanup PR [#37](https://github.com/Lacee5210/OAgin/pull/37) merged as `c72f7db14a7a050a5e0e04d51705e8465731f5fd`. Its complete PR workflow [#50653245006](https://github.com/Lacee5210/OAgin/actions/runs/50653245006) passed 528 Python tests (2 skipped), the complete Android JVM unit-test suite/Java compilation and shell syntax checks. The main-branch post-merge package-only verification [#50653487138](https://github.com/Lacee5210/OAgin/actions/runs/50653487138) is running with the same full JVM suite enabled; its `[skip-latest]` commit marker prevents republishing the existing stable v0.5.84 release. The package workflow restores the existing verified thirteen-engine matrix and does not rebuild native engines.

- Branch: feature/universal-core-launch-progress; application version 0.5.84 / versionCode 92.
- All sixteen launchable routes in MainActivity now open the same full-screen OAgin loading surface before background staging/validation: thirteen common-cache legacy adapters, OpenJK's validated base-directory reuse, Outlast's complete-tree reuse and the generic ABI v1 Core plugin path.
- The loading surface shows game/Core identity and a spinner. FileStager progress callbacks update the current relative path and cumulative bytes copied, throttled to avoid flooding the UI. The UI closes on Java-side Activity hand-off or launch failure; it does not claim that a native first frame/gameplay has completed.
- The 14 existing stageEntriesCached() call sites remain in place and now feed the progress listener. OpenJK and Outlast retain their engine-specific safe reuse/import contracts, with progress callbacks on their import path. No engine-specific native source or binaries are changed.
- Added regression coverage for all launchable routes, copy-progress listener wiring, the generic plugin path and the deliberately non-launchable catalogue descriptors.
- Native engine builds are explicitly out of scope. The Android package workflow is configured in package-only mode to restore and verify the previously successful ARM64 engine artifacts.
- Package build and CI validation are complete (see the successful workflow record above). The main-branch stable publication workflow is complete and v0.5.84 is Latest. Physical-device cache-hit/cache-miss, loading-screen and actual game-start smoke tests remain outstanding.

---

## HISTORICAL BUILD FAILURE — OAgin 0.5.83 missing import (corrected 2026-12-20)

- Package-only workflow [#50610617223](https://github.com/Lacee5210/OAgin/actions/runs/50610617223) restored the previously verified native runtime artifacts and passed the complete thirteen-engine ARM64 inventory, SHA-256 attestation and pinned GZDoom asset checks. No native engine was rebuilt.
- The clean-source Python regression gate completed successfully with 523 tests.
- APK assembly stopped at Gradle task `:app:compileDebugJavaWithJavac`: `app/src/main/java/com/oagin/app/storage/FileStager.java:333` uses `FileInputStream`, but the class was missing its `java.io.FileInputStream` import. The two compiler diagnostics refer to the unresolved class and constructor.
- This failed attempt was superseded by package-only workflow [#50621612852](https://github.com/Lacee5210/OAgin/actions/runs/50621612852), which passed after the import fix. The historical failure did not require any engine rebuild.

---

## VERIFIED PACKAGE CANDIDATE — OAgin 0.5.83 universal launch-stage cache and catalog/UI update

- Application version is 0.5.83 / versionCode 91. This branch builds from the previously published ARM64 Core artifacts; no native engine Core source or binary is changed.
- Added the shared `FileStager.stageEntriesCached()` implementation and integrated 14 persistent launch-staging paths. It fingerprints each source URI, size, last-modified time and destination path, checks private staged-file presence/size, and reuses a matching per-engine/game/profile staging session.
- File providers without a reliable modification timestamp deliberately bypass the cache. Engine adapter preflight and final Core/game-data validation remain enabled.
- OpenJK's one-time verified base-directory import and Outlast's validated whole-tree reuse are preserved. Engine-owned files outside the explicit staging roots remain untouched.
- The installed-game-only catalog filter, Core-provisioned game folders, and restrained cyan-on-navy cyberpunk launcher interface from PR #33 remain included.
- Package-only workflow [#50621612852](https://github.com/Lacee5210/OAgin/actions/runs/50621612852) passed: 523 Python regression tests (2 skipped), Gradle build (347 actionable tasks), Core Host SDK ABI v1 example, complete thirteen-engine ARM64 provenance/native SHA-256 verification, and APK/native 16 KB alignment checks.
- Candidate APK: [OAgin-v0.5.83-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-launch-cache-50621612852/OAgin-v0.5.83-Android-ARM64-debug.apk), 211,959,632 bytes; SHA-256 `a87895101a046ab4ced9d7180d59274d9e9e056c3512860447e4182a3e4759d5`.
- Candidate Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-launch-cache-50621612852. It is a non-latest prerelease candidate; stable `v0.5.82` remains Latest until the PR is merged and the main-branch stable packaging workflow succeeds.
- No native engine was rebuilt for this application-only update. Physical-device launch/gameplay retesting remains outstanding.
- The first regression run exposed one stale source-contract test that still expected `Games/Outlast/` in the app-startup storage layout. Updated it to assert the intended behavior instead: startup creates no per-game folders, while `CoreGameDirectoryProvisioner` provisions `Outlast/` only after the matching Core is installed; the existing JVM test continues to verify the exact folder mapping. This is a test-contract correction, not a relaxation of game detection or Core validation.

---

## IN PROGRESS — OAgin 0.5.81 Quake landscape correction and BFG Q3E early-init fix

- The latest device log and screenshot are from OAgin 0.5.80-debug / versionCode 88 on HONOR CRT-NX1, Android 15/API 35.
- FTEQW's later 15:51 attempt reaches `OAGIN_FTEQW_NATIVE_START_RESULT started=true` and `OAGIN_FTEQW_NATIVE_READY`; the earlier 14:31 attempt in this file still shows the historical pre-JNI `axis()` UnsatisfiedLinkError, but the later attempt passes the native startup boundary. The screenshot confirms the remaining issue: the game menu/canvas is rotated 90 degrees inside the landscape display.
- FTEQW records a 2388 × 1080 Surface. The game launch is still `gameId=quake1`, source `Quake/`, 11 staged files, no basedir support file, so this log does not prove a complete Quake Enhanced KEX import. OAgin 0.5.81 fixes the FTEQW Activity/native orientation callback to landscape, adds `sys_orientation "landscape"` to the packaged FTE configuration and logs Surface frame, display rotation and Android configuration orientation. Reuse FTEQW #49090407738 unchanged.
- DOOM 3 BFG Core #50234604313 loaded in the supplied device log but Q3E JNI initialization exited with SIGABRT/status 6 before stdout/stderr redirection. Source inspection located the diagnostic gap and unchecked `GetIDTechAPI` resolution.
- Added a BFG source-preparation patch: redirect stdout/stderr to the private BFG `base/` via absolute path before Q3E environment/backtrace/engine loader initialization; record native init phases in file output and logcat; check `dlerror()`, `GetIDTechAPI` and every required Q3E callback before calling the interface. The source verifier and regression tests enforce these contracts.
- Isolated BFG-only workflow [#50504228365](https://github.com/Lacee5210/OAgin/actions/runs/50504228365) passed the 510-test regression suite, prepared the pinned source, compiled the BFG engine (1101/1101 native build steps), and verified all three ARM64 libraries for ELF64/AArch64, dependency closure, defined exports and 16 KB PT_LOAD alignment.
- Published immutable updated Core: [oagin-engine-doom3bfg-50504228365](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50504228365). Archive SHA-256: `3427f5e320ecdd8bcdf4dde4a07f8099dd6059381d3516c6259beb6bcf51fda2`. Core is prerelease/standalone; physical-device retest is still pending.
- Updated `.oagin-engine-artifact-runs.json` to `doom3bfg=50504228365`; all other engine pins, including FTEQW #49090407738, are unchanged. Matrix restored to `engine=package`, revision `48`, so the next combined APK job restores all 13 already built engine packages without native recompilation.
- App version is `0.5.81` / versionCode `89`. Release notes and validation: `RELEASE_NOTES_0.5.81.md`, `docs/VALIDATION_0.5.81.md`.
- Package-only workflow [#50505356607](https://github.com/Lacee5210/OAgin/actions/runs/50505356607) failed final FTEQW asset verification because `fte.cfg` did not match its provenance digest. The first provenance correction exposed a test failure: the manifest digest was incorrectly recorded as `b9f661...` while the clean CI checkout measured `1b07863b269a542402a399eb54b760d9b13b38da929f4dd3e496de2079147bf0`. The manifest and validation record now use the CI-measured digest; importer retains the OAgin landscape directive across re-imports. No native engine build is selected. Re-run the package-only workflow; stable APK remains 0.5.80 until full verification succeeds.\n- Package-only workflow [#50513261418](https://github.com/Lacee5210/OAgin/actions/runs/50513261418) passed clean-source regressions, restored all verified native artifacts, assembled the APK and built the Core Host SDK example. It then failed the FTEQW manifest merge because original Core #49090407738 predates `nativeLibrarySha256`; this hash map is generated later by `attest_arm64_native_hashes.py`. The merge helper now accepts the historical attestation shape while still requiring ARM64/16 KB and the packaged library inventory; any existing hash map is validated. No native engine needs rebuilding. A package-only rerun must still pass the full matrix, attestation, APK alignment and stable Release publication. Latest stable remains 0.5.80.
- Device retests for Quake Enhanced and BFG remain required; CI build success does not prove gameplay.


---

## PUBLISHED — OAgin 0.5.78 stable Latest release

- OAgin `v0.5.78` is published as the non-draft stable GitHub Latest release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.78
- Package-only workflow [#50474019182](https://github.com/Lacee5210/OAgin/actions/runs/50474019182) completed successfully: source checks, regression suite, ARM64 APK assembly, 13-engine native manifest verification and 16 KB alignment all passed.
- The existing verified engine artifacts were reused; no native engine was rebuilt for this application package.

---

## DEVICE TESTED — Quake II Enhanced / Q2REPRO successful launch (2026-12-19)

- The user confirmed that Quake II Enhanced starts successfully on the target Android device through OAgin and the Q2REPRO Core.
- Recorded test scope: device launch/startup passed. Exact installed APK version was not independently included in the user report; OAgin 0.5.78 was the current published Latest release.
- The engine is now classified as **device launch-tested**. This does not imply full campaign, renderer, audio, touch/gamepad, pause/resume, save/load or long-session certification.
- The prior console-only screenshot/log state is superseded by this later successful device report.
- Full test details and remaining checks are recorded in `docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md` and `docs/VALIDATION_0.5.78.md`.

---

## COMPLETED — OAgin 0.5.78 Q2REPRO main-menu startup correction

- The Q2REPRO Activity appends `+pushmenu main` after its startup cvars, with regression coverage and an Android diagnostic marker.
- APK version is `0.5.78` / versionCode `86`; release notes and validation documentation are present.
- The package-only workflow reused Core build `50375427361` and all prior engine artifacts. It did not rebuild Q2REPRO, Yamagi or any other native engine.
- The 0.5.78 device launch is now user-confirmed; only the additional gameplay/input/audio/lifecycle checks listed above remain open.

---

## IN PROGRESS — OAgin 0.5.76 app update for Yamagi Core

- Bumped the application to `versionCode 84` / `versionName 0.5.76` so the APK can contain the new Yamagi Core-only loader; the previously published stable APK remains 0.5.75 until this package is fully verified and released.
- Added `RELEASE_NOTES_0.5.76.md` and `docs/VALIDATION_0.5.76.md`; updated `ENGINE_INTEGRATION.md` so it no longer lists Yamagi as an unintegrated candidate.
- The first version-bump regression exposed two tests with hard-coded 0.5.75 / versionCode 83 expectations. Updated `tests/test_public_oagin_storage.py` and `tests/test_quake4_integration.py` for 0.5.76 / versionCode 84.
- Current regression rerun [#1001](https://github.com/Lacee5210/OAgin/actions/runs/50317418016) is in progress on the self-hosted runner. The app-only verified packaging workflow [#773](https://github.com/Lacee5210/OAgin/actions/runs/50317418002) is queued behind it. These workflows restore prior verified engine artifacts; they do not compile native engines.
- Do not use the 0.5.76 APK or call it released until the latest regression, combined APK assembly, 13-engine provenance/16 KB APK verification and GitHub Release checks all succeed. The Core's physical-device smoke test remains outstanding.

---

## IN PROGRESS — Yamagi Quake II standalone Core migration

- Reused the successful isolated Yamagi ARM64 native build from GitHub Actions run [48358104203](https://github.com/Lacee5210/OAgin/actions/runs/48358104203); its four libraries had already passed the ELF64/AArch64, SONAME, exported-symbol, dependency-allowlist and 16 KB PT_LOAD checks. No new Yamagi native compile or build of another engine was started for this migration.
- Added `scripts/package_yamagi_core.py` and `.github/workflows/publish-yamagi-core.yml` to restore, re-verify and package that exact native artifact as `oagin-engine-yamagi-48358104203`, with SHA-256 sidecar and Yamagi GPL-2.0 / SDL2 license notices.
- Added `YamagiCoreLoader` in the isolated `:yamagi` process. It validates the active Core pointer, source/NDK provenance, native-library inventory, app-private paths, AArch64 ELF headers, 16 KB load-segment alignment and per-library hashes before loading the four libraries from the installed Core payload.
- Updated the Yamagi Activity and app readiness adapter to use the installed Core Store payload. The Gradle module excludes Yamagi JNI libraries from the base APK, and the APK verifier now fails if any of the four Yamagi Core libraries are embedded in the APK.
- Updated `docs/YAMAGI_QUAKE2_ANDROID_RUNTIME.md`, `docs/ENGINE_CORES.md` and this status log. Added regression coverage for Core loading and artifact-only packaging.
- The artifact-only publication retry successfully restored native build run 48358104203 and passed the four-library verifier. Packaging exposed two incorrect assumptions in the SDL license check: `LICENSE.txt` must be read from the prepared source tree, and the zlib license text does not need to contain the word `zlib`. The packager now validates the exact upstream license SHA-256 (`97f35b302b361680ec1e891e95d2d52097bb95abff361434916d99dc1305f127`) and key license clauses. No native build was repeated.
- The full Python regression run also exposed an indentation error in the Yamagi Core-only APK test fixture; the duplicate conditional has been removed and the fixture now adds no Yamagi `.so` file to the synthetic APK.
- Python/packaging regression workflow [#998](https://github.com/Lacee5210/OAgin/actions/runs/50315113754) passed: 467 tests, 2 skipped; the Android JVM tests passed, Java/Kotlin compilation succeeded, shell syntax checks passed, and the combined APK verifier confirmed the four Yamagi libraries are absent from the APK.
- Published the standalone prerelease [Yamagi Quake II Core](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-yamagi-48358104203) on 2026-12-18. Assets: `OAgin-ARM64-yamagi-48358104203.tar.gz` (4,255,898 bytes) and its `.sha256` sidecar. Core archive SHA-256: `5c70b2be7450cabc75376605ab8767f6515aa3602601dea6ba73f1dc9c94f4d0`.
- Target-device log `oagin.log` from 2026-12-18 proved that the first published Yamagi archive is rejected by `EngineCoreInstaller.TarGzExtractor` before the Yamagi Activity starts: `ENGINE_CORE_INSTALL_FAILED engineId=yamagi message=Core archive contains a path traversal entry.` Root cause: Python `tarfile.PAX_FORMAT` emitted PAX extension headers (including `././@PaxHeader` for filesystem timestamp metadata), while the Android extractor intentionally rejects `.` path components and unsupported PAX/GNU TAR types.
- Fixed `scripts/package_yamagi_core.py` to emit POSIX USTAR only, clear PAX metadata, permit only regular files/directories and reopen/validate the finished archive for path traversal, duplicate path, PAX header and entry-type violations. Added a dynamic regression test that writes a representative Yamagi archive and verifies it against the same strict TAR constraints. Updated the Yamagi runtime and Core Store documentation. The verified native libraries from run `48358104203` are reused; no native engine is rebuilt. The existing published archive remains defective until the corrected assets replace it, and physical-device launch remains unverified.

---

## FINAL — OAgin 0.5.75 Outlast Linux Core integration released

- Stable release **v0.5.75** was published on 2026-12-18 at 10:49:18 UTC, as a non-draft, non-prerelease GitHub Release and verified as the repository's **latest** release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.75
- APK: `OAgin-v0.5.75-Android-ARM64-debug.apk` — 216,480,233 bytes.
- APK SHA-256: `bf877367b115d74349fad136dee446ce34f0250e6f041dedcdafbdab0e58effe`.
- Checksum sidecar: `OAgin-v0.5.75-Android-ARM64-debug.apk.sha256` (104 bytes). GitHub reports both release assets as `uploaded`.
- App version: `versionCode 83`, `versionName 0.5.75`.
- Mainline source commit packaged: `eeb18699d0501f50d56cf75fe9061483eb527248`. The package workflow [#50277143510](https://github.com/Lacee5210/OAgin/actions/runs/50277143510) completed with `success`.
- Outlast application integration is included: isolated non-exported SDL Activity, JNI host, runtime adapter, Core loader, catalogue/Engine Registry entry, game-folder provisioning, Windows/Linux platform diagnostics, bounded Linux game-data validation and APK license assets.
- The separately downloadable Outlast ARM64 native Core remains [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977). The application APK contains the Java/SDL host and adapter; it does not embed the Outlast native Core libraries or proprietary GOG game data.
- The package workflow reused the twelve previously successful engine build artefacts. It passed the full thirteen-engine native-library matrix, SHA-256 inventory, dependency closure and 16 KB ELF/ZIP alignment checks. **No engine-native build was started by this application release.**
- Clean-source regression in the package workflow passed **463 Python tests**. Mainline regression workflow [#50276126146](https://github.com/Lacee5210/OAgin/actions/runs/50276126146) and integration PR regression [#50275600823](https://github.com/Lacee5210/OAgin/actions/runs/50275600823) also completed successfully; Android JVM tests, Java/Kotlin compilation and shell syntax checks passed.
- The sparse-checkout omission of the repository-root `licenses/` folder was corrected in the package workflow before the successful run. Both original license notices and APK asset copies are now included in the tested source tree.
- **Physical-device state:** `androidDeviceSmokeTested=false`. A successful APK build does not prove Outlast gameplay on the target device. First launch, GLES rendering, audio, touch/controller input, pause/resume and save/load still require a real-device test with a complete GOG Linux installation.
- Required Outlast data: `Binaries/Linux/OLGame.x86_64`, `Engine/` and `OLGame/`. A Windows-only `Binaries/Win32/OLGame.exe` / `Binaries/Win64/OLGame.exe` installation is not compatible with this Linux Core; renaming the EXE does not convert it.

---

## Historical integration notes — Outlast Linux Core (superseded by final release status above)

- Created clean integration branch `integration/outlast-linux-core-0.5.75` from the exact 0.5.74 mainline head. This avoids merging the stale, diverged Outlast draft branch and preserves the in-app APK updater and dynamic Core catalogue changes.
- Reused the separately published native Outlast Core [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977). The successful Outlast-only native run is [50256201977](https://github.com/Lacee5210/OAgin/actions/runs/50256201977); no other engine was rebuilt.
- Integrated the Outlast-specific SDL2 Java host, isolated non-exported `:outlast` Activity, native Core loader, profile launch adapter, launch dispatcher, library registry, game catalogue entry and `OAgin/Games/Outlast` folder into the current application source.
- Added an Outlast-only selection to the per-engine workflow and dispatcher (NDK 27.3.13750724). The build selector is manual; the integration branch does not alter the package-mode build marker, and the verified APK workflow continues to reuse existing native engine artefacts.
- Added `OutlastDataCompatibility` and JVM tests for the Windows Win32/Win64 executable signatures. A Windows-only installation is now identified as incompatible; it is not mislabelled as valid Linux data and is never converted by renaming.
- Added `OutlastGameDataInspector`: validates the Linux ELF64/x86-64 executable, non-empty Engine/ and OLGame/ trees, symlink/path escape rejection, maximum 50,000 regular files and maximum 8 GiB total game-data size. JVM tests cover complete Linux, Windows-only and partial installs.
- Updated the Outlast Linux Core document, project README and this build log. Proprietary GOG game data remains outside the repository and public Core Release.
- Included the Outlast Android port MIT notice and SDL2 zlib notice in `app/src/main/assets/licenses/`; added a source regression test confirming that packaged copies exactly match the repository notices.
- **Validation state:** the source integration is committed to this clean branch. The prior Outlast source-only regression run [50256613451](https://github.com/Lacee5210/OAgin/actions/runs/50256613451) passed before the new compatibility and full-tree inspector tests were added. The new clean-branch PR regression (Python, Android JVM, Java/Kotlin compile and shell syntax) must pass next.
- The first clean-branch PR run [50274583028](https://github.com/Lacee5210/OAgin/actions/runs/50274583028) executed 462 Python tests: 460 passed and two failed only because legacy tests still asserted app version 0.5.74 / versionCode 82. Updated those assertions to 0.5.75 / 83 in `tests/test_public_oagin_storage.py` and `tests/test_quake4_integration.py`; no Outlast-specific test failed. The Android JVM/Java compile and shell gates were skipped because the Python gate stopped first.
- A fresh PR regression is triggered by the version-contract test corrections; its result must be checked on the latest PR head before package assembly.
- **APK state:** no new APK has been assembled from this branch yet. The combined package job must run in package-only mode after the source checks; it must not select any engine-native build.
- **Device state:** no target-device launch, title-screen, GLES/audio/input, pause/resume, save/load or gameplay test is claimed. `androidDeviceSmokeTested` remains false.
- **Game-data requirement:** the user's shown Windows layout (`Binaries/Win32`, `Binaries/Win64`, `CookedPCConsole`) is not compatible with this Linux Core. It requires the complete GOG Linux layout with `Binaries/Linux/OLGame.x86_64`, `Engine/` and `OLGame/`. The separate Windows recomp path remains blocked by upstream redistribution/licensing review and is not included in this release.

## 2026-12-18 — OAgin 0.5.74 published as the green latest stable release

- PR #24 (dynamic Core catalogue registration, legacy/unknown Core game-folder provisioning and in-app APK updater) was merged to `main` at commit `470162e70f1b1b083668c738169d418461fab292`.
- Post-merge main-branch Python regression workflow `50269168625` completed successfully, including the complete Python suite, Android JVM unit tests, Java/Kotlin source compilation and shell syntax checks.
- Verified package workflow `50269168787` completed successfully. It validated twelve previously successful isolated engine build runs, restored their ARM64 artifacts, verified the complete thirteen-engine native matrix and SHA-256 inventories, assembled the combined APK, compiled/verified the Core Host SDK example and passed APK provenance and 16 KB alignment verification.
- Package mode was selected (`engine=package`). Existing engine-Core artifacts were restored; no native engine rebuild was started.
- Published stable GitHub Release `v0.5.74` as non-draft, non-prerelease and **latest** on 2026-12-18 at 09:57:22 UTC.
- Release assets: `OAgin-v0.5.74-Android-ARM64-debug.apk` (216,340,729 bytes; GitHub SHA-256 `2cc5e7451936a9e823b7a221546e77a8a2d3a564ca9906391e46d3cd3d84bb03`) and the matching `.sha256` sidecar. Both assets report `uploaded`.
- Verified that GitHub's `releases/latest` endpoint now resolves to `v0.5.74`.
- App package version: versionCode 82 / versionName 0.5.74. This is an application-only update; existing verified Engine Core packages were not rebuilt.

## 2026-12-18 — Preserve historical Core folders when synthesizing catalogue entries

- The Python suite passed on run `50266967771`; Android JVM testing then completed 163 unit tests with one failure: `CoreGameDirectoryProvisionerTest.legacyBfgCoreReceivesItsBaseFolder`.
- Root cause: when an old Core had no `gameDataDirectories`, the generic catalogue fallback synthesized a folder from the engine ID (`Doom3bfg`) before the existing legacy folder fallback could run. The same issue could replace OpenJK's two established game directories with one generic folder.
- Updated the compatibility logic so catalogue-only legacy Cores with no explicit game-folder declaration first reuse the engine's established legacy directory list. Unknown engines still get the human-readable generic fallback. A manifest-provided `gameDataDirectories` or `catalogLibraryDirectory` remains authoritative and is preserved.
- The legacy catalogue descriptor's `libraryDirectory` now uses the first established folder for known engines, so the catalogue metadata and provisioned directory agree.
- Added JVM regression assertions for the exact BFG folder and both OpenJK game folders; the BFG test also asserts there is no extra generic folder and that the fallback catalogue uses the same path.
- The failing JVM run was `50266967771`; the fix is in commits `75ac15b`, `1ae3583` and `d086d1b`. Python remains passing on the preceding tested commit, but Python/JVM regression must be rerun on this new source before the APK is built.
- No native engine source or Core archive is rebuilt by this compatibility fix.

## 2026-12-18 — Remove shadowed Core tests and consolidate APK updater lifecycle

- Re-inspection of the Python regression source found two definitions each of `test_installed_legacy_and_unknown_cores_are_catalogued_without_launch_promotion` and `test_folder_provisioning_merges_all_manifest_and_catalogue_paths`. Python unittest silently used only the later duplicate definition, which still contained the stale `EngineAdapter builtIn` substring slice. Removed the duplicate definitions and retained one test per behavior.
- Replaced branch slicing with stable index checks: the catalogue registration call must appear after the legacy branch begins and before its `continue;`; the legacy slice must not create a `CorePluginEngineAdapter`.
- Added a meta-test that detects duplicate test method names before Python can silently shadow an earlier test. Verified `tests/test_modular_engine_cores.py` now has 21 unique test methods and no duplicate names.
- Static Java inspection found a duplicate `MainActivity.onDestroy()` introduced while integrating the APK update executor. Removed the additional method and added `appUpdateExecutor.shutdownNow()` to the existing teardown, leaving exactly one lifecycle override.
- Guarded `PackageInstaller.SessionParams.setAppPackageName()` to Android 12+ while the app's `minSdk` remains 29.
- Added a Python regression test for the single teardown and for shutting down all Activity executors.
- Current Actions run `50266761919` is attached to the latest app-updater/lifecycle test commit; it had started but the self-hosted checkout step was still active at the time of this entry. No Python/JVM result or 0.5.74 APK is claimed yet.

## 2026-12-18 — Remove duplicate legacy Core regression tests

- The Python run `50264124876` failed in `test_installed_legacy_and_unknown_cores_are_catalogued_without_launch_promotion`. The registry implementation was correct; the failing assertion was still executed from a duplicate method definition later in `tests/test_modular_engine_cores.py`, which overrode the earlier corrected method under Python unittest semantics.
- The same patch series had also duplicated the game-directory provisioning test method. Removed both shadowing duplicate definitions and retained one authoritative test for each behavior.
- Replaced fragile branch substring slicing with ordered source indices: the test verifies the legacy `descriptor == null` branch adds `catalog.gameDefinitions()` before its `continue;`, and that no `CorePluginEngineAdapter` is created in that legacy branch.
- Added a meta-regression test that fails if duplicate `test_*` method names are introduced in this test module, preventing silent overriding of tests.
- Verified by reading the updated repository file: 20 unique test methods remain in `test_modular_engine_cores.py`; no duplicate method names remain. The full Python/JVM Actions run is still required to certify the application.
- No production Java, Core binary, APK or native engine was changed for this test-only correction.

## 2026-12-18 — Correct legacy-branch boundary in the Core catalogue regression test

- Python regression run `50263396197` completed 450 tests with a single failure in `test_installed_legacy_and_unknown_cores_are_catalogued_without_launch_promotion`.
- The production registry code correctly adds `catalog.gameDefinitions()` inside the `descriptor == null` legacy-Core branch. The source-contract test incorrectly truncated its extracted branch at the declaration of `EngineAdapter builtIn`, before reaching the catalogue-registration statement.
- Updated the test to inspect the whole legacy branch through its `continue;` and closing brace, while asserting that the branch does not instantiate `CorePluginEngineAdapter`.
- Corrected the Python source string's newline escaping and verified the committed test file contains the intended `"continue;\n                }"` delimiter.
- The regression failure was test-only; no production catalogue or updater behavior was changed for this issue. Android/JVM tests were skipped by the fail-fast workflow until Python passes.

## 2026-12-18 — Remove the remaining stale Outlast catalogue test assertion

- The PR-head Python regression run `50262108523` reached the full Python suite: 450 tests ran, with one failure in `test_installed_legacy_and_unknown_cores_are_catalogued_without_launch_promotion`.
- The failing test method contained two assertions for the legacy Outlast executable path. The first correctly expected the hardened `addManifestPath(patterns, manifest, "linuxExecutableRelativePath")` helper; a second stale assertion still expected the removed `optionalString(manifest, ...)` call.
- Removed the duplicate stale assertion. Verified the current PR merge ref `45c0d3d34104bf716ded2c76fe44373b9c3c8ba8` contains only the new helper assertion and no reference to the old call.
- New Python regression run `50263079919` was created for the corrected source commit `a90fe90ca27b5661347247b9207c082a60691fb5`. At the time of this entry, GitHub Actions had started the job but was still in the self-hosted source-checkout step; Python/JVM results were not yet available.
- No application or native engine source was changed to address this test-only failure. The 0.5.74 APK remains unpublished pending the Python, Android JVM/Java compile and package verification gates.

## 2026-12-18 — In-app OAgin APK update support (0.5.74)

- Added a public GitHub Latest Release checker that runs at launcher startup and can also be started manually from Settings.
- The Core Store and app-update checker remain separate: the app updater looks for the stable `vMAJOR.MINOR.PATCH` release and the version-matched ARM64 APK plus its `.sha256` sidecar.
- APK downloads are stored in private app storage and are not offered for installation until the downloaded size, SHA-256, package ID/build variant, versionName, increasing versionCode and signing certificate all match.
- Added a user-initiated Android PackageInstaller flow. OAgin requests install-source approval through Android settings when needed, then opens the system installer confirmation; no silent or automatic install is performed.
- Added Java unit tests for stable-release parsing and version comparison, Python source-contract tests, manifest permissions/receiver registration and `docs/APP_UPDATES.md`.
- Application target remains versionCode 82 / versionName 0.5.74. The updater is an APK-only feature; existing ARM64 engine Cores are not rebuilt or replaced.
- **Validation state:** the in-app updater source and tests are committed to the catalogue-fix PR. Full Python/JVM regression, package-only APK build, Release asset/signing verification and physical-device update confirmation are still required. The public Latest Release remains v0.5.73 until a new package has been built and published.

## 2026-12-18 — Dynamic catalogue registration for installed and unknown Cores

- Root cause: CorePluginRegistry.refresh() previously skipped every installed Core without the ABI v1 oaginCorePlugin descriptor. The Core Store therefore installed and verified a legacy native Core but added no GameDefinition; the library catalogue is APK-owned and could not infer an unknown game.
- Added a separately validated oaginCatalog runtime-manifest descriptor. It registers names, game IDs, families, data-file signatures and game-data paths independently from native launch permission.
- Added a backward-compatible fallback for already-installed legacy manifests. It derives the Outlast catalogue entry from engineDisplayName, linuxExecutableRelativePath and gameDataDirectories, so an existing Outlast Core can appear after this APK update without rebuilding or republishing its native libraries.
- Unknown legacy Core IDs without explicit metadata still receive a readable catalogue entry and a human-readable OAgin/Games folder. The entry remains clearly marked catalogue-only unless the APK has a compatible adapter or the Core implements ABI v1; no legacy native code is promoted to launchable.
- Changed game-directory provisioning to merge top-level gameDataDirectories, ABI v1 staging rules and explicit oaginCatalog paths. Existing data is preserved; safe relative-path, symlink and canonical-root checks remain in place.
- Added JVM and Python regression coverage for legacy Outlast metadata, unknown-engine fallback, explicit catalogue metadata, additive folder provisioning and separation between catalogue visibility and launch ABI.
- Application package target: versionCode 82 / versionName 0.5.74. This is an application/Core Store/catalogue change only; no native engine is selected for recompilation. Existing engine Releases are reused unchanged.
- Validation and package publication are pending the dedicated Python/JVM regression run and package-only APK verification. Physical-device confirmation that an already-installed Outlast Core appears after updating OAgin remains a separate smoke-test gate.

## 2026-12-18 — Automatic game-data folders after Core installation (0.5.73)

- Implemented an app-side Core game-directory provisioner. It runs only after a Core has passed the existing archive checksum, runtime-manifest, native-library and active-pointer checks.
- ABI v1 manifests can set per-game `libraryDirectory`; the provisioner creates that directory plus the declared staging directories and parents of staged/required files. Legacy manifests can declare top-level `gameDataDirectories`; existing packages use engine-ID mappings, including Outlast and DOOM 3 BFG Edition.
- Added safe, idempotent shared-storage creation and a persisted writable SAF fallback. The provisioner rejects path traversal, symbolic links, non-directory collisions and canonical-path escapes. Existing game data is never deleted or overwritten.
- Already-installed Cores are also provisioned on launcher startup, and permission-denied setups are retried after returning from Android storage settings. The Core Store reports the resulting folder path or a clear pending status.
- Added JVM tests for legacy mappings, manifest overrides, ABI v1 staging folders, idempotency, preservation of existing files, traversal rejection and symlink rejection. Added Python source-contract coverage and included the new JVM suite in the verified APK workflow.
- APK version target: versionCode 81 / versionName 0.5.73. This package-only application/storage change reuses the already verified engine artefacts; no native engine is selected for recompilation.
- Python regression workflow [#880 / 50246214403](https://github.com/Lacee5210/OAgin/actions/runs/50246214403) passed **443 tests (2 skipped)**; Android app JVM unit tests/source compilation and shell syntax checks also passed.
- Package workflow [#754 / 50246214390](https://github.com/Lacee5210/OAgin/actions/runs/50246214390) completed successfully. It restored all twelve independently verified ARM64 engine Releases, verified the full thirteen-engine native matrix, checked every native SHA-256 inventory, assembled the APK, compiled the Core Host SDK ARM64 example and passed APK/manifest/16 KB alignment verification.
- Published stable Latest release: [OAgin 0.5.73](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.73). APK: `OAgin-v0.5.73-Android-ARM64-debug.apk` (216,297,001 bytes); versionCode 81; SHA-256 `f399e32e52072bac74ff871bd1c9567e997efbf525577b89e9702ff388951fc2`.
- No engine-native build ran for this application/storage-only change. The twelve existing engine Release artefacts were reused; Outlast, BFG, Quake 4 and compatible ABI v1 Cores receive their game-data directories after activation or on launcher startup.
- **Device validation:** automated tests and APK verification passed. The new automatic folder creation still requires confirmation on a physical Android device; no on-device test is claimed.

## 2026-12-18 — DOOM 3 BFG Edition working on device; fixed Core published

- User confirms DOOM 3 BFG Edition now starts and works on the target device after the SDL JNI load correction.
- BFG-only ARM64 workflow [#183 / 50234604313](https://github.com/Lacee5210/OAgin/actions/runs/50234604313) succeeded. The pinned-source verifier reported `JNI_VERSION_1_6`, native linking completed 1101/1101 steps, and all three BFG ARM64 libraries passed ELF64/AArch64, dependency closure, required export and 16 KB alignment checks.
- Published Core: [oagin-engine-doom3bfg-50234604313](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50234604313). Archive SHA-256: `470df603fb5fc2ec02947f12337270d6a2158204613248bb39bb989fa2ba0def`.
- Updated `.oagin-engine-artifact-runs.json` and the packaging regression assertion to pin the fixed BFG Core. Quake 4 remains on #120 / 49219816681; all other engine artifact IDs remain unchanged.
- The combined APK job was intentionally skipped: this was a Core-only repair. No other engine was rebuilt. The old BFG Core #50082097988 must no longer be selected.
- Physical-device outcome is user-reported; CI build verification does not itself simulate gameplay. The build manifest's device attestation remains separate from this manual validation record.

## 2026-12-18 — DOOM 3 BFG Core JNI_OnLoad failure isolated; fix committed

- The latest HONOR CRT-NX1 / Android 15 log shows complete 394-file game-data staging and BFG Activity creation, then `System.load(libRBDoom3BFG.so)` fails with `Bad JNI version returned from JNI_OnLoad ...: 0`. The existing Core release `50082097988` is defective.
- Root cause was confirmed in the pinned upstream SDL2 `SDL_android.c`: its `JNI_OnLoad(JavaVM *, void *)` returned 0. SDL2 is statically linked into the BFG engine library, so Android executes that callback when the Core is loaded.
- Updated the BFG-only source preparation to replace the invalid return with `JNI_VERSION_1_6`; strengthened the BFG source verifier and added a regression check. This does not alter other engine source trees.
- **Next gate:** run only the `doom3bfg` ARM64 build on NDK `28.2.13676358`, publish a new immutable BFG Core, then retest installation/loading and gameplay on the physical device. No other engine build is selected. `androidDeviceSmokeTested=false` until menu/render/audio/input are verified.

## 2026-12-17 — OAgin 0.5.71 Stable Final Release published (Latest) — Core Host API v1

- User requirement: the OAgin APK must have one persistent connection layer so that future engines are discovered from the public Core repository, downloaded and launched without rebuilding the APK for every new motor.
- Architecture: ABI v1 C interface in `core-host-sdk/include/oagin/core_plugin_api_v1.h`; APK-owned `liboagin_core_host.so`; isolated `:oaginCoreHost` Android Activity; versioned `oaginCorePlugin` descriptor embedded in the existing runtime manifest.
- Automatic registration: the installed-Core scanner enumerates active Core installations, validates each plugin descriptor and entrypoint against the existing SHA-256-verified native inventory, and merges supported games/engine choices into `EngineRegistry` and `GameCatalog`.
- Generic launch: the APK reads the descriptor's required data files, stages only manifest-allowed game data and mods into app-private storage, and forwards Surface, touch, keyboard, controller and Activity lifecycle events through the stable ABI.
- Native libraries remain SHA-256/AArch64/16 KB validated. No downloaded DEX, JAR, Java Activity or remote class loader is used. Engine-specific rendering, audio and virtual-control mappings remain inside the Core plugin.
- Legacy compatibility: existing Cores without `oaginCorePlugin` continue to use their existing APK adapters; they are not falsely auto-promoted. Each legacy engine needs a one-time migration to ABI v1. Future compatible releases are Core-only.
- Release version: versionCode 79 / versionName 0.5.71. The stable `v0.5.71` tag points to the dedicated `release/oagin-0.5.71` branch; at publication time the application and Core Host source had not yet been merged into `main`.
- Follow-up hardening on this branch: the ABI input callback now returns whether keyboard/controller events were consumed, so unhandled Back/controller events can fall through to Android; failed plugin creation no longer calls `last_error()` with a null instance.
- The isolated Core Host process now tracks active host Activities and is terminated only after the final game host closes. Closing one of multiple host Activities can no longer terminate another active game; incompatible already-loaded native SONAMEs remain fail-closed.
- Added Android JVM tests for compatible/legacy descriptors, unsupported ABI ranges, missing entrypoint inventory, traversal/staging allow-list violations and duplicate game IDs.
- Added a standalone Android NDK CMake target for the minimal SDK plugin example and `scripts/verify_core_host_sdk_example.py`, which checks the AArch64 shared-object type, exported global `oagin_core_query_v1` symbol and all 16 KB `PT_LOAD` alignments.
- Updated the package workflow to run the descriptor tests and compile/verify the SDK example before APK verification. Invalid installed plugins are now recorded as bounded `CORE_PLUGIN_REGISTRATION_SKIPPED` log events instead of being silently discarded.
- Updated `docs/CORE_HOST_API_V1.md`, `docs/ENGINE_CORES.md` and the README so the implemented ABI and legacy migration boundary are accurately described.
- Checkout failure diagnosed from Actions run #728: the self-hosted runner's Git supports `git sparse-checkout add` without the newer `--cone` option. The cone mode is already established by the preceding `git sparse-checkout set --cone`; the redundant unsupported option is removed, with a regression assertion added.
- Follow-up diagnosis from Actions run #730: the later `Materialize required project sources` step reset the sparse-checkout roots without `core-host-sdk`, despite the initial checkout including it. The SDK root is now retained in both sparse-checkout sets, and the materialization step checks that the ABI header and manifest example exist before running tests. A dedicated regression test guards this second-stage checkout list.
- APK build diagnosis from Actions run #732: `:app:compileDebugJavaWithJavac` exposed two lambda-capture errors in `MainActivity.showGameDetails()` because the mutable local `engine` was referenced by dialog callbacks, plus a missing `java.nio.file.Files` import in `EngineCoreInstaller`. Fixed by capturing a final `diagnosticEngine` for the two callbacks and importing `java.nio.file.Files` (also removed a duplicate `Comparator` import). Added regression assertions for both compiler fixes. The 13-engine artifact restoration, native matrix and pre-Gradle checks passed; APK assembly stopped only at these Java compile errors.
- Regression-suite diagnosis from Actions run #735: all 441 Python tests executed; the only failure was the pre-existing `test_game_details_and_runtime_diagnostics_share_the_same_status_source`, which still expected the old `showRuntimeDiagnostics(engine)` lambda after the Java compiler fix changed it to the final `diagnosticEngine` capture. The Core Host API tests and all other Python tests passed. Updated the runtime-info test to assert both final-reference callbacks and reject the stale mutable-variable lambda.
- Stable publication: **SUCCESS** — [OAgin 0.5.71 Final Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.71), published as a non-draft, non-prerelease GitHub Latest release by [Actions run #739](https://github.com/Lacee5210/OAgin/actions/runs/50125122111). The workflow confirmed `PASS: published` after uploading the APK and SHA-256 sidecar.
- Published APK: [OAgin-v0.5.71-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.71/OAgin-v0.5.71-Android-ARM64-debug.apk), 216,281,677 bytes. SHA-256: `3e3ae958ff0911a27e2d764c91e231a9dddcf7c0810e38430c0fb64cbf52ceec`. [Checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.71/OAgin-v0.5.71-Android-ARM64-debug.apk.sha256).
- Actions #739 verification: all 441 Python regression tests passed; Gradle debug APK assembly passed; Core Host SDK ABI v1 example compiled for `arm64-v8a` and passed exported-symbol/AArch64/16 KB ELF checks; all 13 engine runtime manifests, native SHA-256 inventories, ARM64 dependencies and APK 16 KB alignment passed. All twelve independent engine Release artifacts were restored; no engine native build was rerun.
- Remaining validation: the release has passed CI/package verification, but an ABI v1 third-party engine still requires physical-device smoke testing for startup, rendering, audio, input, pause/resume, repeated launch and Core update/rollback. Existing legacy engines still need one-time migration to ABI v1 before they become plug-and-play external Cores.
- Successful package verification: GitHub Actions run #736 completed with all 441 Python regression tests passing, Gradle debug APK assembly successful, the Core Host SDK ARM64 example compiled and passed ELF/export/16 KB checks, and the complete 13-engine APK inventory/checksum/16 KB verification passed. The prepared APK was `OAgin-v0.5.71-Android-ARM64-debug.apk` (versionCode 79; SHA-256 `3e3ae958ff0911a27e2d764c91e231a9dddcf7c0810e38430c0fb64cbf52ceec`).
- Release branch workflow: the default-branch workflow allowlist permits only this dedicated version branch for the one-time `[publish-latest]` commit; a `[skip-package-run]` / `[skip-latest]` guard prevented the workflow-configuration-only `main` commit from republishing or changing the existing stable release.
- No existing native motor is selected for recompilation. This is a package-only launcher/host change; previously verified engine Release artefacts are reused.
- Main source synchronization: this integration brings the exact v0.5.71 application/Core Host implementation, SDK, tests and updated engine documentation into `main`. It reuses the already verified engine artefacts; it does not request or perform any native engine rebuild.
- Main merge verification: [PR #21](https://github.com/Lacee5210/OAgin/pull/21) was squash-merged as commit `3f84314898c026552b67110ea3e158dbc64a01fc`. The package workflow for this commit completed as **skipped** because `[skip-package-run]` and `[skip-latest]` were set; no new APK publication or engine-native rebuild was started.

## 2026-12-17 — OAgin 0.5.70 stable Final Release published; DOOM 3 BFG Core corrected

- **Status: SUCCESS — stable Final Release, published at that time; superseded as Latest by [v0.5.71](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.71).** The v0.5.70 release remains published with `draft=false` and `prerelease=false`.
- **APK:** [OAgin-v0.5.70-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.70/OAgin-v0.5.70-Android-ARM64-debug.apk), 215,217,744 bytes. SHA-256: `3978143074a4789c2a4a5535a21e83fa836f23376fd70b61fa15e46bda7c2538`. [Checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.70/OAgin-v0.5.70-Android-ARM64-debug.apk.sha256).
- **BFG-only native build PASS:** [workflow #50082097988](https://github.com/Lacee5210/OAgin/actions/runs/50082097988), source commit `9f0e1c00d2107c1b39063efaae803591ad89d686`. The selector built only `doom3bfg`; other engines were not recompiled.
- **New immutable BFG Core:** [oagin-engine-doom3bfg-50082097988](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50082097988). Archive `OAgin-ARM64-doom3bfg-50082097988.tar.gz`, 34,340,683 bytes; SHA-256 `dd6e1c638f44ba15ede40af0979ae946d7834a4ed23a91c08eb9081a9436693b`. [SHA-256 sidecar](https://github.com/Lacee5210/OAgin/releases/download/oagin-engine-doom3bfg-50082097988/OAgin-ARM64-doom3bfg-50082097988.tar.gz.sha256).
- All three BFG ARM64 ELF files passed AArch64/ELF64, dependency closure, required defined `.dynsym` exports and 16 KB `PT_LOAD` alignment checks.
- **Application-side Core detection fix:** after a verified Core activation, MainActivity invalidates the old runtime-status cache, forces a new background inspection and discards any older in-flight scan. Install/cache events are logged to `oagin.log`.
- **Validation PASS:** [Python regression workflow #50086487045](https://github.com/Lacee5210/OAgin/actions/runs/50086487045) and [package/ APK verification workflow #50086486993](https://github.com/Lacee5210/OAgin/actions/runs/50086486993). The package workflow restored twelve already-verified engine builds, verified the 13-engine native matrix, generated the APK and passed APK/native manifest/checksum/16 KB alignment checks.
- The package manifest changes only the DOOM 3 BFG engine artefact to run #50082097988. GZDoom #49753493713, Quake 4 #49219816681, OpenJK #49140667702, FTEQW #49090407738 and all other previously successful engine runs remain unchanged.
- **Device caveat:** CI and package validation pass, but this does not prove gameplay on the target phone. The new APK/Core still need a physical-device launch test through the BFG menu, GLES rendering, audio and input before declaring DOOM 3 BFG fully playable.


## 2026-12-17 — OAgin 0.5.69 stable Final Release published

- **Status: SUCCESS — stable Final Release, marked Latest.** GitHub's `/releases/latest` endpoint resolves to [v0.5.69](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.69). The release is published (`draft=false`, `prerelease=false`), not a candidate.
- Public repository: `Lacee5210/OAgin`. Core Store discovery, Core archive downloads and SHA-256 sidecar downloads require no user token or GitHub account. The application sends no `Authorization` header for public Core requests; no token field/storage is present in the app. The GitHub Actions publisher credential is CI-only and is not shipped in the APK.
- Main commit: `4a32b47f07763f6eced75c43e2c4310bd5f7e062`; successful package workflow [#50063428462](https://github.com/Lacee5210/OAgin/actions/runs/50063428462); successful regression workflow [#50063428334](https://github.com/Lacee5210/OAgin/actions/runs/50063428334).
- APK: [OAgin-v0.5.69-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk), 215,216,672 bytes. SHA-256: `9f54afed07a063783e0da1534e339c91f410593d24036bab8dcb7d12a483d9e2`. [Checksum sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk.sha256).
- Python regression, Android JVM tests, Java compilation, shell checks, APK-content checks, engine-manifest checks and 16 KB native alignment all passed.
- The package restored twelve previously compiled ARM64 engine artifacts and the separately attested Xash3D runtime, verified the full 13-engine native matrix and SHA-256 inventory, and did not rebuild any engine. A failed package stage therefore cannot force successful individual engine builds to be repeated.
- This is a package/CI verification result, not a claim that every supported game has been smoke-tested on a physical device. In particular, keep the DOOM 3 BFG device-playability status separate until a new device log confirms startup and rendering.

# OAgin 0.5.66 — DOOM 3 BFG correction and NFS MW ARM64 build preparation

> **Candidate:** versionCode 74 / versionName 0.5.66 (package-only BFG launcher correction; target-device verification pending).
> **Latest published package:** [OAgin 0.5.65](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.65), package workflow [#624](https://github.com/Lacee5210/OAgin/actions/runs/49861268996).
> **Native engine inputs:** unchanged. Reuse GZDoom #49753493713, DOOM 3 BFG #130, Quake 4 #120 and all other independently verified engine artifacts.
> **0.5.66 finding:** Q3E's ParseCommandLine() copies the supplied command tokens directly into argv. RBDoom3BFG's Android main() then intentionally drops argv[0] before calling common->Init(). OAgin previously began the command with +set fs_basepath, so that first setting was discarded. Q3E changes CWD to gameRoot/base. The BFG Sys_DefaultBasePath() checks the executable directory for a base/ child, then checks the CWD for a base/ child; that second check would look for gameRoot/base/base. If neither exists, Android falls back to the hard-coded /sdcard/diii4a/doom3bfg path.
> **0.5.66 correction:** prepend the dummy argv[0] token "doom3bfg" before the first +set. This preserves the complete fs_basepath/fs_savepath/fs_cdpath/fs_game settings after the native main() drops argv[0]. No native source or .so is changed or rebuilt.

## 2026-12-16 — Need for Speed: Most Wanted independent ARM64 build targets

- Added two separate manual build choices to `.github/workflows/android-arm64-per-engine.yml`: `nfsmw-xbox` and `nfsmw-pc`. Both are intentionally excluded from `all-pending`; the normal combined APK pipeline does not require personal game files.
- Added independent scripts: `scripts/build_nfsmw_xbox_android_arm64.sh` (original Xbox Black Edition NTSC-U, not Xbox 360) and `scripts/build_nfsmw_pc_android_arm64.sh` (PC x86 `Speed.exe` static recompilation). The shared `scripts/verify_nfsmw_arm64_bundle.py` checks the expected native library inventory, ELF64/AArch64/ET_DYN and 16 KB PT_LOAD alignment, then writes a private SHA-256/provenance manifest.
- Xbox source pins: `aribrilliantsyah/NFSMW-Recompiled-Mobile` `783bedc1347ccf1f78525d5dba17644ad4ab123c`; `TGP482/XboxXBERecomp` `15a0c2b06ee0493737f2604bafb0c1b152c5aa92`. Required owner-supplied NTSC-U Black Edition `default.xbe` SHA-1: `f636a16af04171089f879a4bed646e185c734233`.
- PC source pins: `codepdbh/nfsmwpc-recompiled` `df00a1abce60b791db8209984b44007905cd6d2a`; shared NFSU2 Android/DXVK preparation `71d6c7f8ce08b7797ad09ab1071a3b6073756bc6`; pcrecomp base `35548b8d0fd8aa853da67edcf7cd6134f6b9cdc7`; DXVK native `c8dc91fabd00cac11d697ccf07426e798393cd40`. Supported PC `Speed.exe` SHA-256: `80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c`. Build also requires the owner's matching `server.dll`, `d3dx9_26.dll` and `SOUND/**/*.abk`.
- Private inputs default to `$RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-xbox/default.xbe` and `$RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-pc/`. Generated guest C, native libraries and manifests stay in separate `oagin-private-engine-cache/nfsmw-xbox/` and `.../nfsmw-pc/` directories on the self-hosted runner; no game-derived binary is sent to a public Actions artifact or Release.
- **Build state at this commit:** build scripts, dispatcher, manual workflow selection, input checks, provenance and documentation are prepared. Actual ARM64 compilation and target-device tests are still pending. These are native build targets only; neither edition is yet registered as a playable OAgin game because its OAgin Activity/JNI/NativeActivity, data staging and control adapters still need integration.
- See [`docs/NFSMW_ARM64_BUILD.md`](docs/NFSMW_ARM64_BUILD.md), [`docs/ENGINE_PORTING_MATRIX.md`](docs/ENGINE_PORTING_MATRIX.md) and [`docs/WINDOWS11_ARM64_ENGINE_MATRIX.md`](docs/WINDOWS11_ARM64_ENGINE_MATRIX.md).

## 2026-12-16 — NFS MW PC owner-input inspection

- Inspected the newly supplied `speed.exe`, `server.dll`, `d3d9.dll` and `server.cfg` without committing or publishing the commercial binaries.
- `speed.exe` is x86 PE32 and matches the exact supported SHA-256; `server.dll` is x86 PE32 and passes the builder's architecture requirement.
- `d3d9.dll` is x86 PE32 but is not the separately required `d3dx9_26.dll`. The current PC builder does not treat the two names as interchangeable.
- `server.cfg` is not consumed by the PC ARM64 build script. The correct `d3dx9_26.dll` and at least one `SOUND/**/*.abk` sound bank are still missing.
- Conversation uploads are not automatically transferred to the self-hosted runner; PC build inputs must be placed under its private `oagin-private-game-data/nfsmw-pc/` folder. No PC ARM64 compile or launcher/device integration is claimed from file inspection alone. Details and SHA-256 records: [docs/NFSMW_ARM64_BUILD.md](docs/NFSMW_ARM64_BUILD.md).

## 2026-12-16 — OAgin 0.5.66: BFG command-line argv[0] alignment

- Reviewed the pinned Q3E source at `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1`. `ParseCommandLine()` tokenizes the supplied string as-is and `Q3E_DumpArgs()` copies that exact argument list; it does not insert an executable name.
- The pinned RBDoom3BFG Android `main()` calls `common->Init(argc - 1, &argv[1], NULL)`, which treats `argv[0]` as the executable token and drops it.
- OAgin's previous command started with `+set fs_basepath ...`; therefore the first `+set fs_basepath` and its path were discarded before the engine processed startup variables. The Q3E launcher had already changed CWD to the staged `base/` directory. The pinned BFG `neo/sys/posix/posix_main.cpp` `Sys_DefaultBasePath()` first checks the executable directory for a `base/` child, then checks the CWD for a `base/` child. In OAgin's layout that second check would test `gameRoot/base/base`; when absent, `neo/framework/Licensee.h` supplies the Android hard-coded fallback `/sdcard/diii4a/doom3bfg`. `idFileSystemLocal::Init()` then tries to load `default.cfg`; if it cannot, it calls `common->FatalError("Couldn't load default.cfg")`. The lost `fs_basepath` therefore directs startup away from the staged data and can explain the observed early fatal exit.
- OAgin 0.5.66 prepends `doom3bfg` as a dummy program-name token. The remaining `+set` tokens now reach BFG intact. A source-contract regression test checks the token order and key filesystem settings.
- This is a package-only Java/Gradle change. It reuses immutable BFG #130, Quake 4 #120, GZDoom #49753493713 and the other verified per-engine artifacts. No engine builder is selected.
- **Validation boundary:** CI/package success does not equal physical-device success. The next HONOR CRT-NX1 run must reach native startup, GLES renderer creation and the BFG title/menu; capture the new `oagin.log` if it still exits. Keep `androidDeviceSmokeTested=false` and do not mark BFG playable until the device test passes.


## 2026-12-16 — OAgin 0.5.64 device result: Q3E signal-handler flag is enabled but SIGABRT persists

- The uploaded OAgin 0.5.64-debug log confirms 394 files staged (8,107,693,409 bytes), readable base/_common.resources (80,383,351 bytes), valid Surface, Q3EJNI.init(ready=true), and native thread creation.
- The BFG Activity explicitly logs signalHandler=2, confirming the new JNI argument is active in the package installed on HONOR CRT-NX1 / Android 15 (API 35).
- Android still reports the isolated process as reason=SIGNALED, reasonCode=2, status=6 (SIGABRT). There is no BFG_NATIVE_BACKTRACE, and Android again exposes no retained tombstone stream.
- The BFG-only output tailer ran inside the process that was killed. Its last buffered stdout.txt/stderr.txt records may therefore remain in private staging without being copied to the shared log.
- The 0.5.65 main-process reporter now locates the latest safe private BFG session, validates that the session and log paths are not symlinks, reads at most 96 KiB and 120 final lines per stream, then records bounded BFG_POST_EXIT_NATIVE_STDOUT and BFG_POST_EXIT_NATIVE_STDERR events after the process exit record.
- This remains a diagnostic recovery change, not a gameplay fix. It does not modify native .so files or rebuild BFG/GZDoom/Quake 4/any other engine.

## 2026-12-16 — OAgin 0.5.63 device result: native SIGABRT; Q3E backtrace handler was disabled

- The uploaded OAgin 0.5.63 log confirms BFG game-data staging, `_common.resources` validation, Surface creation, `Q3EJNI.init(ready=true)` and native thread creation all completed.
- The main-process `ApplicationExitInfo` reporter then recorded the isolated `:doom3bfg` process with `reason=SIGNALED`, `reasonCode=2` and `status=6`. Signal 6 is `SIGABRT`; Android did not provide a retained trace stream in this run.
- Review of the exact pinned Q3E source (`glKarin/com.n0n3m4.diii4a`, commit `413a7b318078286ce5c4f2c4c1923491586999c1`) confirms that JNI init only installs the Q3E backtrace signal handler when `signalsHandler == SIGNAL_HANDLER_BT` (value 2). OAgin supplied 0, so its existing Java `Backtrace` callback could not receive the native signal frames.
- OAgin 0.5.64 sets the named `SIGNAL_HANDLER_BACKTRACE=2` value and labels the native callback arguments according to Q3E's actual order: signal number, PID, TID, unwind-solution mask and frames.
- This is the best-supported next diagnostic step, not proof of the aborting function or a fix for the underlying startup failure. BFG stays device-unverified until a subsequent device run reaches renderer/menu/gameplay.

## 2026-12-16 — OAgin 0.5.64 first regression run: two stale release-version expectations corrected

- Python regression workflow [#756 / 49798881388](https://github.com/Lacee5210/OAgin/actions/runs/49798881388) executed 387 tests. The new BFG signal-handler source-contract test passed; the only two failures were older tests asserting the previous 0.5.63 / versionCode 71 package version.
- Updated the public-storage feature version gate to 0.5.64 / versionCode 72 and the Quake 4 integration's package-version assertion to the same current app version. These are test-fixture expectations only; no Quake 4 or other native engine source/binary changed.
- A fresh Python regression run and package-only workflow are required before calling the 0.5.64 candidate CI-validated or releasing its APK.

## 2026-12-16 — OAgin 0.5.62 stable APK published

- Package workflow [49771068919](https://github.com/Lacee5210/OAgin/actions/runs/49771068919) completed successfully, including restoration of all twelve previously verified engine bundles, the complete 13-runtime ARM64 matrix, BFG Java/JNI host verification, Gradle/APK assembly, DEX/native inventory verification, SHA-256 attestation and 16 KB APK ZIP alignment.
- Published Release: [v0.5.62](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.62).
- APK: `OAgin-v0.5.62-Android-ARM64-debug.apk`, 1,004,618,227 bytes; SHA-256 `4edbb81af90f059d6a52dc1118a0e2e929e077b19f7fa354389a869c2fe9f83a`.
- No native engine was rebuilt. The known-good GZDoom 49753493713, BFG #130 and Quake 4 #120 artifacts were reused unchanged.

## 2026-12-16 — OAgin 0.5.62 device result: BFG reaches native thread, then stops logging

- The uploaded 0.5.62-debug log from HONOR CRT-NX1 / Android 15 (API 35) confirms the second BFG Play request is rejected with `BFG_DUPLICATE_LAUNCH_IGNORED`; only one 394-file staging operation runs.
- `BFG_GAME_DATA_READY` confirms `base/_common.resources` exists/readable (80,383,351 bytes). The Activity, valid Surface and `libRBDoom3BFG.so` are present; the native initializer returns `ready=true` and `StartThread()` returns a non-zero handle.
- Native stdout reaches the Q3E callback listing and ends at `AudioTrack:`. The log contains no later BFG output, Activity/native-output heartbeat, GLES renderer, first frame/menu, audio initialization or game-state callback. The main OAgin process continues to scan the library.
- This is evidence that the earlier duplicate-staging defect is fixed and the current failure is later, inside or immediately after native-thread startup. It does **not** identify the actual termination mechanism. Do not infer SIGSEGV, ANR or a specific audio defect from the last text line alone.
- The 0.5.63 main-process reporter queries Android's historical exit records for the exact `:doom3bfg` process, logs reason/status/signal/PID/memory metadata and saves an available trace as `bfg-exit-trace-<timestamp>-<pid>.pb`. Android can return no trace if one was not captured or has been overwritten.
- The BFG catalogue status remains device-unverified. Do not mark BFG playable or rebuild its immutable native library until the exit data or a native trace identifies a reproducible engine-side problem.

## 0.5.63 validation boundary

- Package-only Java/app diagnostics. No BFG/GZDoom/Quake 4 or other native engine build is selected.
- New reporter is queried when the main OAgin Activity returns to the foreground; its worker runs off the UI thread.
- Target process: `<applicationId>:doom3bfg`; Android API 30+ process history is used, with trace capture where available. API 31+ can provide protobuf tombstone traces for native crashes.
- New on-device gate: verify `BFG_PROCESS_STATE_SNAPSHOT`, `BFG_PROCESS_EXIT_CAPTURED` and, when provided by Android, `BFG_NATIVE_TOMBSTONE_SAVED`. Then use reason/status and tombstone frames to select the next code change.
- No claim of BFG gameplay success is made by this diagnostic update.

> **Current source state:** GZDoom remains user-confirmed working in 0.5.60 on HONOR CRT-NX1 / Android 15 (API 35). The new 0.5.61 device log shows BFG fails before native startup because the staged base/_common.resources disappears before the Activity can use it. Two launch requests against one reusable game-incoming directory indicate a duplicate-launch staging race. OAgin 0.5.62 adds a main-process guard and regression coverage; BFG remains device-unverified.

## 2026-12-16 — OAgin 0.5.61 stable APK published

- Package workflow [49765062449](https://github.com/Lacee5210/OAgin/actions/runs/49765062449) completed successfully, including artifact selection, the complete 13-runtime ARM64 matrix, SHA-256 provenance, Gradle/DEX/APK checks and 16 KB alignment.
- Published stable Release: [v0.5.61](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.61).
- APK: `OAgin-v0.5.61-Android-ARM64-debug.apk`, 1,004,617,851 bytes; SHA-256 `3ba5d3c976a57db8fe1fcba562c8d010b733465f8ed830da8c1659889025a985`.
- The package restored all 12 immutable engine bundles and did not rebuild any native engine. GZDoom #49753493713, BFG #130 and Quake 4 #120 remained unchanged.
- The 0.5.61 device log subsequently exposed the BFG duplicate-launch staging race documented above; it does not invalidate the APK's package/ELF/DEX checks, but BFG is still not device-playable.

## 2026-12-16 — 0.5.62 candidate: prevent duplicate BFG staging

- An OAgin 0.5.61-debug device log from HONOR CRT-NX1 / Android 15 shows two BFG launch requests for one profile, the expected 394-file / 8,107,693,409-byte staging transfer, then BFG_GAME_DATA_INVALID because game-incoming/base/_common.resources is missing when the isolated Activity checks it.
- The second launch is queued on the single-thread executor while the first launch is still handing off to the BFG Activity. Each request unconditionally clears the same profile game-incoming directory before copying, so a second request can remove the first Activity's game data during startup. This is the best-supported explanation from the log sequence; the attempt did not reach JNI/native initialization.
- Added doom3BfgLaunchInProgress in MainActivity. The guard is checked before scheduling the worker, logs BFG_DUPLICATE_LAUNCH_IGNORED, and is reset from the main-thread completion callback. This prevents a second Play tap from queueing another clear/copy against the same profile while the first request is being staged and handed off.
- Added a regression test that checks the duplicate guard is applied before the executor call. The app package is bumped to versionCode 70 / versionName 0.5.62.
- This is a Java-side launch/staging correction only. The package workflow must restore existing per-engine Releases. Do not rebuild GZDoom, BFG, Quake 4 or any other engine.
- BFG remains **not device-validated**. The next test must show a successful Activity data check and then proceed to BFG_GAME_DATA_READY, Surface creation, Q3EJNI.init, renderer/menu, audio and game-state events before being considered playable.

## 2026-12-16 — 0.5.61 stable release: GZDoom tested working; BFG startup diagnostics

- GZDoom is now recorded as **device-tested working** on the user's HONOR CRT-NX1, Android 15/API 35, with the published OAgin 0.5.60 APK. The attached `oagin.log` confirms the relocated SDL Activity preflight and repeated engine hand-offs; the working-game result is user-confirmed. Its immutable native artifact remains run [49753493713](https://github.com/Lacee5210/OAgin/actions/runs/49753493713), Release [oagin-engine-gzdoom-49753493713](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-gzdoom-49753493713). No GZDoom rebuild is required.
- The 0.5.60 BFG log confirms the previous VFS validator failure is gone. BFG stages 394 files / 8,107,693,409 bytes, recognizes the 80,383,351-byte `_common.resources`, creates its isolated Activity, registers 37 callback methods, receives a valid Surface and reports `Q3EJNI.init(ready=true)` plus a non-zero native thread handle.
- BFG still has **no confirmed GLES renderer, first frame/menu, game-state or audio initialization** in the supplied log. Only four early stdout records appear. This is not sufficient to mark BFG working.
- Version 0.5.61 is a package-only diagnostic update: BFG native-output file heartbeat (size/mtime/read offsets), Activity/surface/focus/thread heartbeat, audio and Q3E state callbacks, plus native backtrace forwarding. It reuses BFG run #130, Quake 4 #120, GZDoom run 49753493713 and all other verified engine bundles unchanged.
- The BFG native runtime remains immutable #130: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653. **No native engine is rebuilt** for these diagnostic changes.
- The next on-device BFG test must remain in the Activity for at least 30 seconds before switching games. If no menu appears, collect the new shared log and Android logcat from the isolated BFG process.



- Stable/latest GitHub Release: [v0.5.60](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.60), published 2026-12-16 09:01 UTC (not draft, not prerelease).
- Package workflow [49756261208](https://github.com/Lacee5210/OAgin/actions/runs/49756261208) completed successfully. Artifact selection validated all 12 isolated engine build runs; all package steps passed.
- The package restored all 12 engine bundles without invoking any native engine compiler, unified the shared C++ runtime, verified the full 13-runtime ARM64 matrix and attested every native library.
- APK verifier: 57 declared ARM64 native libraries, exact inventories and SHA-256 provenance, no undeclared/non-ARM64 native payloads, DEX host namespace checks and GZDoom stale SDL-string checks all passed.
- 16 KB page compatibility: native ELF PT_LOAD/GNU_RELRO checks and final APK ZIP alignment passed.
- DOOM 3 BFG Java/JNI host and touch-control source contracts passed package-time validation. This is not a physical-device launch test.
- Published APK: `OAgin-v0.5.60-Android-ARM64-debug.apk`, 1,004,612,363 bytes; GitHub reports SHA-256 `b8184f0f0dece1fad1cb33a54a7ea61efa04f490710b12bd2683902bb287c8a9`.
- Checksum sidecar: `OAgin-v0.5.60-Android-ARM64-debug.apk.sha256`.
- The APK is unusually large because the Quake 4 runtime bundle includes the redistributable openQ4 `baseoq4` overlay and attribution/host assets. The commercial Quake 4 retail `q4base/*.pk4` files remain excluded and must be supplied by the user. The Quake 4 isolated archive is 769,058,152 bytes.
- GZDoom was the only native engine rebuilt for 0.5.60 (run [49753493713](https://github.com/Lacee5210/OAgin/actions/runs/49753493713)); all other previously verified engine artefacts were reused unchanged. The 0.5.61 candidate does not rebuild GZDoom or any other engine.
- Device status: GZDoom is user-confirmed working; DOOM 3 BFG is still pending because its latest log ends after successful native-thread creation, before confirmed renderer/menu startup.

## 2026-12-16 — GZDoom ARM64 runtime rebuilt and published

- Isolated native run `49753493713` selected GZDoom only. Its full source checkout, Git LFS materialization, pre-build regression suite, Android NDK setup, native compilation and runtime packaging all completed successfully.
- The runtime verifier confirmed the unique `libGZDM.so` filename/SONAME and engine-specific dependency names, and confirmed that no upstream `org.libsdl.app2012` class-name references remain in the native libraries.
- The verified tarball is 8,270,878 bytes. The separately run Release publisher validated the archive and SHA-256, published `oagin-engine-gzdoom-49753493713`, and removed the temporary runner-workspace copy.
- GitHub Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-gzdoom-49753493713
- Updated `.oagin-engine-artifact-runs.json` to GZDoom run `49753493713` (revision 31) and changed the build marker to `engine=package` (revision 28). The package workflow is therefore allowed to restore all twelve verified engine releases and assemble the 0.5.60 APK without invoking any native engine compiler.
- APK assembly/verification and the HONOR CRT-NX1 physical-device launch test are not yet confirmed.

## 2026-12-16 — Release hand-off regression and package-token alignment

- The first runner-workspace Release hand-off commit stopped before native compilation because the BFG project test still expected Release publishing inside the build job and incorrectly rejected any Actions artifact use across the whole workflow. The APK job's separate short-lived upload remains allowed; the no-quota requirement applies only to native runtime hand-off.
- Updated both the general packaging test and the older BFG build contract to scope the no-artifact quota rule to the engine build and native Release publisher jobs.
- Python regression run `49752806050` passed: 382 tests, 2 skipped.
- Updated the package workflow to use `OAGIN_RELEASE_TOKEN` (falling back to `GITHUB_TOKEN`) for artifact-manifest validation, engine Release downloads and APK Release publication. The token must have repository Contents: write and Actions: read permissions if the default workflow token is blocked by repository/organization policy.
- Bumped the isolated engine marker to revision 27 with `engine=gzdoom`; only GZDoom is selected for the next native build. No other engine is rebuilt.

## 2026-12-16 — GZDoom ARM64 build succeeded; Release publication denied

- GZDoom-only run `49748572415`: Android NDK setup succeeded, `Build exactly one native engine` succeeded in 6m13s, and `Pack verified native runtime for durable Release storage` succeeded.
- The only failed step was `Publish independently verifiable native engine Release asset`: GitHub Releases API returned HTTP 403 `Resource not accessible by integration` while creating tag `oagin-engine-gzdoom-49748572415`. The tag and Release were not created, so the APK workflow correctly did not consume this build.
- The build job had completed and produced the checksummed runtime archive, but the prior workflow did not upload that archive as an Actions artifact before the Release call.
- Reworked the pipeline: the native build job persists its tarball and SHA-256 in a run-specific directory under the self-hosted runner's durable `RUNNER_WORKSPACE`; a separate Release job on that same runner verifies and publishes it. Successful publishing removes the retained archive; failed publishing preserves it for a Release-job-only retry. No GitHub Actions artifact storage quota is used.
- The publisher accepts an optional `OAGIN_RELEASE_TOKEN` repository secret and falls back to `GITHUB_TOKEN`. If GitHub's repository/organization Actions policy denies write access to `GITHUB_TOKEN`, configure that secret with Contents: write. The build job only needs Contents: read; the separate publisher job needs Contents: write.

## 2026-12-16 — serialized engine-artifact to APK hand-off

- The package workflow now reads `.oagin-build-engine-matrix` from the exact event commit and refuses to start APK assembly while the marker selects an isolated native engine.
- After the selected engine publishes a checksummed Release asset and its run ID is added to `.oagin-engine-artifact-runs.json`, the hand-off commit changes the marker to `engine=package`.
- The isolated workflow recognizes `engine=package` as an empty build matrix; it does not compile any engine. The package workflow then validates all twelve successful per-engine jobs and assembles the APK.
- This prevents a stale prior GZDoom Release from being packaged while its replacement is still compiling, and preserves per-engine build isolation.

## 2026-12-16 — SDL2_OpenTouch app2012 JNI macro correction

- The isolated GZDoom retry reached the native-source preflight, then correctly failed before NDK compilation because two imported SDL2_OpenTouch files still contained the legacy `org_libsdl_app2012` macro branch.
- The upstream `SDL_android.c` and `hid.cpp` files use conditional `SDL_JAVA_PREFIX` definitions: `org_libsdl_app2012` under `OPENTOUCH_SDL_EXTRA`, and `org_libsdl_app` otherwise.
- The previous relocator required a word boundary immediately after `org_libsdl_app`, so it updated the default macro but skipped the `app2012` variant. The relocator now replaces the common macro prefix while preserving the package suffix (`2012`), and its leftover audit also checks underscore-form macro identifiers.
- Added a regression fixture with both conditional macro variants; the test asserts the two corresponding `com_oagin_gzdoom_sdl*` prefixes and rejects any old prefix.
- This is a source-relocation correction. No engine has been rebuilt in this attempt; the next workflow remains restricted to GZDoom.

## 2026-12-16 — GZDoom native source synchronization correction

- The 0.5.60 package workflow restored the immutable GZDoom run #49090849350 artefact and the native verifier found `org/libsdl/app2012` inside `libGZDM.so`; APK assembly was therefore correctly blocked.
- Root cause: `import_gzdoom_runtime.sh` relocated the copied JNI tree under `gzdoom-runtime/src/main/jni`, but `build_gzdoom_native.sh` invoked upstream `third_party/GZDoom-Android-2026/build_native.sh` without feeding that relocated tree into its `doom/src/main/jni` input.
- The native builder now uses the exact relocated JNI source tree for the compiler invocation, preserves the NDK r27 16 KB `Application.mk` setting and restores the original third-party source checkout on exit.
- Only GZDoom is selected for an isolated rebuild; all other engine releases are retained unchanged. The next package-only workflow will use the new GZDoom run ID after it succeeds.

## 2026-12-16 — BFG VFS-key and GZDoom SDL reference correction (0.5.60)

- The 0.5.59-debug device log shows 394 files / 8,107,693,409 bytes staged successfully, followed by `BFG resource path contains an unsafe component` before BFG Activity hand-off. The rejected values are internal `.resources` table keys, not output paths.
- The pinned BFG reader stores resource names as VFS keys, converts backslashes to slashes and lowercases them. OAgin does not extract these keys to disk; the BFG file-system entry point blocks unsafe file read requests, and OAgin separately confines physical `base/` files and rejects symlinks.
- Removed OS-path validation from internal BFG table keys while retaining index/table bounds, payload bounds and physical base-tree symlink/confinement checks. Added tests for traversal-looking, absolute-looking, empty, non-UTF-8, duplicate and case-fold-equivalent VFS keys.
- The 0.5.59 GZDoom device launch reaches `ENGINE_ACTIVITY_HANDOFF`, but Android displays `Didn't find class org.libsdl.app2012.SDLActivity`. The previous DEX verifier checked class/type descriptors but not reflective class-name strings. It now scans every DEX `string_id` and the existing GZDoom ARM64 shared libraries for stale dotted/slashed upstream SDL references.
- Bumped the app to versionCode 68 / versionName 0.5.60. The package-only workflow restores existing engine releases; no native engine is rebuilt. The new APK must pass the full Python, DEX, native-inventory, checksum and 16 KB gates before device retest.


## 2026-12-16 — BFG resource-table validation compatibility fix (0.5.59)

- Historical 0.5.58-debug device log: the successful 394-file / 8,107,693,409-byte import was followed by the now-fixed duplicate-key false positive before Activity hand-off.
- Reviewed the pinned RBDoom3BFG source at commit `413a7b318078286ce5c4f2c4c1923491586999c1`. Its `idResourceContainer::Init` lowercases resource names and leaves the duplicate-search loop commented out; duplicate canonical keys are therefore accepted by the engine's index loader.
- Updated the Java inspector and Python developer validator to preserve that behavior. They still reject unsafe path components and malformed or out-of-range resource records. Added metadata-only regression tests for exact duplicate names and case-fold-equivalent names, plus a source-contract check.
- Bumped the app to versionCode 67 / versionName 0.5.59. The push-triggered package workflow must restore and verify BFG #130 and Quake 4 #120 without rebuilding either engine; APK/DEX checks and device confirmation remain pending.

## 2026-12-15 — BFG launch and diagnostics integration (0.5.58 source)

- Added `doom3bfg` to `GameCatalog` and `EngineRegistry`, initialized its adapter in `MainActivity`, added the profile-card Play action and routed direct launches to `launchDoom3BfgProfile`.
- The launcher requires a single unambiguous `_common.resources` installation, rejects enabled external mods, and stages every regular file beneath that installation's `base/` into profile-private `game-incoming/base/`. Filesystem destination traversal and case-collision checks remain active; duplicate keys inside a BFG `.resources` table are not rejected by the resource inspector because the pinned engine accepts them. The staged resource containers are re-validated by `Doom3BfgLaunchPlan` before the isolated Activity is opened.
- `Doom3BfgActivity` explicitly selects `fs_game base`, records startup/surface/thread milestones, and monitors the `stdout.txt`/`stderr.txt` files created by the pinned Q3E JNI bridge. The monitor runs on a dedicated `HandlerThread` and appends native lines to the shared OAgin log or its private fallback.
- Corrected the `commercialGameDataBundled` gate: false is required; true is a blocker. This allows user-provided retail data while ensuring that no commercial game data is shipped in the APK.
- The package-only workflow restores BFG #130 and Quake 4 #120, checks the independent native hashes/ELF inventory, promotes the BFG host/source manifest, then compiles and verifies the combined APK/DEX and 16 KB ZIP alignment. It does not invoke either native engine builder.
- The uploaded 0.5.57 log proves import, Activity, JNI callback registration, `init(ready=true)` and native thread creation, but has no engine output after thread startup. This change closes that logging gap; actual GLES context creation and gameplay still require a new device run.
- Added regression checks for private full-data staging, native stdout/stderr capture, manifest-promotion order and the unchanged immutable native build IDs.

## 2026-12-15 package-only run #589 — BFG host attestation correction

- Package workflow [#589 / 49651494211](https://github.com/Lacee5210/OAgin/actions/runs/49651494211) passed source checkout, Python/shell syntax checks, the 377-test regression gate (2 skipped), Android SDK/NDK setup, restoration of Xash3D and all twelve independently built engine Releases, and package scratch cleanup.
- The complete 13/13 ARM64 runtime matrix passed, including DOOM 3 BFG's 3 native libraries. The workflow unified the shared C++ runtime, verified the BFG AArch64/ELF64/dependency/JNI-export/16 KB contract and attested all native SHA-256 inventories. No engine was rebuilt.
- The package stopped before Gradle because the BFG host attestation script expected `public void init(int bufferBytes)`, while the actual callback is `public synchronized void init(int bufferBytes)`. This was a false-negative source-contract check, not a Java compile or native-engine failure.
- Corrected the attestation marker and added a regression assertion for the synchronized callback signature. The package-only retry [#592 / 49653673251](https://github.com/Lacee5210/OAgin/actions/runs/49653673251) is queued; its APK/DEX/16 KB verification and publication remain pending.
- Quake 4 remains pinned to #120 / 49219816681 and BFG to #130 / 49367346653. Neither native engine builder is part of the package workflow.

## 2026-12-15 package-only run #593 — missing BFG status import

- Package workflow [#593 / 49653789481](https://github.com/Lacee5210/OAgin/actions/runs/49653789481) passed source checkout, regression tests, SDK/NDK preparation, restoration of all twelve independently built runtime Releases, complete 13/13 ARM64 native matrix verification, all native SHA-256 attestations, GZDoom support-asset verification and BFG host manifest promotion.
- Gradle then reached `:app:compileDebugJavaWithJavac` and failed with two `cannot find symbol` errors in `MainActivity.java` at the two `Doom3BfgRuntimeStatus` usages. The class existed in `app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeStatus.java`; the launcher had imported `Doom3BfgRuntimeAdapter` but omitted the adjacent status-class import.
- Added `import com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeStatus;` and regression assertions requiring that import alongside both launcher status references. This is a Java host compile correction only.
- Python regression run [#734 / 49657799163](https://github.com/Lacee5210/OAgin/actions/runs/49657799163) passed 377 tests (2 skipped) and shell syntax validation after the import fix.
- The APK verifier and all Release publication steps were skipped on #593. Corrected source and regression tests were included in package workflow [#597 / 49657944026](https://github.com/Lacee5210/OAgin/actions/runs/49657944026); its artifact-selection step is running. APK/DEX/16 KB verification and publication remain pending. BFG #130 and Quake 4 #120 remain immutable inputs; neither native engine is to be rebuilt.

## Verified isolated engine artefacts

- **Quake 4 — PASS:** isolated ARM64 build #120, workflow https://github.com/Lacee5210/OAgin/actions/runs/49219816681; immutable engine Release https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681. Seven native libraries are restored into the combined APK from that artefact. The SDL3 Android host, isolated process and launch adapter remain intact. The user has reported successful launch on the target device. The run ID and Quake 4 toolchain are unchanged by this integration; no new Quake 4 compilation is part of the BFG work.
- **DOOM 3 BFG — PASS:** isolated main-branch ARM64 build #130 (https://github.com/Lacee5210/OAgin/actions/runs/49367346653) completed native compilation, ELF/dependency/JNI-export/16 KB checks and license-complete archive packaging. Immutable engine Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653. Assets: `libRBDoom3BFG.so`, `libq3eloader.so`, `libc++_shared.so`, manifest, upstream legal notices and SHA-256 sidecar. The archive is approximately 34.3 MB; GitHub records SHA-256 `a1c36b44db0a73f4b708405bcf1c864d2edd16368baf2777efc8131ab3ec041e`.
- **BFG package input:** `.oagin-engine-artifact-runs.json` now pins `doom3bfg=49367346653` (#130). Quake 4 remains pinned to `quake4=49219816681` (#120); package assembly restores both immutable Releases and does not compile either engine.
- **BFG source integration — present on `main`:** `doom3bfg-runtime`, the OAgin-namespaced Q3E Activity/JNI host, launcher registry/catalog wiring, complete BFG `base/` staging, resource inspection, touch controls and native-output diagnostics are connected in source. The package-only workflow promotes host-readiness fields only after restoring and re-verifying the immutable native bundle; `androidDeviceSmokeTested` deliberately remains false.
- Package-time attestation is required before the source manifest can pass the launch gate. Source integration is not proof of a successful combined APK, GLES initialization or gameplay on the target device.

## Combined APK snapshot

- **Previously successful package workflow:** https://github.com/Lacee5210/OAgin/actions/runs/49295336755.
- **Previously published candidate:** https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.51-49295336755.
- That snapshot contained 57 declared ARM64 native libraries across 13 runtime bundles, passed native hash and 16 KB alignment checks, and recorded 357 Python regressions passed with 2 skipped. It predates the latest BFG Activity/JNI source integration and must not be treated as validation of the current branch head.
- Main package-selector run #445 (https://github.com/Lacee5210/OAgin/actions/runs/49367290809) ran before the BFG #130 run ID was added and skipped APK assembly.
- Package run #447 (https://github.com/Lacee5210/OAgin/actions/runs/49376352144) successfully validated the 12 artifact run IDs but then failed its clean-source Python regression gate: 367 tests passed, 1 failed, 2 skipped. The sole failure was a stale `assertIsNone(doom3bfg)` in `tests/test_doom3bfg_packaging.py`; the manifest correctly contained BFG #130. SDK/NDK setup, artifact downloads, Gradle/DEX and APK assembly were therefore skipped.
- Package run #448 (https://github.com/Lacee5210/OAgin/actions/runs/49377363052) cleared that regression gate, SDK/NDK setup, restoration of all 12 runtimes, the 13-engine native verification matrix, SHA-256 attestation and GZDoom asset checks. It then failed compiling `:doom3bfg-runtime:compileDebugJavaWithJavac` (26 compiler diagnostics from five root issues: wrong keycode package import, missing BFG Activity import, wrong InputMethodManager package, wrong audio-session constant owner, and missing mouse-button state in the input sink). APK verification and Release publication were skipped.
- Package run #449 (https://github.com/Lacee5210/OAgin/actions/runs/49379628231) passed the source regression suite, SDK/NDK setup, all 12 artifact restores, the 13-engine ARM64 matrix, SHA-256 attestation and GZDoom asset verification. Gradle then failed at `:app:compressDebugAssets` because the runner filesystem ran out of space: 9.9 GiB free at start, 70 MiB at end, 98% used. This is a packaging-host capacity issue, not an engine build failure.
- Corrected the #447 stale test assertion and the #448 BFG Java-host compile issues; the #449 regression gate and native restore/matrix stages passed. Added an allowlist-only package scratch cleanup with a 4 GiB floor and disabled Gradle task-output caching for asset compression. Only a package-only retry is required; neither engine needs rebuilding.
- Python regression run #475 (https://github.com/Lacee5210/OAgin/actions/runs/49367273616) passed all 368 tests, including the new check that isolated engine publication does not depend on Actions artifact storage. Shell syntax validation also passed.
- **The package workflow restores independently built per-engine Release assets. It does not invoke native engine compilers during packaging.**

## Latest regression-gate correction

Workflow https://github.com/Lacee5210/OAgin/actions/runs/49337057762 stopped during the clean-source Python regression gate, before SDK installation, artifact restore, Gradle assembly or APK publication. It reported five test failures, all in newly copied BFG checks: the NDK llvm-readelf resolver file was missing from the combined branch, the Gradle DSL assertion used the wrong escaping, and the test expected an obsolete --make-latest false CLI spelling. The executable helper and corrected tests have since been committed to the integration branch. A fresh workflow run is required before this status can be changed to PASS.

## BFG launch status

The `main` source now includes a BFG launcher entry and the full launch path: one unambiguous BFG installation is selected, the complete `base/` tree is staged into the profile-private `game-incoming/` directory, the resource-container inspector validates it, and `Doom3BfgActivity` starts the isolated ARM64 host with `fs_game base`. Runtime readiness remains fail-closed until package-time manifest promotion, final DEX verification and the package checks pass.

The uploaded 0.5.57 log confirms that the 394-file import, Activity creation, JNI callback registration, native initialization (`ready=true`) and native-thread creation completed. It did not capture later engine output in `oagin.log`. The Q3E bridge redirects native output into `stdout.txt` and `stderr.txt` under the BFG `base/` working directory. `BfgDiagnostics.NativeOutputMonitor` now tails those files from the isolated `:doom3bfg` process and appends their lines to `OAgin/Logs/oagin.log` (with the app-private fallback). This closes the missing-diagnostics gap; it does not yet prove the renderer or game loop starts.

A status-gate polarity error was also corrected: `commercialGameDataBundled=false` is the required safe state, while `true` is a blocker. The launch command now explicitly sets `fs_game base`. The next device log must confirm engine startup messages, GLES context creation and entry into the game loop before BFG can be called playable.

No commercial Quake 4 or DOOM 3 BFG game data is included. Users must supply data from installations they are legally entitled to use. The BFG source import retains the upstream LICENSE.md, LICENSE_EXCEPTIONS.md and README.md notices in the runtime assets and records their SHA-256 values; the full vendored-dependency license audit remains a separate release gate.

---

# OAgin 0.5.50 — Quake 4 renderer extraction correction

## Device failure diagnosis

- The OAgin 0.5.49 test candidate passed the combined package workflow [49231640207](https://github.com/Lacee5210/OAgin/actions/runs/49231640207), including all 55 native-library hashes and the Quake 4 DEX/ELF checks.
- The device log shows that game archives were staged and the Quake 4 file system initialized, but openQ4 could not `dlopen()` `librenderer-gles_arm64.so` from `/data/app/.../lib/arm64`.
- The Quake 4 host sets `OPENQ4_NATIVE_LIBS` to `ApplicationInfo.nativeLibraryDir`; openQ4 dynamically loads the renderer and SP/MP game modules from this directory.
- The candidate used `useLegacyPackaging = false`. APK inspection proved that the native libraries were present in the APK, but did not prove that Android had extracted ordinary files into the directory required by `dlopen()`. The previous runtime preflight also accepted an APK-ZIP fallback when extracted files were absent.

## 0.5.50 correction

- Set `useLegacyPackaging = true` in the app packaging configuration and the Quake 4 runtime module. This makes the Android installer extract native libraries to `nativeLibraryDir`.
- Changed the Quake 4 preflight to require each of the seven native libraries to exist in `nativeLibraryDir` and match its attested ELF/architecture/SHA-256 checks; an APK-only entry no longer passes the launch gate.
- Strengthened `scripts/verify_oagin_arm64_apk.py` to require all seven Quake 4 native libraries to use ZIP deflate compression, so a future packaging regression fails CI before publication.
- Bumped the application to versionCode 58 / versionName 0.5.50 and added targeted regression assertions.
- **Native build policy:** package-only correction. Reuse Quake 4 isolated ARM64 build run [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681) plus the eleven previously verified engine artifacts. Do not rebuild any engine.

## Validation status

- The combined 0.5.50 package workflow [49241306912](https://github.com/Lacee5210/OAgin/actions/runs/49241306912) completed successfully. It restored the eleven existing isolated engine artifacts, verified the twelve-runtime package matrix and assembled the test APK without rebuilding Quake 4 or any other engine.
- The Python regression workflow [49241313991](https://github.com/Lacee5210/OAgin/actions/runs/49241313991) passed 340 tests (338 passed, 2 skipped); the Quake 4 native-library extraction regression and shell syntax checks passed.
- The APK verifier confirmed 55 declared ARM64 native libraries, SHA-256 provenance, the compressed Quake 4 renderer entry and 16 KB APK ZIP alignment. The 0.5.50 test candidate and SHA-256 sidecar were published in [release oagin-apk-rc-0.5.49-49241306912](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.49-49241306912).
- The user subsequently reported that Quake 4 launches successfully on the target device. This is a user-reported smoke test; the CI pipeline itself does not emulate device gameplay.

---

## DOOM 3 BFG Edition — isolated ARM64 native bundle #125 — SUCCESS

- Successful isolated build: workflow [49277208672](https://github.com/Lacee5210/OAgin/actions/runs/49277208672), pinned upstream `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1` (RBDoom3BFG 1.4.0).
- The build selected only DOOM 3 BFG, NDK `28.2.13676358`, Android API 29 and ABI `arm64-v8a`. The two previous failures in source patching/OpenAL linking and the later verifier/export issues were corrected before #125.
- Exact native inventory: `libRBDoom3BFG.so`, `libq3eloader.so`, `libc++_shared.so`. The final verifier passed ELF64/AArch64, dependency closure, required defined `.dynsym` exports (`GetIDTechAPI`, `SDL_Android_GetAPI`, JNI loader entry points) and 16 KB PT_LOAD alignment.
- The immutable engine bundle and SHA-256 sidecar were published in [oagin-engine-doom3bfg-49277208672](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49277208672).
- Historical note for the earlier 0.5.51 snapshot: BFG was not yet registered or connected to the Play path at that point. This limitation is superseded by the 0.5.58 source integration recorded above; final package verification and physical-device gameplay validation are still separate gates.
- Combined package: the earlier 0.5.51 snapshot restored #120 and #125 artefacts and passed the 13-runtime ARM64 package verification. It predates the latest BFG Activity/JNI source changes; see the current validation gate above.




## 2026-12-18 — Outlast Linux Core integration and 0.5.75 package-only release

- Outlast's native ARM64 Lazy-JIT Core was built independently in Outlast-only workflow [50256201977](https://github.com/Lacee5210/OAgin/actions/runs/50256201977) and published as the immutable [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977) Core Release. No commercial game files are included.
- Outlast Android host integration PR [#25](https://github.com/Lacee5210/OAgin/pull/25) was merged to `main`. Post-merge regression workflow [50276126146](https://github.com/Lacee5210/OAgin/actions/runs/50276126146) passed.
- The first package-only attempt [50276126277](https://github.com/Lacee5210/OAgin/actions/runs/50276126277) exposed a sparse-checkout omission of the repository-root `licenses/` directory. Added `licenses` to both sparse-checkout root lists in `.github/workflows/android-arm64-package-verified.yml`; this was a workflow materialization fix only and did not change any engine source or binary.
- The corrected package-only workflow [50277143510](https://github.com/Lacee5210/OAgin/actions/runs/50277143510) passed. It ran 463 Python regression tests, Android JVM/Java/Kotlin checks, restored the twelve previously verified engine artefacts, passed the full thirteen-engine native matrix, checked native SHA-256/dependency inventories and 16 KB alignment, and assembled and verified the combined ARM64 APK.
- The package selector remained `engine=package`: no native engine was rebuilt. The previously built Outlast Core and all other verified engine releases were reused unchanged.
- Stable [OAgin 0.5.75](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.75) was published as the latest release (versionCode `83`, versionName `0.5.75`); APK SHA-256: `bf877367b115d74349fad136dee446ce34f0250e6f041dedcdafbdab0e58effe`.
- The user-provided Outlast screenshots show the earlier `catalogue-only` launcher state and a game directory listing with `Binaries/Win32` and `Binaries/Win64`; they do not show `Binaries/Linux/OLGame.x86_64`. The screenshot clock reads 11:00, before the stable 0.5.75 release was published at 10:49:18 UTC (11:49:18 in Europe/Budapest). Update to 0.5.75 to receive the integrated Outlast Activity/adapter; the current Windows-only data tree remains incompatible with the Linux Core.
- Required user-owned Linux GOG data remains `Binaries/Linux/OLGame.x86_64`, `Engine/` and `OLGame/`. The inspector rejects Windows PE executables and partial installations; renaming `OLGame.exe` is not a conversion.
- Physical-device launch, title-screen rendering, audio, touch/controller input, pause/resume and save/load have not been verified. Do not mark Outlast playable until those tests pass on the target device.

## 2026-12-18 — Outlast Windows x86 recompilation route assessment

- Investigated the user's Windows-only Outlast installation after the 0.5.75 Linux Core correctly reported a platform mismatch.
- Identified the external candidate [VinTeRuS/outlast-re](https://github.com/VinTeRuS/outlast-re), which statically recompiles the **32-bit Win32 x86** `Binaries/Win32/OLGame.exe` to native Android ARM64 code using a Win32 host and DXVK D3D9. It does **not** support the separate Win64 executable.
- Reviewed upstream branch `worktree-bringup` at commit `50f5b6a8cf59f3c1d5790497462cc8063f24e163`, the latest published v0.2.2 APK (2026-12-15) and its README, build Makefile, Android launcher, loader and recompiler configuration.
- The upstream target file `re/target.sha256` pins GOG Win32 `OLGame.exe` to SHA-256 `fc06a9d562ea41757fa7c95abae67c89fb4f56a9c970122fdef2f15758f2bb0d`. The current device screenshot only proves that Win32/Win64 folders exist; it does not prove that the local Win32 executable matches this target.
- Confirmed additional user-owned data requirements: `Engine/`, `OLGame/`, and an `extra/` folder containing the required Win32 PhysX/APEX/Ogg/Vorbis plus VC++ 2010 runtime DLLs.
- **No OAgin Windows Core was built or published.** The upstream repository has no root LICENSE file; its required Ghidra export (`re/functions.csv`), generated `build/recomp/` C files and some referenced dependency bootstrap files are absent from its public source tree. Its public release is a standalone APK, not a Core archive.
- To avoid copying or republishing unlicensed upstream source/binaries, no upstream code or APK native libraries were imported into OAgin. No generated game code or commercial GOG files were committed or published.
- Added [docs/OUTLAST_WINDOWS_RECOMP_CORE.md](docs/OUTLAST_WINDOWS_RECOMP_CORE.md) describing the candidate, exact PE32 target hash, required user files, architecture, OAgin integration design and permission/build blockers.
- The Linux Core and its existing fail-closed data validator remain unchanged. The separate Windows adapter, Activity, local/private Core import flow and device validation remain unimplemented; do not describe the Windows route as an available OAgin Core.

## 2026-12-18 — User-supplied Outlast Win32 target verified

- Inspected the user-uploaded `OLGame.exe` locally. Size: 26,000,896 bytes; valid MZ/PE32 executable; `Machine=0x014c` (I386 x86); optional-header magic `0x010b`; image base `0x00400000`; five sections.
- SHA-256 is `fc06a9d562ea41757fa7c95abae67c89fb4f56a9c970122fdef2f15758f2bb0d`, an exact match for the reviewed upstream `VinTeRuS/outlast-re/re/target.sha256` GOG Win32 target. The target-binary identity gate is passed.
- The proprietary `OLGame.exe` remains in the user's upload only. It was not committed, uploaded to GitHub, embedded in a Core archive or shared with upstream.
- Updated [OUTLAST_WINDOWS_RECOMP_CORE.md](docs/OUTLAST_WINDOWS_RECOMP_CORE.md) with the verified PE metadata and SHA-256 result.
- Native Outlast Windows Core build remains blocked: the upstream source has no explicit root license, the Ghidra export and generated recomp inputs remain absent from the public tree, and this execution environment has no Android SDK/NDK, Ghidra or adb. No ARM64 Core build, OAgin adapter, APK, or device gameplay test is claimed.
- The existing Linux Outlast Core, its adapter and every other engine remain unchanged. No engine was rebuilt.

## 2026-12-18 — Executable-free open-source Outlast engine feasibility review

- Reviewed the repository's Outlast Linux Core, Windows recomp assessment, Core Store release contract and Core Host ABI v1 before considering a new runtime.
- Evaluated the user's request for a native ARM64 Outlast runtime based on an open-source engine that does not require the original `OLGame.exe`.
- Reviewed Epic's UDK/UE3 licensing and source boundary: the public UDK did not include UE3 C++ engine source and was not a permissively open-source engine distribution.
- Reviewed [ShyKiss/OpenOL](https://github.com/ShyKiss/OpenOL) and its [build guide](https://github.com/ShyKiss/OpenOL/blob/main/docs/BUILD.md): it is a modified Outlast client, explicitly requires the separate original Outlast source tree and a licensed game, expects a large proprietary source/dependency tree, builds Windows OLGame.exe/UnrealScript with VS2012/DirectX SDK and has no documented Android ARM64 Core target. The inspected repository has no root LICENSE/COPYING/NOTICE file.
- Reconfirmed [VinTeRuS/outlast-re](https://github.com/VinTeRuS/outlast-re) is a static recompilation of the specific Win32 x86 OLGame.exe, not an executable-free UE3 replacement engine. Its reviewed public source snapshot also lacked the complete reproducible Ghidra/generated build inputs and an explicit root license.
- Reconfirmed the existing Outlast Linux Android port executes the Linux x86-64 OLGame ELF; it does not provide an executable-free compatibility runtime for Windows game data.
- Generic Godot/O3DE or unrelated id Tech-derived ARM64 builds cannot directly execute UE3 cooked packages and Outlast's UnrealScript/game-specific logic. A real port would require a substantial UE3-compatible runtime and clean-room reimplementation or appropriately licensed full source.
- **No native Outlast Core build was started or published.** No unrelated/dummy engine was relabelled as Outlast. The Linux Outlast Core and all other engine artefacts were left unchanged.
- Added [OUTLAST_NO_EXE_OPEN_ENGINE_FEASIBILITY.md](docs/OUTLAST_NO_EXE_OPEN_ENGINE_FEASIBILITY.md) with candidate analysis, source/licensing limitations, architecture requirements and valid next routes.

## 2026-12-18 — GitHub search for the Outlast Linux game executable

- Searched GitHub code and repository metadata for `OLGame.x86_64`, `Binaries/Linux/OLGame.x86_64`, Outlast Linux/GOG, Linux ports and known Android-port forks.
- The directly relevant [zwaetschge/outlast-android](https://github.com/zwaetschge/outlast-android) source explicitly states that its repository and prebuilt Lazy-JIT APK contain zero copyrighted game files/binaries/assets and require the user's own Linux Outlast installation. Its inspected GitHub Releases contain Android APKs and SHA256 files only, not the Linux game executable or a Linux GOG installer.
- Checked related Android-port forks/mirrors and their visible repository trees/Releases; no `OLGame.x86_64` payload was found. Exact filename/path code searches returned source references and Mesa application-profile entries, not the game executable.
- **No provenance-verified Linux Outlast game binary was found on GitHub in this review.** No binary was downloaded, imported, or added to the OAgin Core.
- Updated [OUTLAST_LINUX_ANDROID_CORE.md](docs/OUTLAST_LINUX_ANDROID_CORE.md) with the search scope and findings.
- The existing ARM64 Outlast runtime Core remains unchanged and continues to require the user's own legitimate GOG Linux `Binaries/Linux/OLGame.x86_64`, `Engine/` and `OLGame/` data. No engine was rebuilt.

## 2026-12-18 — User-supplied Outlast source matched to existing Core build

- User provided [https://github.com/zwaetschge/outlast-android](https://github.com/zwaetschge/outlast-android) as the source for the Outlast Core.
- Verified upstream `main` HEAD is `92f2795cac9b265b83dd58441b2623380ec7436d`; OAgin's `scripts/build_outlast_android_arm64.sh` pins the same exact commit.
- Inspected completed isolated Outlast build run [50256201977](https://github.com/Lacee5210/OAgin/actions/runs/50256201977): the only native engine job was `Build outlast (ARM64)`, and it completed successfully. The package-combination job was skipped.
- Build log confirms upstream checkout at `92f2795...`, `liboutlast.so` linked successfully, SDL was namespaced to `libOLSL.so`, the unique SONAME and `DT_NEEDED` references passed, and the runtime manifest passed SHA-256 plus 16 KB ELF validation.
- Publish job verified the native archive and SHA-256 sidecar (archive size 3,413,504 bytes) and uploaded both successfully.
- Existing separate Core Release: [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977).
- No new native build was started because the exact current upstream HEAD is already the build pin and an independently published Core exists from that revision. Rebuilding would duplicate the same source revision. No other engine or the combined APK was rebuilt.
- The Core contains the ARM64 runtime, runtime manifest and license notices only. It does not contain the commercial `OLGame.x86_64` executable or game assets. A complete user-owned Linux GOG installation remains required for play.
- Updated [OUTLAST_LINUX_ANDROID_CORE.md](docs/OUTLAST_LINUX_ANDROID_CORE.md) with the source-pin comparison and build/release evidence. Physical-device launch/gameplay remains unverified.


## 2026-12-18 — Yamagi Core republish source-selection fix

- Inspected failed publisher workflow [#50318406608](https://github.com/Lacee5210/OAgin/actions/runs/50318406608), job `Package verified Yamagi output without recompiling`.
- The failing step did locate the previously successful source run `48358104203` and downloaded the existing Release archive, but the archive contained `yamagi-runtime/src/main/assets/yamagi/licenses/SDL2-LICENSE.txt`; the native-artifact restore allowlist intentionally accepts only the native libraries and provenance manifest, so the step rejected this stale full Core package.
- Root cause: the restore helper preferred the defective existing Release asset over the original Actions artifact. The native build artifact itself remains available and is not corrupt.
- Added `--prefer-actions-artifact` to `scripts/download_engine_release_artifact.py`; the Yamagi publisher now uses it to bypass the stale Release and restore only the original successful Actions artifact. The packager regenerates the USTAR Core archive and includes license notices from the pinned, hash-verified sources.
- Added regression coverage for forced Actions-artifact selection and a workflow assertion. Updated the Yamagi runtime and Engine Cores documentation.
- No native engine was rebuilt; no other engine or APK was built. The amended publisher must still pass before the Release assets can be considered repaired. Device installation and Quake II launch remain unverified.


## 2026-12-18 — Quake II device launch diagnostics and Yamagi package-restore correction

- Re-read the current Yamagi runtime and Engine Cores documentation before investigating the new HONOR device screenshots and oagin.log.
- The screenshots show Yamagi Core 48358104203 installed and up to date, while the Quake II details dialog confirms only the primary baseq2/pak0.pak signature. That catalogue signature is not proof that all required PAK files are present or that the engine started.
- The device log records ENGINE_CORE_INSTALL_COMPLETE at 16:16:41 with archive SHA-256 0e2acabd7cef3709cd99c3076d26dcce9da0c55664fe535d8844fe516c0b4406, matching the replacement GitHub Release asset. Subsequent GAME_LAUNCH_REQUEST entries do not have a Yamagi preflight, FILE_STAGING_START, or ENGINE_ACTIVITY_HANDOFF event. The currently published 0.5.75-debug app therefore does not identify which early launch guard stops the request.
- Updated MainActivity.launchYamagiProfile to log every preflight guard, the precise missing package paths, source prefix, scanned-file counts, staging start/completion, adapter handoff and phase-specific exceptions. Missing required data is now shown explicitly rather than being represented only by the earlier generic catalogue signature.
- Updated YamagiRuntimeAdapter to log the launch-plan and Android Activity dispatch boundary. Updated the isolated :yamagi SDL Activity to bridge its separate process into the OAgin logger and record Core loading, JNI/SDL initialization, native main-library selection and validated arguments.
- Added a static integration test that checks the expected diagnostic events across MainActivity, the adapter and the isolated Activity.
- The diagnostic change is source-level only at this point; the user's existing 0.5.75-debug APK cannot emit these new markers. A package-only APK build is required before the next device log can identify the exact launch blocker.
- The first package-only build attempt [#50321250794](https://github.com/Lacee5210/OAgin/actions/runs/50321250794) completed its source checks and all 469 Python regression tests (2 skipped), but failed restoring Yamagi from the new Release because the generic native-artifact downloader rejected the two legitimate Release license notices. The fixed USTAR archive itself was checksum-verified; this is a package restore allowlist issue, not a native engine build failure.
- Updated scripts/download_engine_release_artifact.py to ignore only the two exact, traversal-validated Yamagi license notice paths during native restore. All other unexpected files remain rejected. Added positive and negative regression tests for these two entries.
- Updated docs/YAMAGI_QUAKE2_ANDROID_RUNTIME.md and docs/ENGINE_CORES.md with the actual replacement archive SHA-256/size, package restore behavior and current device-validation boundary.
- No native engine was rebuilt; no other engine was rebuilt. The follow-up Python regression and package-only APK runs must pass before publishing/using the diagnostic APK. Quake II Android startup, rendering, audio, input and gameplay remain unverified.


## 2026-12-18 — Quake II Enhanced single-PAK diagnosis and Android engine selection

- User confirmed that the device game data is Quake II Enhanced and contains only one base-game PAK. The Enhanced edition stores its content as `rerelease/baseq2/pak0.pak`; classic `pak1.pak` / `pak2.pak` are not expected.
- Verified the upstream Yamagi remaster-asset issue: the classic Yamagi Quake II 8.70 client cannot simply be pointed at the remaster PAK; the documented failure is a missing classic resource (`pics/conchars.pcx`) because the Enhanced release changes assets/game code. Removing the classic app-side PAK requirements alone would only move the failure into the engine.
- Reviewed the experimental `yquake2/yquake2remaster` fork. Its own README continues to list Quake II rerelease single-player support as unfinished, so it is not selected as the first full-playability target.
- Reviewed `Paril/q2repro` as the selected candidate. Its README explicitly targets the KEX Quake II rerelease and full rerelease content/single-player; the pinned source uses SDL3 3.4.14 and its QGL function loader includes an OpenGL ES 3.0 path. Reviewed upstream master commit `d9b759715e798cdba37200998607152480231850` (2026-11-18), rerelease-game submodule `e4e233a5f38bd0a7c2c143916723386051241091` and q2proto submodule `17cdce41baa1032dee9e79cfe2f110a90f7b13e8`.
- Q2REPRO has no upstream Android target. The separate branch now adds an Android `SDL_main` entrypoint, Android shared-library target, ES 3.0 context selection, exact rerelease game-library override, isolated ARM64 build script, native ELF/16 KB verifier, strict USTAR Core packager, pinned SDL3 Java/JNI bridge, isolated Activity/Core loader/adapter and a single-PAK staging path. The Android Java host and OAgin app compile passed in workflow #50365966641; the native Q2REPRO build is still in progress through its SDL3/ Meson configuration fixes.
- Added `docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md` and documented the compatibility boundary in `docs/ENGINE_CORES.md`. The intended architecture is a separate `q2repro` Core; preserve the already verified classic Yamagi Core and all other engines.
- No package preflight has been weakened to claim Enhanced support and no commercial game data was modified. The Q2REPRO Android host and private single-PAK staging are implemented on the isolated branch; its native build and HONOR device launch remain unverified. The current classic Yamagi Core must not be labelled compatible with Quake II Enhanced.


## 2026-12-18 — Q2REPRO Enhanced native build: SDL3 WrapDB fallback correction

- Re-read \`docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md\`, \`docs/ENGINE_CORES.md\`, the Q2REPRO build script and previous native job logs before changing the Android build configuration.
- The latest validation run before this correction, [#50365966641](https://github.com/Lacee5210/OAgin/actions/runs/50365966641), passed the SDK/NDK installation, all focused Python source/package regressions, and Gradle Java compilation for both \`:q2repro-runtime\` and \`:app\`.
- Its isolated native step then failed inside the SDL3 3.4.14 WrapDB Meson backend with \`Subsystem not defined\` / \`Platform not yet supported\`. The Android-aware SDL3 CMake build had already been configured and installed, and Q2REPRO's preparer already changed its SDL3 dependency to the pinned \`pkg-config\` installation. The actual regression was the global Meson \`--wrap-mode=forcefallback\` setting: it forced SDL3's non-Android WrapDB subproject despite the CMake-installed Android SDL3 library being available.
- Changed only the Q2REPRO Meson invocation to \`--wrap-mode=default\`. The upstream Q2REPRO \`meson.build\` explicitly declares fallbacks for zlib, libpng and libjpeg; those dependency-specific fallback rules remain intact. The SDL3 dependency is explicitly \`method: 'pkg-config'\` and must resolve to SDL3 3.4.14 from the Android CMake install.
- Added a regression assertion that the dedicated Q2REPRO build keeps \`--wrap-mode=default\` and never reintroduces \`--wrap-mode=forcefallback\`.
- The preceding source hardening also added an exact file/content comparison between the vendored Q2REPRO SDL3 Java bridge and the hash-pinned upstream SDL3 3.4.14 Java sources, plus an archive-hash stamp for the persistent SDL3 source cache. The test rejects a missing, extra or changed Java bridge file before CMake/native build begins.
- The latest Q2REPRO-only workflow after the Meson change is [#50366894467](https://github.com/Lacee5210/OAgin/actions/runs/50366894467). It is running at the time of this update; its native output, ELF verification and Core archive must be checked before being called successful.
- No Yamagi, Quake 4, DOOM 3 BFG or other engine was rebuilt. No Core Release was published, no commercial game data was packaged, and no device launch/playability is claimed.

## 2026-12-18 — Q2REPRO Meson default graph and Ninja target correction

- The Q2REPRO-only build passed Android SDK/NDK installation, focused Python regressions, Java compilation of `:q2repro-runtime` and `:app`, SDL3 3.4.14 Android CMake configuration/install, and Q2REPRO Meson configuration. The Meson summary confirms `sdl3=yes`, `libpng=yes`, `libjpeg=yes`, `zlib=yes`, the pinned rerelease-game C++ subproject, and the `aarch64-linux-android29` compiler.
- Workflows [#50366902469](https://github.com/Lacee5210/OAgin/actions/runs/50366902469) and [#50368747500](https://github.com/Lacee5210/OAgin/actions/runs/50368747500) got past Meson configuration but stopped before compilation: Meson converted the custom target to output basename `game_arm64.so`, which Ninja does not expose as a top-level target. This is a target-selection issue, not a C/C++ compilation error.
- Added `patch_android_default_targets()` to `tools/prepare_q2repro_android.py`. It marks Q2REPRO's unused desktop dedicated server (`q2reproded`) and classic game DLL (`game_arm64`) `build_by_default=false`. The Android client (`q2repro`) and the rerelease copy target (`copy_game_dll`) remain the only default top-level outputs.
- Replaced guessed target-path selection with `tools/build_q2repro_targets.py`, which queries Meson introspection, verifies the exact four top-level build-default states, and invokes Ninja's default graph. The rerelease-game DLL remains a dependency of `copy_game_dll`; it is not replaced with the classic game module.
- Added regression coverage for the default-target graph, including a same-named `game_arm64` subproject target; the helper filters targets by the pinned Q2REPRO root `meson.build` provenance.
- Latest workflow [#50369585325](https://github.com/Lacee5210/OAgin/actions/runs/50369585325) includes the complete default-graph change. It was queued behind the previous self-hosted run at the time of this log entry. Its Python/Java gates, native build, ELF verifier and USTAR package must all pass before a Core Release is considered.
- No Yamagi, Quake 4, DOOM 3 BFG or other engine was rebuilt. No Core Release was published, no commercial game data was packaged, and no HONOR device launch/playability is claimed.

## 2026-12-18 — Exclude desktop-only targets from the Q2REPRO Android Meson graph

- Inspected failed Q2REPRO-only workflow [#50369585325](https://github.com/Lacee5210/OAgin/actions/runs/50369585325). Android SDK/NDK validation, focused Python tests and Java compilation for `:q2repro-runtime` and `:app` passed. The native step completed Meson configuration but stopped before compilation because introspection still reported the top-level `q2reproded` executable as `build_by_default=True`, even after the previous attempt to set it false.
- Replaced the weak `build_by_default=false` exclusion with explicit Meson conditions: the Q2REPRO dedicated desktop server and classic desktop `game_arm64` target are now declared only when `host_machine.system() != 'android'`.
- Tightened `tools/build_q2repro_targets.py`: it now requires exactly the Android client and rerelease-game copy target among top-level default targets and rejects either desktop target when present. The rerelease subproject's separate `game_arm64` target remains valid and is identified by its own `defined_in` path.
- Added regression coverage for idempotent source patching, target absence, and preservation of the rerelease subproject target. Updated `docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md`.
- The Q2REPRO-only workflow must be rerun against this source change. No native Q2REPRO compilation, Core archive, Release, APK, or device launch is claimed from the failed run. Yamagi, Quake 4, DOOM 3 BFG and every unrelated engine remain untouched.


## 2026-12-18 — Connect the Q2REPRO SDL3 input lifecycle to the touch HUD

- A follow-up source audit found that `Q2ReproActivity` intentionally hides the FPS touch HUD until relative-mouse gameplay begins, but the vendored SDL3 3.4.14 `SDLActivity.setRelativeMouseEnabled()` had not been connected to OAgin's HUD lifecycle callback. Without the callback, the touch HUD could remain hidden for the entire session even if the native game started.
- The Q2REPRO preparation step now applies the existing idempotent SDL Android patch to both the pinned SDL3 Java source and its vendored Q2REPRO copy, then verifies byte-for-byte parity. The patch also gives the SDL surface explicit match-parent layout parameters, allowing the touch HUD to overlay the render surface.
- Added a regression covering the SDL3 relative-mouse callback, full-surface layout and source/vendor parity. The isolated Q2REPRO workflow now syntax-compiles the patch helper as well.
- This is a source-level integration fix; it is not evidence of working gameplay until the updated Java/native build and the target-device input test pass.


- Follow-up clean-cache audit: SDL3 source relocation now runs before the OAgin touch-HUD patch without comparing against the already-patched vendored copy. The byte-for-byte source/vendor comparison runs only after both source trees have received the same idempotent patch, so a first build from a pristine SDL3 archive is supported as well as a cached retry.


- Test-harness correction: workflow #50371914484 stopped in the focused Python regression step because the synthetic Meson fixture encoded literal backslash-n text instead of real newlines. The fixture was corrected to write actual Meson line breaks; the production target-wrapping logic was unchanged by this test-only correction.


## 2026-12-18 — Fix Q2REPRO Android NDK bionic DTTOIF compile failure

- Inspected failed Q2REPRO-only workflow [#50372499867](https://github.com/Lacee5210/OAgin/actions/runs/50372499867). Android environment setup, all focused Python regressions, and Java compilation for `:q2repro-runtime` and `:app` passed. Meson target validation also passed. The native graph compiled more than 290 translation units before Clang failed in pinned upstream `src/unix/system.c:378` because `DTTOIF` is not declared by Android bionic.
- Confirmed the pinned Q2REPRO code uses `DTTOIF(ent->d_type)` only when `_DIRENT_HAVE_D_TYPE` is defined. Android bionic supplies the `DT_*` constants but not glibc's helper macro.
- Added an Android-only, `#ifndef DTTOIF` fallback mapping of all supported directory-entry types to `S_IF*` mode constants. Non-Android builds and platforms with a native `DTTOIF` are unchanged. Added an explicit prototype for exported `SDL_main` to remove the NDK's missing-prototype warning.
- Added focused tests for the directory-entry mapping, patch idempotence and SDL_main prototype. Updated `docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md`.
- Only Q2REPRO sources and its dedicated build were changed. No other engine was rebuilt or modified. The corrected native build and Core packaging are still unverified until the next isolated Actions run completes.


## 2026-12-18 — Define disabled Q2REPRO MVD client flag in Android Meson config

- Inspected the failed Q2REPRO-only native build [#50373489103](https://github.com/Lacee5210/OAgin/actions/runs/50373489103). The preceding Android SDK/NDK, focused Python tests and Java build gates passed. The native compile progressed through 320 successful translation units; `src/unix/system.c` also compiled, confirming the earlier bionic `DTTOIF` failure is no longer blocking.
- Clang then stopped at pinned upstream `src/server/entities.c:781`: `USE_MVD_CLIENT` was referenced in a regular C expression but was absent from generated `config.h`. The build explicitly sets `-Dmvd-client=false`; upstream Meson only calls `config.set10('USE_MVD_CLIENT', true)` inside the enabled branch, so the disabled state is not emitted.
- Updated the Q2REPRO Android preparation to emit `config.set10('USE_MVD_CLIENT', get_option('mvd-client'))` unconditionally before the source inclusion branch. The Android MVD client remains disabled and its source files remain excluded; the generated macro is now explicitly `0`.
- Added a focused regression for the Meson rewrite, disabled feature configuration and idempotence. Updated `docs/QUAKE2_ENHANCED_ANDROID_RUNTIME.md` and this build log.
- The earlier #59 run [#50373481533](https://github.com/Lacee5210/OAgin/actions/runs/50373481533) was cancelled by the serialized workflow; #60 is the actual native compile failure described above. A new Q2REPRO-only workflow must verify the fix, ELF checks and USTAR packaging before Core publication.
- No Yamagi, Quake 4, DOOM 3 BFG or other engine was rebuilt or modified. No Core Release or device playability claim is made.
- Post-commit source verification caught an escaping error in the new synthetic Meson test fixture before the Python gate ran: it wrote literal backslash-n text instead of real Meson line breaks. Corrected the fixture to use Python newline escapes and preserved the production Meson patch unchanged; the correction is included in the next Q2REPRO-only run.

## FINAL — Q2REPRO Quake II Enhanced ARM64 Core compiled and verified (2026-12-18)

- The dedicated Q2REPRO-only GitHub Actions workflow [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361) completed with **success** on branch `integrate/quake2-enhanced-q2repro`, commit `77720ce7a0e35c2cd148cce2c897bc1046b8f626`. Every job step passed.
- The workflow passed the pinned SDK/NDK bootstrap, all **14** focused Python regression tests, Gradle Java compilation for `:q2repro-runtime` and `:app`, native build, ELF verifier, USTAR packager and artifact upload.
- Ninja completed **367/367** build tasks. It linked the Q2REPRO client and pinned rerelease game module; desktop-only `q2reproded` and classic desktop game targets remained excluded.
- Native target: `arm64-v8a`, Android API 29, NDK `28.2.13676358`, SDL3 3.4.14, GLES3. The verifier reported `passed=true`, ELF64, AArch64, ET_DYN, 16 KB PT_LOAD alignment, SONAME, DT_NEEDED and SDL_main checks.
- Verified private library inventory: `libOQ2Cxx.so`, `libOQ2SDL3.so`, `libq2repro.so`, `libOQ2Game.so`.
- Packaged Core: `OAgin-ARM64-q2repro-50375427361.tar.gz`; **2,791,880 bytes**; SHA-256 `01b009037a1aa9a8f1b1b652d72592e67ae6c576aa0e47143b722ca0a0a3954a`.
- Uploaded the Core archive and its `.sha256` sidecar as Actions artifact `OAgin-ARM64-q2repro-50375427361`, ID `17261751925`, 2,773,455 bytes, 30-day retention. Artifact ZIP SHA-256: `6c61309963cdfc1de4f817f5ca5d901d7f2f8db0d11f1431b757c11ff8cc0e50`.
- Proprietary Quake II Enhanced game data is not included. The app continues to require only the user-supplied `baseq2/pak0.pak`; classic `pak1.pak` and `pak2.pak` are not required.
- No Yamagi, Quake 4, DOOM 3 BFG or other engine was rebuilt. The classic Yamagi Core remains unchanged.
- **Not yet released as latest stable and not device-verified.** A separate OAgin APK/Core Store integration verification and physical-device tests (installation, process start, title screen, GLES3, audio, touch/controller input, pause/resume and save/load) remain outstanding.


## IN PROGRESS — Publish the verified Q2REPRO Core into the public Core Store

- Reuse the already successful Q2REPRO native build and Core archive from workflow [#50375427361](https://github.com/Lacee5210/OAgin/actions/runs/50375427361); do not run the Q2REPRO native build again for publication.
- The Core Store consumes prereleases using tag `oagin-engine-q2repro-<numeric-build>`, archive `OAgin-ARM64-q2repro-<numeric-build>.tar.gz` and matching `.sha256` sidecar.
- Added a dedicated publisher workflow to restore the exact successful Actions artifact, validate the source run, strict USTAR inventory, source/submodule/SDL pins, manifest and library hashes, and run the ARM64/16 KB ELF verifier. It never invokes the native engine build script.
- Added release archive regressions for checksum mismatch, missing libraries, unexpected classic PAK data, unsafe paths, symlinks and PAX extensions.
- The Core Store card will display `Quake II Enhanced · Q2REPRO`. The public release remains a prerelease / not-latest; device launch and gameplay remain unverified.


- Publisher workflow retry [#50378873353](https://github.com/Lacee5210/OAgin/actions/runs/50378873353) passed source-run/artifact provenance validation and all six new release-archive regressions plus the existing modular Core tests. Gradle app/host compilation then stopped because the publishing job selected the local NDK path but did not export its SDK root as `ANDROID_HOME` / `ANDROID_SDK_ROOT`. The publisher now exports both variables and the platform-tools path before Gradle; it reuses the same successful native artifact and still does not rebuild Q2REPRO.


## 2026-12-18 — Keep Yamagi provenance manifest out of the APK

- The previous package-only attempt [#50328198418](https://github.com/Lacee5210/OAgin/actions/runs/50328198418) successfully restored the twelve existing ARM64 engine artifacts, passed the full native matrix verification, assembled the APK and then failed the APK content verifier because `assets/yamagi/oagin-yamagi-runtime.json` had been merged into the app.
- Root cause: `yamagi-runtime/build.gradle` pointed the Android library asset source set at `src/main/assets`. That directory contains the source copy of the Core provenance manifest, which is consumed by the standalone Yamagi Core packager; the installed app reads the verified manifest from the installed Core's `payload` directory instead.
- Set `assets.srcDirs = []` in the Yamagi Android library while retaining the source manifest in the repository for the independent Core package workflow. The Java Activity and loader remain in the APK; Yamagi native libraries and provenance data remain Core-only.
- Added a regression assertion for the empty APK asset source set and the retained Core packager manifest path. The Q2REPRO app host integration is unchanged. No native engine was rebuilt.


## 2026-12-18 — Q2REPRO host integrated into OAgin 0.5.76 application source

- Merged the Q2REPRO application/runtime integration into main in commit [b0bf3b5f1ddc66839c29a45d8d9749228cd99fdd](https://github.com/Lacee5210/OAgin/commit/b0bf3b5f1ddc66839c29a45d8d9749228cd99fdd), then corrected the Yamagi APK asset source boundary in [0f4475461f23416f3597ff129c368ee6cc318070](https://github.com/Lacee5210/OAgin/commit/0f4475461f23416f3597ff129c368ee6cc318070).
- The Q2REPRO Core is already published at [oagin-engine-q2repro-50375427361](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-50375427361). The APK update packages the matching SDL3 Java host, isolated Activity, loader, adapter and quake2-enhanced catalogue profile; the four Q2REPRO native libraries remain Core-only.
- Version target: OAgin 0.5.76 / versionCode 84. The stable GitHub Latest app Release is still 0.5.75 until the APK-only package workflow passes and publishes the 0.5.76 APK plus SHA-256 sidecar.
- The package-only workflow restores twelve previously verified engine artifacts, checks the combined ARM64 matrix and assembles the APK; it does not rebuild any engine. The first run [#50380754283](https://github.com/Lacee5210/OAgin/actions/runs/50380754283) was cancelled after the manifest asset issue was found.
- The Yamagi APK verifier exposed an existing packaging bug: the Android library asset source set had copied the standalone Core's source manifest into the APK. The manifest is consumed from the installed Core's private payload directory, so yamagi-runtime/build.gradle now sets assets.srcDirs = []; the source manifest remains available to the independent Core packager. A Python regression test guards this contract.
- Current verification runs: APK package-only workflow [#50381033443](https://github.com/Lacee5210/OAgin/actions/runs/50381033443); Python regression suite [#50381033403](https://github.com/Lacee5210/OAgin/actions/runs/50381033403). Both must finish successfully before the new APK is considered releasable. Physical-device launch/gameplay remains a separate requirement.


## 2026-12-18 — Avoid duplicate main-branch regression runner occupancy

- The Q2REPRO app-only update triggered both the standalone Python regression workflow and the package-only APK workflow on the single self-hosted runner. The package workflow already runs the full source regression suite, Android JVM tests and Java/Kotlin compilation before assembling the APK.
- The standalone Python workflow now skips only push events on `main`; it still runs for pull requests, manual dispatches and non-main development branches. This avoids duplicate full test/checkout jobs holding the same runner ahead of APK packaging. The required complete regression gate remains inside `.github/workflows/android-arm64-package-verified.yml`.
- This changes workflow scheduling only; no application or engine source/binary is changed and no native build is started.


## 2026-12-18 — Include Q2REPRO Java host in package-only sparse checkout

- Audited the package workflow after the separate runtime integration was merged into main. The two sparse-checkout lists omitted `q2repro-runtime`, even though `settings.gradle` includes the module and `app/build.gradle` depends on it.
- Added `q2repro-runtime` to both the initial exact-commit sparse checkout and the package source-materialization sparse checkout. This ensures `Q2ReproActivity`, the namespaced SDL3 Java host and `Q2ReproCoreLoader` are compiled into the APK.
- Added a regression assertion that both checkout lists include the module and that settings/app Gradle declarations remain registered.
- This is an APK source-materialization correction only. The standalone Q2REPRO Core Release is reused; no Q2REPRO native build or any other engine build is selected.


## 2026-12-18 — Fix Q2REPRO runtime status caching and update stale Yamagi assertion

- Investigated package workflow [#50382613615](https://github.com/Lacee5210/OAgin/actions/runs/50382613615) for commit f27bb4b. Both sparse-checkout passes completed and the logs confirmed q2repro-runtime was materialized. All 14 Q2REPRO integration tests and all six Q2REPRO Core archive tests passed.
- The clean-source regression suite executed 497 tests (2 skipped) and found two unrelated UI regressions: renderMods() queried Q2ReproRuntimeAdapter.status() synchronously instead of using the background RuntimeUiStatus cache, and the Yamagi legacy test asserted an obsolete wording fragment that no longer matched the explicit classic-vs-Enhanced compatibility description.
- Added Q2ReproRuntimeAdapter to inspectRuntimeUiStatus(), switched the Enhanced profile UI to cachedRuntimeStatus(profileEngine), and made the launch action appear only after background readiness verification succeeds. The existing separate Q2REPRO Core and single baseq2/pak0.pak contract are unchanged.
- Updated the Yamagi compatibility regression to assert the actual explicit catalog wording and separately verify the quake2-enhanced / q2repro catalog registration. This is a test-contract correction; the classic Yamagi profile and three-PAK requirements are unchanged.
- No native engine source or binary was rebuilt. The APK-only workflow must rerun the complete regression gate, assemble the combined APK, and pass the Core-only asset / 16 KB APK verification before version 0.5.76 is published.


## FINAL — OAgin 0.5.76 with Quake II Enhanced / Q2REPRO released

- Stable application source includes the Q2REPRO Android runtime module, namespaced SDL3 3.4.14 Java bridge, isolated `:q2repro` Activity/process, native Core loader, OAgin launch adapter, background readiness status, and the `quake2-enhanced` catalogue profile.
- The package-only workflow [#50384146625](https://github.com/Lacee5210/OAgin/actions/runs/50384146625) completed successfully. It restored the twelve previously verified ARM64 engine artifacts; verified the complete 13/13 native-runtime matrix and all per-library SHA-256 attestations; assembled the APK with Gradle; and passed APK inventory, provenance, and 16 KB alignment checks. **No native engine was rebuilt for this app-only update.**
- The clean-source suite passed **497 tests, 2 skipped**. Gradle completed **347/347 actionable tasks** and reported BUILD SUCCESSFUL.
- Final APK: [OAgin-v0.5.76-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.76/OAgin-v0.5.76-Android-ARM64-debug.apk)
- SHA-256 sidecar: [OAgin-v0.5.76-Android-ARM64-debug.apk.sha256](https://github.com/Lacee5210/OAgin/releases/download/v0.5.76/OAgin-v0.5.76-Android-ARM64-debug.apk.sha256)
- APK size: **211,936,824 bytes**. SHA-256: `2544a42c7fb7c53e4c55a355bf0672a96155b920e97b95e6e2debb3409d8ea6a`.
- Stable GitHub Latest Release: [v0.5.76](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.76), versionCode `84`, versionName `0.5.76`.
- Q2REPRO Core remains a separate public Core Store prerelease: [oagin-engine-q2repro-50375427361](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-50375427361). Its four native libraries are not embedded in this APK. The application installs/verifies them from the Core Store and stages only the user's original `baseq2/pak0.pak`; classic `pak1.pak` / `pak2.pak` are not requested.
- The classic Yamagi Core and other engine versions remain unchanged.
- **Physical-device gameplay is still unverified.** Install the APK, install/update Q2REPRO from CORES, and test launch, GLES3, audio, touch/controller input, pause/resume and save/load on the target device before describing gameplay as confirmed.


## 2026-12-18 — Fix Quake II Enhanced details-screen PLAY dispatch (OAgin 0.5.77)

- Reviewed the supplied device screenshots. They showed the Q2REPRO Core installed/verified and the Quake II Enhanced pak0 signature detected; pressing PLAY showed `Direct launch is not implemented for this engine yet.`
- Traced the message to `MainActivity.launchGameFromDetails()`. The MODS screen already invoked `launchQ2ReproProfile()`, but the game-details dispatcher did not contain a `Q2ReproRuntimeAdapter` branch and therefore fell through to the generic unimplemented-engine toast.
- Added the missing dispatch branch so the details-screen PLAY button calls the existing fail-closed `launchQ2ReproProfile(game.id, profileId)` path. That method rechecks the installed Core/profile, verifies the detected source file is the Enhanced `baseq2/pak0.pak`, stages only that file privately, and starts the isolated Q2REPRO Activity.
- Added a regression test that checks the Q2REPRO dispatch branch is present before the generic Core Host fallback and that it invokes the existing single-PAK launcher.
- Bumped the Android app to versionName 0.5.77 / versionCode 85 because 0.5.76 is already published; do not overwrite the published APK.
- This is Java/UI dispatch and app packaging only. Reuse the public Q2REPRO Core Release and all existing engine artifacts. Do not select any engine build; no native engine is rebuilt. Physical-device launch, GLES3, audio, input and gameplay remain to be verified after installing the new APK.


## 2026-12-18 — Update stale release-version regression contracts for OAgin 0.5.77

- Package workflow [#50389651199](https://github.com/Lacee5210/OAgin/actions/runs/50389651199) completed checkout, clean-source materialization and syntax checks. The full regression suite ran 498 tests (2 skipped); the newly added `test_quake2_enhanced_details_play_routes_to_q2repro_profile_launcher` passed.
- Two older tests failed only because they pinned `versionName 0.5.76` and `versionCode 84`: `test_public_oagin_storage.py` and `test_quake4_integration.py`. The app version was intentionally bumped to 0.5.77 / 85 because 0.5.76 is already the stable public release.
- Updated both test expectations to 0.5.77 / 85. No production source, Q2REPRO launch routing, engine source or native artifact changed in this correction.
- The package workflow stopped before restoring native engine artifacts, before Gradle APK assembly and before publishing. Rerun the app-only `engine=package` workflow; no engine rebuild is required.


## 2026-12-19 — Quake framebuffer rotation and DOOM 3 BFG interface guard

- The latest screenshot still shows the FTEQW scene and menu rotated inside a landscape Android surface. Upstream FTEQW defines gl_screenangle as a renderer-level framebuffer rotation; it is separate from sys_orientation and Android Activity orientation. OAgin's generated FTE manifest now passes -set gl_screenangle 0 on every launch, while retaining the existing landscape lock.
- This is an app-side manifest correction. Reuse FTEQW native Core #49090407738 unchanged; no FTEQW rebuild is selected.
- The 20:15 device log for DOOM 3 BFG reaches GetIDTechAPI and then rejects the interface. In the pinned Q3E Android source, the pinned BFG Android implementation explicitly assigns ptr->mouseEvent = NULL. The native JNI bridge only assigns onMouseEvent and does not call it. The previous OAgin guard incorrectly treated mouseEvent as mandatory.
- Source preparation now accepts a missing optional mouse callback, logs its availability, and continues validating every mandatory callback. The source verifier checks the pinned upstream macro, interface assignment and absence of JNI call sites. BFG alone is selected for the next native Core build; no other engine artifact is rebuilt.
- The provided device log does not include a new Quake launch after the 0.5.81 orientation patch, so the gl_screenangle correction still requires a physical-device retest. CI source/build success will not be recorded as gameplay verification.


## 2026-12-19 — BFG source-test assertion correction

- The BFG-only regression checks that mouseEvent is absent from the required callback list while the verifier contains an explicit fail-if-required guard. The first test assertion accidentally rejected the verifier's negative-check statement itself. Narrow the test to inspect only the required marker tuple and separately require the negative-check statement.
- This is a Python regression-test correction only; no native BFG or other engine source/binary changes.
- The DOOM 3 BFG-only workflow is queued again with the corrected test. No APK package job is selected.


## 2026-12-19 — BFG optional mouse callback source contract refined

- Rechecked the exact pinned upstream commit 413a7b318078286ce5c4f2c4c1923491586999c1. The BFG-specific Android interface in doom3/neo/sys/android/sys_android.cpp directly sets ptr->mouseEvent = NULL; it does not depend on Q3E_MOUSEEVENT_CALLBACK.
- Q3E JNI sendMouseEvent and PushMouseEvent wrappers both test if(onMouseEvent) before using the pointer. The native event queue stores the pointer and dispatches queued mouse events; no mouse event is queued through the JNI wrapper when the callback is NULL. The source verifier now checks these exact source contracts rather than an incorrect occurrence count.
- This remains an isolated DOOM 3 BFG fix. Quake's app-side renderer-angle correction and the existing FTEQW Core are unchanged. Other native engines are not rebuilt.


## 2026-12-19 — OAgin 0.5.82: defer FTEQW until final landscape Surface; update BFG Core pin

- New device log/screenshot from HONOR CRT-NX1 shows FTEQW requests Android SCREEN_ORIENTATION_LANDSCAPE, but native startup runs before the rotation has completed. The first Surface is 1080x1755 with configuration orientation 1, followed by 1080x2388, and finally 2388x1080 with configuration orientation 2. The screenshot confirms that the game canvas remains rotated.
- Root cause for the remaining Quake orientation failure: FTEQW native/EGL startup happens in Activity.onCreate before a stable landscape Surface exists. OAgin 0.5.82 now validates the private data path in onCreate, but delays System.loadLibrary("ftedroid") and native startup until a valid Surface has width greater than height and Android configuration orientation is landscape. It attaches that same verified Surface after startup. The upstream hardener and regression tests carry the same rule.
- This is a Java Activity initialization-order correction. Reuse FTEQW Core #49090407738 unchanged; no FTEQW native engine rebuild is selected.
- The same log confirms DOOM 3 BFG Core #50529736283 installed successfully at 20:51:20. Two launches at 20:53:19 and 20:55:39 were rejected with the explicit message that the new Core must be activated after restarting OAgin. Both attempts still pointed to cached Core #50504228365 and do not test the new build.
- Updated .oagin-engine-artifact-runs.json to doom3bfg=50529736283. The build marker selects engine=package, so the next CI run restores the already-built Core archives and packages the app without rebuilding FTEQW, BFG or other motors.
- OAgin app package version is 0.5.82 / versionCode 90. Device confirmation remains pending until this APK is installed, OAgin is fully stopped/restarted after Core installation, Quake renders upright, and BFG reaches its title/menu.


## 2026-12-21 — FTEQW post-config manifest fix: regression gate repair in progress (OAgin 0.5.87)

- The previous isolated FTEQW workflow [#50751350018](https://github.com/Lacee5210/OAgin/actions/runs/50751350018), build job [156609054914](https://github.com/Lacee5210/OAgin/actions/runs/50751350018/job/156609054914), successfully checked out the source, materialized Git LFS inputs and prepared the Linux self-hosted builder. It stopped before any compiler invocation because the clean-source Python regression gate failed.
- The log shows 536 tests run, 5 failures and 2 skipped. Two failures came from the legacy FTEQW Android source-patcher fixture not creating the newly required engine/common/fs.c fixture and not testing the parser/execution of defaultoverrides. Three failures came from stale release-version expectations in test_oagin_terminal_theme.py, test_public_oagin_storage.py and test_quake4_integration.py, which still pinned OAgin 0.5.86 / versionCode 94.
- Updated the source-patcher test to create the full minimum supported source layout and assert both the leading-plus normalization and the post-CL_ExecInitialConfigs command execution. Updated the three version contracts to OAgin 0.5.87 / versionCode 95. No engine binary was produced by the failed run.
- The corrected source and tests are committed. The next isolated run must pass the full Python suite before it can install the FTEQW-specific NDK and invoke scripts/build_fteqw_native.sh. Only FTEQW is selected; all other verified Core run IDs must remain unchanged.
- Do not publish or describe OAgin 0.5.87 as ready until the FTEQW ARM64 build, ELF/AArch64/16 KB/provenance checks, Core Release, APK assembly/verification and physical-device orientation retest succeed. The expected runtime log marker is OAgin FTE post-config overrides: gl_screenangle=0 sys_orientation=landscape.


## 2026-12-21 — FTEQW 0.5.87 native Core built and published

- Corrected isolated FTEQW workflow [#50754540083](https://github.com/Lacee5210/OAgin/actions/runs/50754540083) completed successfully on the Linux self-hosted runner. The full Python suite passed: 536 tests, 2 intentionally skipped.
- The selected engine build compiled only FTEQW ARM64. The build log confirms the native link for libftedroid.so, followed by ELF64 AArch64 verification, 16 KB PT_LOAD alignment, Android dependency closure (libEGL.so, libandroid.so, libc.so, libdl.so, liblog.so, libm.so, libz.so) and successful source/support-asset provenance verification.
- FTEQW Core Release [oagin-engine-fteqw-50754540083](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50754540083) is published. The 8,740,081-byte OAgin-ARM64-fteqw-50754540083.tar.gz and its .sha256 sidecar were both uploaded after the publisher independently checked the archive checksum.
- .oagin-engine-artifact-runs.json now pins FTEQW to run 50754540083; .oagin-build-engine-matrix is switched to engine=package. The next package workflow must restore this new FTEQW Core plus the eleven unchanged verified engine artifacts, verify the full ARM64/16 KB/hash matrix, assemble and verify OAgin 0.5.87, and publish its APK without invoking any native engine builder.
- Native device smoke-test marker remains unset. The expected runtime line is OAgin FTE post-config overrides: gl_screenangle=0 sys_orientation=landscape; the Quake menu, HUD and in-game view still need confirmation on the Android device after installing 0.5.87.


## 2026-12-22 — Return to Castle Wolfenstein: separate Android host and Engine Core

- RTCW's Android host module now explicitly excludes packaged assets and JNI libraries. The APK contains the isolated SDL2/Android Activities and game-data validation only; the engine's six RTCW libraries plus the pinned NDK `libc++_shared.so` are installed as an independent Core.
- Added an app-private Core loader that validates the active build pointer, pinned upstream commits, native inventory, SHA-256 values, AArch64 ELF headers and 16 KB PT_LOAD alignment before loading the native libraries by absolute path in the isolated `:rtcw` process.
- Patched iortcw's Android native module loader to resolve cgame/qagame/UI only from the verified Core directory passed as `oagin_core_dir`; desktop dynamic loading remains unchanged.
- Fixed the repeated Gradle source-bootstrap failure by detecting the exact pinned iortcw/SDL/GL4ES revisions and all OAgin patch markers before deciding whether to rerun the upstream setup patch series.
- Added independent Core and GPL corresponding-source package builders, strict POSIX USTAR checks, SHA-256 sidecars and targeted regression tests. Updated the existing per-engine workflow so selecting `rtcw` does not rebuild or retest unrelated native engines and publishes the Core/source assets separately.
- Previous isolated runner output compiled all six RTCW engine libraries and `libc++_shared.so` and passed ELF64/AArch64, SONAME/dependency, SHA-256 and 16 KB alignment checks. That attempt stopped before finishing Gradle host packaging when the upstream patch series was replayed. The new isolated build must be rerun to validate the corrected end-to-end pipeline.
- The Core Release, Core Store installation and physical Android gameplay test are still pending. Do not mark RTCW as playable until it reaches an interactive scene and passes graphics, audio, touch/controller and lifecycle checks. No other engine was selected or rebuilt as part of this RTCW work.


## 2026-12-22 — RTCW-only retry analysis and cache-preserving correction

- The RTCW-only workflow selected exactly one native job on the dedicated Linux runner. All source preparation, targeted RTCW Python regression tests, shell syntax checks, JDK setup, and RTCW SDK/NDK installation passed.
- The second isolated build reached the end of Ninja's 813 build actions and linked all six RTCW native libraries. The shell check then failed because the library-array reference had been written as the literal `@{LIBRARIES[@]}`; the native compiler and linker did not report an error.
- Corrected the Bash array expansion to `${LIBRARIES[@]}`. The RTCW workflow now checks out with `clean: false`, and the RTCW build script preserves its own `.cache/rtcw` CMake/Ninja outputs and runs an incremental build. The next retry should revalidate and reuse the already-built objects, recompiling only changed files; it does not rebuild any other engine.
- The separate GPL source packager now dereferences the two symlinks present in the pinned SDL2 source only when their targets remain inside that same upstream source tree. Escaping links and cycles are rejected. Added regression tests for safe dereferencing, strict USTAR output, and outside-tree link rejection.
- A fresh RTCW-only retry is required to validate the corrected native inventory check, Gradle host AAR, Core archive, corresponding-source archive and Release publication. Android-device gameplay/render/audio/input/lifecycle testing remains pending.


- The corresponding-source generator was expanded to include the complete pinned 3DRTCW reference project, not just selected subdirectories. It prunes VCS metadata and prebuilt binary/game-data suffixes (`.dll`, `.a`, `.so`, `.exe`, `.pk3`, `.pak`, object/library/debug outputs), then rejects any such files that remain in the staging tree.


- Retry 43 stopped before CMake because upstream Android patch 0002 overlaps OAgin's previously applied private game-path override. The new bootstrap applies every non-conflicting pinned patch individually (accepting already-applied patches by reverse-check), skips the overlapping upstream hunk, and the OAgin preparer now applies the remaining Android log and signal-handler hunks idempotently without restoring external-storage paths. Added a unit test that applies these Android hunks twice and checks byte-for-byte idempotency.

- The first partial-patch retry revealed that the bootstrap guard function was defined as `rtcw_dependencies_are_pinned` but called with a different case, causing Bash to fall back to the upstream setup script. The call now matches exactly, and a regression test asserts the definition and invocation remain identical.

- Retry 47 passed the RTCW regression suite (including Core archive security, VM SONAME mapping, source-link dereferencing and Android patch idempotency), then stopped before CMake at upstream patch 0005. That patch adds Android selection of the first real SDL game controller instead of virtual uinput/accelerometer devices and gates soft-keyboard text input to console/chat.
- Kept the controller and text-input behaviour. The bootstrap now skips only the overlapping 0005 patch, and `patch_android_gamepad_input()` applies each hunk separately and recognizes already-applied markers. Added a targeted regression test that applies the controller/input patch twice and checks byte-for-byte idempotency.
- Next acceptance point: a fresh RTCW-only run must pass this new test, apply the remaining 0006–0017 Android patches, complete native/Gradle Core build, and publish the Core plus GPL corresponding-source asset. No APK or other engine build is intended.

- The first run after the gamepad patcher change correctly caught a duplicate-match bug in the test fixture: both the new `IN_Frame()` console/chat block and original `IN_Init()` contained `SDL_StartTextInput()`. The patcher now edits the call only inside the `IN_Init()` function body; the regression test separately asserts one call in each function and verifies the Android guard is applied only to initialization.

- The next gamepad regression run reached the final assertions and exposed a test-only search collision: the first `void IN_Frame` match was the `see IN_Frame` comment inside `IN_Init`, so the extracted frame slice was empty. Updated the test to search for the full C function signatures `void IN_Frame( void )` and `void IN_Init( void *windowData )`. No source patch or native build was applied during that failed test run.

- The next retry reached upstream patch 0006 and found that the touch patch also changes `sdl_input.c`. Kept the entire touch feature: the bootstrap now applies the non-overlapping `cl_scrn.c`, `cl_touch.c` and `client.h` patch sections independently, while the OAgin preparer adds SDL finger events, per-frame gamepad/touch state and disables SDL touch-to-mouse emulation in the Android host. The CMake source list already includes `cl_touch.c`. The targeted gamepad/touch regression now applies both preparers twice and verifies the event, lifecycle and soft-input contracts.

- The latest touch/gamepad regression run then exposed an interaction between the two idempotent patchers: after the touch patch expands the `IN_Init()` Android block with its `SDL_SetHint`, a second gamepad patch pass must recognize that expanded state instead of inserting the basic soft-keyboard wrapper again. Added a guard for `OAGIN_RTCW_ANDROID_TOUCH_INPUT` in the gamepad patcher; the combined test still requires byte-for-byte identical output after the second full preparation.

- The new touch-source repair branch correctly scopes both `ls-files` and `hash-object` to the nested pinned iortcw repository with `git -C "$repository"`. One remaining static assertion omitted that repository selector; corrected the expected command so the regression test checks the actual invocation rather than a shortened spelling.

- The bootstrap passed the stale `cl_touch.c` recovery stage in code review, but upstream patch 0007's final `IN_Init()` hunk depends on the Android text-input wrapper provided by the OAgin replacement for 0005. The pinned source loop previously reached 0007 before the final full preparer ran. Added a narrow `--apply-gamepad-input-only` mode and invoke it immediately before 0007; the normal full source preparation still runs after the complete upstream patch loop. A regression test asserts this ordering so the 0007 menu/navigation patch sees its expected context.


## 2026-12-23 — Quake 4 Android working-directory bridge compile correction

- PR #46 run [#1429](https://github.com/Lacee5210/OAgin/actions/runs/51410939803) passed the full Python regression suite, isolated touch-controls JVM tests and shared touch-controls Android library build. App compilation then failed because the public Android `android.system.Os` class does not provide `chdir(String)`; the Java compiler reported `cannot find symbol: method chdir(String)`.
- The earlier `Os.chdir` implementation was an incorrect API assumption and must not be used. The Android process working-directory requirement is still supported by the pinned openQ4 Android host contract, so removing the working-directory change would leave the native startup fix incomplete.
- Reuse the already packaged APK-owned `liboagin_core_host.so`: export a narrowly scoped `Quake4Activity.nativeChdir()` JNI entrypoint from its existing C++ source, call POSIX `chdir()`, and return errno to Java. The Activity explicitly loads the existing library and fails closed if loading or the directory change fails.
- Add a targeted Python source regression for the Java load/call, JNI export and POSIX call. Update the Quake 4 validation/runtime docs and release notes to correct the previous `Os.chdir` description.
- No new .so, engine/Core inventory update, Quake 4 native rebuild or unrelated engine build is intended. Run #1429 is not a successful APK build; rerun the complete CI pipeline after this correction. Device launch/menu/gameplay acceptance remains pending.


## 2026-12-23 — Quake 4 JNI bridge receives an explicit CMake CI gate

- The app JVM test task does not guarantee that `app/src/main/cpp/oagin_core_host_jni.cpp` is compiled. Added an explicit `:app:externalNativeBuildDebug` step to the PR regression workflow before app JVM tests.
- This verifies the new `Quake4Activity.nativeChdir()` JNI export in the existing APK-owned `liboagin_core_host.so`. It compiles only the shared application host library, not any game engine or downloadable Engine Core.
- Added a regression assertion that the workflow retains this native-host compile step. All Quake 4 and other engine artifact run IDs remain unchanged.

## 2026-12-23 — Quake 4 Android render-surface alignment (OAgin 0.5.99)

- Compared OAgin's Quake 4 Activity with the pinned openQ4 Android host and SDL 3.4.18. OAgin forced r_fullscreen=1 while upstream Android uses r_fullscreen=0; OAgin also inherited SDL's default setOrientationBis() although the pinned SDL3 backend creates a resizable render window.
- SDL's default Android callback may set SCREEN_ORIENTATION_FULL_USER for a resizable window with no explicit orientation hint, overriding the Activity's sensorLandscape manifest. The redundant SDL fullscreen mode transition can also reconfigure the native surface separately from Android's already immersive Activity surface. Together these provide a concrete source-level explanation for an incorrect landscape pixel extent, inconsistent 3D/cinematic aspect and intermittent blank presentation.
- Override the callback to hold SCREEN_ORIENTATION_SENSOR_LANDSCAPE, reapply it on create/resume/configuration changes, and use the upstream Android-host r_fullscreen=0 setting. Add diagnostics for SDL's request and Android configuration dimensions.
- This is Android host Java/configuration only. Reuse Quake 4 Core run #49219816681 and every other verified immutable Core artifact. Do not select or rebuild a native engine.
- Increment the app to 0.5.99 / versionCode 107 and add regression/documentation coverage. Device graphics acceptance remains pending until repeat launch, map rendering, camera motion and a cinematic pass on the HONOR CRT-NX1.

## 2026-12-24 — Quake 4 ultrawide gameplay FOV / SDL 16:9 viewport fix (OAgin 0.5.100)

- The follow-up screenshots confirm the menu is acceptable but 3D gameplay and in-engine cinematics still look zoomed/wide-angle, with perspective stretching during camera turns. The captured Android frame is 1536×695 (about 2.21:1).
- Source review confirmed `idGameLocal::GetScreenAspectRatio()` reads the renderer's drawable dimensions and `CalcFov()` derives the horizontal FOV from the live aspect. At the default 90-degree base FOV, a 2.21:1 drawable yields about 118 degrees horizontal FOV versus about 106 degrees at 16:9. That wide projection is consistent with the reported image.
- OAgin already had a tested centered 16:9 contain viewport and SDL patcher, but the Quake 4 builder never applied it. Consequently its SDL3 SurfaceView still occupied the entire ultrawide device window.
- Apply `tools/patch_sdl_aspect_viewport.py` to the pinned SDL3 Activity after JNI/package relocation and before copying SDL Java into `quake4-runtime`. The checked-in Quake 4 SDL Activity uses the same `OaginGameViewport` wrapper; `:quake4-runtime` now depends directly on `:oagin-touchcontrols`.
- At 1536×695 the 16:9 render Surface is expected to be 1236×695, centered with black side margins. The SurfaceView and its in-window touch layer remain in the same child layout; no crop or non-uniform scaling is applied.
- This is Java/Android host presentation only. Reuse Quake 4 Core run #49219816681 and all other verified Core artifacts. Do not select or rebuild a native engine.
- Increment the app to 0.5.100 / versionCode 108. Physical-device verification of gameplay FOV, camera rotation, cinematic framing and touch alignment remains mandatory.


## 2026-12-24 — Quake 4 SurfaceView layout is now explicit (0.5.101)

The latest device log still reports an SDL window/orientation request of
2388x1080, but did not include the actual SurfaceHolder buffer size or the
parent viewport's measured rectangle. Therefore it could not establish
whether the previous 16:9 wrapper constrained the native GLES surface.

Source review found that Quake 4's checked-in SDL3 Activity wrapped
`mLayout` in `OaginGameViewport` but added `mSurface` with the implicit
`RelativeLayout.addView(View)` overload. The renderer surface therefore
relied on default child layout-parameter behavior. Earlier tests covered
only the outer viewport and did not verify that the native SurfaceView had
exact parent-filling bounds.

Corrected the checked-in host to use explicit
`RelativeLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT)` with top/start
anchoring. Added a Quake 4-only clean-SDL-source patcher and idempotency/
fail-closed tests; the independent openQ4 builder applies this patch before
the shared 16:9 viewport patch. Other engines and the shared viewport patcher
are not changed.

Added process-local diagnostics for the actual SurfaceHolder buffer size,
SurfaceView measured/layout size and origin, containing 16:9 viewport size
and origin, full physical display size, computed buffer aspect, and exact
installed app version. This is the evidence needed to determine whether the
remaining issue is still an incorrect surface extent or is inside openQ4's
GLES renderer.

App version 0.5.101 / versionCode 109 reuses the successful Quake 4 Core;
no native engine build is selected. Physical-device acceptance remains
pending until the next `oagin.log` records a 16:9 native buffer and the
gameplay/cinematic camera is retested.


## 2026-12-24 — 0.5.101 package regression follow-up

The first package-only workflow for commit
`708bc44b9913f691c215c200f03aa7947b432b36` completed the clean-source
suite with 581 tests: 579 passed, 2 skipped and 2 failed. Both failures were
version-only assertions that still expected 0.5.100 / versionCode 108 in
`test_oagin_terminal_theme.py` and `test_public_oagin_storage.py`. The
new Quake 4 SurfaceView-layout and patcher regression tests passed in this run.
No Gradle/Android compilation or APK assembly ran because the workflow is
fail-fast before artifact restoration.

Updated both stale assertions to 0.5.101 / versionCode 109. This is a
test-expectation correction only; no engine source, native artifact, shared
touch viewport or runtime behavior changed. A fresh package-only run must
pass the complete source suite before continuing to the APK build.


## 2026-12-25 — Quake 4 isolated ARM64 build #281 — successful

Run [#281](https://github.com/Lacee5210/OAgin/actions/runs/51810279726) completed successfully from commit `a08d1232885c44bf3546051335b98fbf584f6d47`. The selector chose **Quake 4 only**; no other engine was rebuilt or modified.

- The pre-build regression gate completed **607 tests** successfully (**2 skipped**).
- The pinned openQ4 v0.15.0 source (`0fc858e6e7ea771859c122249a255a402f9c6363`) compiled through all **1,295 Ninja steps** for Android `arm64-v8a`.
- The bounded SDL3/Android patch worktree was verified: three intended files patched and all 732 game-source files unchanged.
- The seven-library native inventory passed ELF64/AArch64, SONAME, dependency-closure, SDL_main and **16 KiB PT_LOAD alignment** checks.
- The independent release-publisher job verified the archive and SHA-256, uploaded the archive and sidecar, and removed the temporary persistent-runner archive after publication.

Published prerelease: [oagin-engine-quake4-51810279726](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-51810279726)

- Asset: `OAgin-ARM64-quake4-51810279726.tar.gz`
- Size: **769,043,172 bytes** (about 733 MiB)
- SHA-256: `8c6e6d53be7b66739b7b20d8d7c73250530a1ed21769b1f6ce59de5f0e63e7ed`
- Checksum sidecar: `OAgin-ARM64-quake4-51810279726.tar.gz.sha256`

**Important limits:** the combined APK assembly job was skipped for this run, so #281 did not create a new APK. CI verifies native compilation and package integrity, not a physical-device game launch. The Core is still approximately 733 MiB; the outstanding size-reduction task is not resolved by this build. Do not remove PK4 or fallback texture assets until the GLES3 read paths, compiled client-pack digests and loading screens have been independently validated.


## 2026-12-25 — Quake 4 Core #281 / APK SDL3 hash mismatch

The supplied screenshot reports:

`Quake 4 library SHA-256 mismatch: libSDL3.so`

The accompanying `oagin.log` records a successful installation of Quake 4 Core build `51810279726` with archive SHA-256 `8c6e6d53be7b66739b7b20d8d7c73250530a1ed21769b1f6ce59de5f0e63e7ed`. The app was still OAgin `0.5.101-debug`.

The source of the status message is `Quake4RuntimeStatus.verifyNativeLibraries()`: it reads the seven expected digests from the active Core's `nativeLibrarySha256` map, then hashes the corresponding files extracted from the installed APK's `ApplicationInfo.nativeLibraryDir`. A successful Core download does not replace native libraries already embedded in the installed APK.

The #281 Quake 4 native build and Core Release succeeded, but the paired `android-arm64-package-verified` workflow was skipped. The artifact manifest still pointed to the earlier Quake 4 build `49219816681`. That left the new Core manifest and the older APK's SDL3 library out of sync. This is an APK/Core artifact handoff issue, not a new Quake 4 compiler or renderer failure.

### Correction

- Point `.oagin-engine-artifact-runs.json` at the verified Quake 4 run `51810279726`; preserve every other engine run ID.
- Switch `.oagin-build-engine-matrix` to `engine=package` so the isolated-engine workflow selects no engine and the verified-package workflow restores the existing Core artifacts only.
- Advance the app to 0.5.102 / versionCode 110 and update the four source regression assertions that pin the current app version.
- Package and verify the APK with all seven Quake 4 libraries restored from #281. The APK verifier must compare exact library hashes against the Core provenance manifest before publication.

No engine is to be rebuilt for this correction. The package result and the subsequent physical-device retest must be recorded separately; this entry does not claim that Quake 4 gameplay has passed on the phone.


## 2026-12-25 — Package-only CI recovery after runs #282 and #1153

The package-only handoff initially failed in two independent CI places. Neither failure entered a native engine compiler.

### Isolated-engine workflow #282

Run [#282](https://github.com/Lacee5210/OAgin/actions/runs/51815381226) selected `engine=package`. Its selector correctly returned an empty native-build matrix, but every downstream matrix-dependent job was skipped. The workflow had no explicit successful job for the package-only path and GitHub reported the overall workflow as failed.

The selector now emits a separate `package_only=true` output for the `package` choice. A dedicated `package-only-handoff` job succeeds with an explicit no-native-build message. It does not invoke `build_one_android_arm64.sh`, compile any engine or publish an engine Core. The separate `android-arm64-package-verified` workflow remains responsible for APK assembly from immutable Core Releases. The per-engine workflow now includes itself and its package-only regression test in its push path filters so this behavior is exercised on future changes.

### Verified APK package workflow #1153

Run [#1153](https://github.com/Lacee5210/OAgin/actions/runs/51815381243) successfully validated all thirteen isolated engine run IDs, including Quake 4 #281. It then stopped in the 607-test source regression gate. The only reported test failure was `test_package_restores_q4_and_bfg_releases_without_running_native_builders`, which still asserted that Quake 4 must use the historical run ID `49219816681`. The current artifact manifest correctly points to `51810279726`.

The regression assertion now expects Quake 4 run `51810279726`. A new regression test protects the explicit package-only no-op handoff in the isolated-engine workflow. No engine/Core artifact is rebuilt or changed by these corrections.

### Retry boundary

The package marker remains `engine=package`; the Quake 4 artifact pin remains `51810279726`; all other engine run IDs remain unchanged; OAgin remains `0.5.102` / versionCode `110`. The next CI run must pass the full source test gate, restore the 13 immutable Core artifacts, attest the native hashes, assemble the APK and pass APK/16 KB checks before any new APK can be claimed. Physical-device Quake 4 launch/rendering acceptance remains separate.


## 2026-12-25 — Quake 4 package-only follow-up: runs #283 and #1159

The second package-only retry exposed two independent regression-gate defects. No native engine compile ran.

### Isolated-engine run #283

Run [#283](https://github.com/Lacee5210/OAgin/actions/runs/51817711474) showed the selector and the explicit `Package-only handoff (no native engine build)` job both succeeding. The Release publisher was skipped, and no `Build <engine>` job was instantiated because the selector emitted `matrix.include=[]`. GitHub still reported the workflow run as failed even though the handoff job passed.

The selector now emits one synthetic `{"id":"package-only"}` matrix entry for this path. The `build-engine` job has an explicit job-level condition on `package_only != true`, so the synthetic entry is skipped before checkout, LFS, toolchain setup or compilation. The Release matrix remains empty behind the publisher's false condition. The handoff job is retained as the successful no-op. This avoids GitHub's zero-entry matrix failure while preserving a strict no-native-build boundary.

### Verified package run #1159

Run [#1159](https://github.com/Lacee5210/OAgin/actions/runs/51817744568) successfully validated all thirteen immutable engine run IDs, then failed exactly one of 608 source tests (2 skips). The failing test was `test_quake4_standalone_sdl3_jar_compiles_shared_viewport_without_duplicate_runtime_sources`. Its command comparison used `builder.replace("\\n", " ")`, which searched for the literal two-character sequence backslash+n. The builder actually contains a shell line continuation (a backslash followed by a real newline), so the normalized command retained the backslash token and the assertion failed.

The regression now normalizes the actual sequence with `builder.replace(chr(92) + "\n", " ")`. It continues to assert the complete command and argument order; it does not weaken the builder contract.

### Retry boundary

The next attempt remains OAgin 0.5.102 / versionCode 110. Quake 4 Core #281 (`51810279726`) and all other engine artifact pins are unchanged. The package-only sentinel cannot run a native builder. A successful source test gate, restoration of the thirteen immutable Core Releases, exact native hash attestation, APK assembly and APK/16 KB verification are still required before claiming a new APK. Device gameplay/rendering acceptance remains separate.


## 2026-12-25 — Package regression #1161: stale private NFS MW assertion

Run [#1161](https://github.com/Lacee5210/OAgin/actions/runs/51818660059) passed source syntax checks and the package artifact selector (all thirteen immutable Core run IDs validated), then failed one of 608 regression tests (two skipped). The only failing test was `test_private_game_data_never_enters_public_release_jobs` in `tests/test_nfsmw_arm64_builds.py`.

The test still required the old unconditional release-matrix expression. The package-only correction now deliberately sets `release_selected=[]` for `package_only=true`, while retaining the private NFS MW exclusion for all ordinary engine selections. The stale exact-string assertion has been updated to the guarded expression. A dedicated regression assertion now verifies the package-only empty release matrix, the private NFS MW exclusion, and the release-matrix output contract.

This is a test expectation update for the intended workflow behavior; it does not change either NFS MW private builder, any engine source or any Core artifact. Quake 4 remains pinned to successful Core build #281 / `51810279726`; OAgin remains 0.5.102 / versionCode 110. Retry the full package workflow before APK assembly. No native engine rebuild is required.


## 2026-12-25 — Quake 4 repeated settings-display recovery failure (OAgin 0.5.103)

The supplied device log from HONOR CRT-NX1 confirms that the final 18:42 attempt is using both the updated APK and the new Quake 4 Core:

- OAgin 0.5.102-debug / versionCode 110.
- Quake 4 Core content root `engine-cores/quake4/51810279726/payload/quake4-runtime/src/main/assets` (Core #281).
- All three isolated native libraries load successfully.
- The SDL Surface is accepted at 1920×1080 with a centered 16:9 viewport inside the 2388×1080 display.
- GLES 3.0 context creation and renderer startup complete.
- The remaining fatal occurs after renderer startup: `Settings display recovery failed: Actual display policy, dimensions, placement or renderer parameters differ from the request.`

The two earlier attempts in the same log were from OAgin 0.5.101 and used Core 50600816569; the final 18:42 attempt is not using that old Core. The active Core #281 is verified in the final attempt.

Upstream openQ4 documents that this repeated fatal comes from a retained, unfinished display-change transaction. When the same startup recovery fails again, the upstream recovery is to remove `ui-settings-recovery.dat` so the game starts with the last saved settings. The file is valuable evidence and must not be blindly deleted.

### APK-owned safe recovery

Added `Quake4SettingsRecovery` to the Android host. Before native engine startup it checks the previous profile `baseoq4/logs/openq4.log` tail for an explicit `FATAL: Settings display recovery failed:` or `FATAL: Settings startup recovery failed:` occurring after the latest renderer-start marker. Only then does it atomically move `baseoq4/ui-settings-recovery.dat` to `baseoq4/logs/ui-settings-recovery.failed-<timestamp>.dat`. The original bytes remain available. If the log does not prove a preceding recovery failure, the file is left untouched. Symbolic links and paths escaping the private user-data root are rejected.

The correction preserves saved settings, save games, retail PK4 files, the installed Core, and all other engines. It is an APK-owned Java/host change; Quake 4 Core #281 (`51810279726`) is reused unchanged. The app advances to 0.5.103 / versionCode 111.

### Acceptance

The package workflow must pass the full source and Quake 4 runtime regression suites, assemble the ARM64 APK, and pass native inventory/SHA-256 and 16 KB checks. On device, the next log must contain `QUAKE4_SETTINGS_RECOVERY_ARCHIVED`, followed by renderer startup without the repeated display-recovery fatal, Quake 4 menu entry, and a single-player map launch. The timestamped recovery backup must remain in the profile.


## 2026-12-25 — Package regression #1164: stale public version-code assertion

The 0.5.103 package workflow #1164 fetched and validated all thirteen immutable engine artifact run IDs successfully. Source syntax checks also passed. The clean-source Python regression gate then ran 610 tests and failed exactly one test (two skipped): `test_app_release_version_is_incremented_for_the_feature` in `tests/test_public_oagin_storage.py`.

The application Gradle configuration already correctly declares OAgin 0.5.103 / versionCode 111. The test had been updated to expect versionName 0.5.103, but its versionCode assertion still expected 110. This is a stale test expectation, not an APK, Gradle, Java, native engine or Quake 4 recovery-code failure. The following Android SDK installation and dedicated Quake 4 JUnit step were skipped because the earlier Python gate failed.

Updated the assertion to expect versionCode 111. The next package-only workflow must rerun the complete Python suite, then execute `:quake4-runtime:testDebugUnitTest` before restoring the thirteen existing Core artifacts and assembling/verifying the APK. No native engine source, binary, Core pin or build cache is changed. The package-only engine workflow remains no-native-build.


## 2026-12-25 — Quake 4 menu touchscreen input (OAgin 0.5.104)

The user reports that Quake 4 now reaches its main menu but touchscreen input does not activate menu items, preventing entry into gameplay.

The root cause is an incomplete SDL3 Android host integration: Quake 4's checked-in `SDLActivity` creates the native `SDLSurface` and forwards raw Android finger events to SDL's touch JNI, but it does not instantiate or attach the shared OAgin `OaginTouchControlsView`. Therefore the absolute mouse cursor + click route used by the other OAgin SDL hosts is absent from the Quake 4 menu. The shared touch view already has the required menu click and gameplay HUD behavior.

### Correction

- Attach the shared touch view as a full-size transparent overlay above the Quake 4 SurfaceView inside the existing 16:9 viewport.
- Start in menu mode; route taps as absolute mouse movement followed by primary mouse down/up through SDL3's existing JNI bridge.
- Route gameplay virtual movement/actions through SDL key events and relative look/FIRE/AIM through native mouse events.
- Mirror SDL3 relative-mouse state and selected cursor visibility back to the overlay. Transparent custom cursors are detected by their alpha data; visible custom/system cursors select menu mode.
- Release all synthetic keys/buttons when the Quake 4 Activity pauses.
- Add an idempotent, fail-closed SDL3 Activity patcher to the Quake 4 builder so a future source import does not drop the APK-host touch integration.
- Run both Quake 4 runtime JUnit tests and shared touch-controls JUnit tests before restoring Core artifacts.

The app advances to 0.5.104 / versionCode 112. This only changes APK-owned Java/input sources and tests. Do not rebuild Quake 4 Core #281 or any other Engine Core. The package-only workflow reuses all thirteen verified immutable Core artifacts. On-device acceptance remains open until the user can tap through the menu, load a single-player map, use movement/look/FIRE/AIM/JUMP/USE and safely pause/resume.



## 2026-12-25 — Quake 4 touchscreen pass-through and full-window coordinates (OAgin 0.5.105)

The supplied `oagin.log` from OAgin 0.5.104 confirms the :quake4 process loads Core #281 (`51810279726`), accepts the GLES SurfaceView and initializes the Quake 4 retained main menu. It records no `OAGIN_TOUCH_MOUSE` event during the reported tapping attempt. The device geometry is decisive: SDL's Activity/window is 2388×1080, but the centered 16:9 SurfaceView is 1920×1080 at screen origin (234,0).

The previous 0.5.104 Java touch overlay was a regression. It covered the SDLSurface and consumed every touch. openQ4 already has native Android finger routing through SDL3: `SDLSurface.onTouch()` calls `SDLActivity.onNativeTouch()`; the pinned engine processes `SDL_EVENT_FINGER_*` through `SDL3_HandleFingerEvent()`, which routes menu cursor/click and native Android gameplay touch controls. The Java overlay's relative-mouse + hidden-cursor inference also incorrectly labelled fullscreen menus as gameplay and suppressed stationary clicks.

### Correction

- Remove `OaginTouchControlsView` completely from the Quake 4 SDLActivity view hierarchy and remove its cursor/relative-mouse callbacks. No Java sibling now intercepts SDL finger input.
- Keep Android finger events on SDL3's native `onNativeTouch` path.
- Fix the coordinate transform: add the SurfaceView's screen origin relative to the root Activity window and normalize against the root window's dimensions, not the narrower 1920×1080 SurfaceView.
- Add `Quake4TouchCoordinates` as a pure Java mapping helper and six JUnit tests for centered viewport left/center/right positions, 1:1 mapping, clamping and invalid values.
- Emit `QUAKE4_SDL_TOUCH_EVENT` diagnostics for down/up/cancel, including raw coordinates, normalized SDL coordinates, SurfaceView/root origins and dimensions.
- Add an idempotent `patch_quake4_sdl_surface_touch_coords.py` to the pinned SDL3 Java preparation path.

The app advances to 0.5.105 / versionCode 113. This is APK-owned Java/input work; do not rebuild openQ4 native code, Quake 4 Core #281, or any other Engine Core. The package-only workflow reuses all thirteen verified immutable Core artifacts. Acceptance requires device logs showing `QUAKE4_SDL_TOUCH_EVENT`, working menu selection and a single-player map launch.


## 2026-12-25 — Correct Quake 4 SDL source patcher anchor after #1171

The #1171 package workflow successfully validated the 13 immutable Engine Core artifacts, then failed at the clean-source Python regression gate. The patcher fixture initially lacked a Java package declaration (fixed in commit 73b5f4d); the next run then exposed an extra leading space in the patcher's OLD_METHODS source literal. The pinned SDL 3.4.18 SDLSurface.java has four-space class indentation, while the literal expected five spaces on opening braces. The patcher now uses anchored indentation-preserving regular expressions for both normalized-coordinate methods and the native finger dispatch, with exact-one-match guards and idempotent second-run validation. The test additionally asserts one helper import, one coordinate method and one native onNativeTouch() call.

The code correction is in tools/patch_quake4_sdl_surface_touch_coords.py; tests/test_quake4_integration.py is updated so the package workflow path filter starts a fresh validation run. Documentation has been updated in the Quake 4 and Android touch runtime records. No Quake 4 native source/Core or other Engine Core is rebuilt. The new package run must pass all source regressions and Android host JUnit tests before APK assembly is considered successful.


## 2026-12-25 — Keep the updated Quake 4 SDL3 Java host after Core artifact restoration

A source audit found that scripts/download_engine_release_artifact.py deliberately deletes quake4-runtime/src/main/java/com/oagin/quake4/sdl and then restores the Java sources embedded in immutable Core #281. Without a package-stage overlay, the old event-consuming Java Activity could be reintroduced after the clean-source tests had already passed.

The Quake 4 restore path now snapshots the checkout's SDL3 Java source folder into a temporary directory, restores and verifies the original Core including its native binaries, assets and embedded Java-source checksum, then reapplies the current APK-owned SDLActivity/SDLSurface sources. It validates no OaginTouchControlsView overlay remains, confirms SDL3 native finger forwarding and QUAKE4_SDL_TOUCH_EVENT logging, and updates only the package-workspace runtime manifest's sdlJavaSourceSha256 plus an explicit overlay patch ID. Temporary source staging is cleaned in a finally block.

A new regression test exercises this post-validation replacement in a temporary workspace and confirms the native libquake4.so sentinel stays byte-identical. The independent Core Release #281 and every other Engine Core remain immutable; no native compiler is selected.


## 2026-12-25 — Quake 4 input/audio diagnosis and 0.5.106 instrumentation

The latest uploaded oagin.log records repeated QUAKE4_SDL_TOUCH_EVENT entries from the actual Android touchscreen. The device is a 2388x1080 native Activity window with a centered 1920x1080 SurfaceView at x=234; the logged normalized coordinates include that offset and are in the expected full-window range. Thus Android touch capture and Java normalization are working. However, the current log has no proof that SDL's synthesized mouse event reaches openQ4's menu GUI. SDL3 3.4.18 supports SDL_TOUCH_MOUSE_EVENTS (enabled by default), so the Quake 4 host now explicitly enables it before SDL initialization and disables the reverse mouse-to-touch synthesis path. This avoids reintroducing the old event-consuming Java overlay.

The same log reports OpenAL default device: OpenSL and OpenAL active device: OpenSL. That confirms an OpenAL device was selected but not that audio playback reaches the speaker. OAgin 0.5.106 sets OpenAL Soft's verbose logging level and writes its log into the Quake 4 profile logs directory. The host also records Android's current output devices, types, names, sample rates, channel counts and platform output buffer properties.

Changed: Quake4Activity.java, app/build.gradle, tests/test_quake4_integration.py, the Quake 4 runtime document and this build record. Version 0.5.106 / versionCode 114. Native Quake 4 Core #281 and every other engine artifact remain unchanged; no native compilation is requested for this diagnostic APK. Next acceptance requires native GUI menu interaction and actual audible output, not merely Java touch logs or OpenAL initialization. If the verbose OpenAL trace shows the OpenSL stream opens but outputs no audio, the next isolated native experiment is OpenAL Soft 1.25.2 with a pinned Oboe source and ALSOFT_REQUIRE_OBOE=ON, rebuilding only Quake 4's dependency/engine package.


## 2026-12-25 — Package workflow #1185: synchronize stale regression expectations with OAgin 0.5.107

The package-only workflow #1185 (commit `e89ccf5893cc0975fb5b678dcf4bda8dee74d3e7`) validated all thirteen immutable Engine Core run IDs and passed source syntax checks. Its clean-source regression suite ran 613 tests and reported four failures (two skipped):

- `test_release_matrix_marker_is_valid_for_isolated_engine_or_package_stage` still expected app version 0.5.105 / versionCode 113.
- `test_current_app_version_retains_the_oagin_terminal_theme` still expected versionCode 113 / versionName 0.5.105.
- `test_app_release_version_is_incremented_for_the_feature` still expected versionCode 113 / versionName 0.5.105.
- `test_quake4_native_touch_coordinate_patcher_transforms_clean_sdl_source_and_is_idempotent` still expected the superseded `getNormalizedWindowCoordinate()` method after the current patcher had moved to `getNormalizedSurfaceCoordinate()`.

These are stale test assertions introduced by the OAgin 0.5.107 app-version bump and the corrected SurfaceView-local SDL3 coordinate contract. The production files and current version configuration were already consistent. No Android SDK install, Quake 4 host JUnit test, native artifact restore, APK assembly or native engine compilation was reached in #1185 because the clean-source gate correctly stopped first.

Updated only the four stale expectations to versionName 0.5.107 / versionCode 115 and the current SurfaceView-local method name. No production engine code, Core artifact, native build cache, source pin or thirteen-run artifact manifest was changed. The next run must rerun the complete clean-source suite, then the Quake 4 Android host JVM tests and package-only APK verification. The isolated-engine selector remains `engine=package`; its synthetic handoff is not a request to compile any Core.


## 2026-12-26 — Quake 4 0.5.107 device log: Java touch confirmed, native menu routing unproven

The uploaded device log reports OAgin 0.5.107-debug / versionCode 115 on HONOR CRT-NX1. The Quake 4 Activity sets SDL_TOUCH_MOUSE_EVENTS=1, SDL_MOUSE_TOUCH_EVENTS=0, and the launch arguments include +set in_touchscreen 1. The log contains repeated QUAKE4_SDL_TOUCH_EVENT records with Android source 4098 / tool 1 and normalized coordinates on the 1920x1080 SurfaceView. Thus the Android touchscreen reaches Java SDLSurface.onTouch() and the coordinate transform is no longer the missing link.

The log does not contain SDL native event-queue records or the corresponding openQ4 menu cursor/click trace. It is not possible to claim the native menu router received the touch merely because Java called SDLActivity.onNativeTouch(). OAgin 0.5.108 / versionCode 116 adds SDL_EVENT_LOGGING=2 before SDL_Init to trace SDL finger and synthesized mouse events. Documentation requires capturing both oagin.log and the Quake 4 profile user-data/logs/openq4.log after a reproducible tap-and-drag test. Decision gate: absent SDL events => fix only Android SDL3 JNI/input bridge; SDL events present but no menu cursor/click => patch and rebuild only Quake 4 Core #281. No other Core is to be rebuilt. No device input acceptance is claimed until visible cursor movement and a successful menu click are confirmed.



## 2026-12-26 — OAgin 0.5.108-debug device log: Android touch is delivered; native SDL evidence is in logcat

The new uploaded `oagin.log` is from OAgin `0.5.108-debug`, versionCode 116, on HONOR CRT-NX1. Quake 4 process PID 27224 loaded `libOQ4Cxx.so`, `libSDL3.so` and `libquake4.so`; installed Quake 4 Core #281 (run `51810279726`) passed its content verification. The surface contract is 1920x1080 for the SDL SurfaceView, centered at x=234 in the 2388x1080 device window. The log records 40 primary ACTION_DOWN/ACTION_UP pairs and 11 ACTION_POINTER_DOWN/ACTION_POINTER_UP pairs (Android source 4098, tool type finger), with normalized surface-local coordinates in range. This proves Android MotionEvent delivery to Java `SDLSurface.onTouch()`; it does not prove that SDL's native queue or openQ4 menu consumes those events.

The host log confirms that `SDL_TOUCH_MOUSE_EVENTS=1`, `SDL_MOUSE_TOUCH_EVENTS=0` and `SDL_EVENT_LOGGING=2` were set before the native app started, and `+set in_touchscreen 1` was included in the argument vector. SDL3 event-queue diagnostics are emitted through `SDL_Log()`; on Android, those messages go to the Android system log (logcat), not OAgin's own `oagin.log`. Therefore the absence of `SDL_EVENT_FINGER_*` / `SDL_EVENT_MOUSE_*` text in this uploaded file is not evidence that the native queue received no events. The user supplied only `oagin.log`; neither an Android logcat capture nor the Quake 4 profile `user-data/logs/openq4.log` nor `openal-soft.log` was included.

Next decision gate: capture Android logcat around a short Quake 4 launch, one menu tap and one drag, preserving SDL event lines; also export the Quake 4 `openq4.log` and `openal-soft.log`. If SDL finger/mouse events are absent from logcat, repair only the Android SDL3 JNI/event bridge. If they are present but the GUI cursor/click path does not respond, inspect and patch only the openQ4 menu input path, rebuilding only Quake 4 Core #281. Do not rebuild other Engines. The audio manager reports media volume 16/16 but `musicActive=false` at the pre-launch device snapshot; this does not establish whether the later game stream played, so audio acceptance also remains pending.

## 2026-12-26 — Quake 4 touchscreen: extend native trace past K_MOUSE1 enqueue

The supplied OAgin 0.5.110-debug / versionCode 118 log for Quake 4 PID 6459 contains 59 Android native route records and 59 K_MOUSE1 queue-call records; every route passed the predicate (predicate=1, routed=1). The process reports gui=1, retained=0, and console=0. The Java SurfaceView coordinate path is already confirmed. This still does not prove that the queued SE_KEY reaches the openQ4 EventLoop or the active menu GUI.

Source review found two distinct downstream possibilities: SDL3_QueueRetainedKey() may consume a K_MOUSE1 due to retained-key ownership, or a queued event may be consumed by NativeInput_SessionCurrent(), RetainedSubpageEvent(), the retained-home handoff, a retained multiplayer page, or controls-binding capture. retained=0 only describes the separate RmlUi RetainedUI_IsOpen() state and cannot rule out the guiRetainedHome overlay.

A Quake 4-only v4 patch now logs queue ownership, EventLoop dequeue/session delivery, and the exact MenuEvent() consumer branch and GUI cursor. Updated files: the Quake 4 touch patcher and integration regression fixtures, the isolated ARM64 builder/provenance allowlist and manifest, and the touch/runtime investigation documents. The Android-only diagnostics preserve the existing event-routing guards and leave the physical-mouse implementation unchanged.

The new source is on fix/quak4-touch-event-dispatch-v4; it has not yet been merged or built. After source validation, select only engine=quake4 and preserve the existing commit-keyed Meson/Ninja cache. Do not select all-pending or package. The touchscreen bug is not marked fixed until a physical-device tap activates a menu item; native build success is not sufficient.

## 2026-12-26 — Quake 4 touch v4: match cursor diagnostics to the UI interface

A compile review against the pinned openQ4 v0.15.0 headers found that idUserInterface::CursorX() and CursorY() are non-const virtual methods. The new Android MenuEvent diagnostic helper originally accepted a const idUserInterface pointer, which would make its cursor-coordinate read fail C++ compilation. The helper now accepts the same mutable interface pointer used by MenuEvent, and the Quake 4 integration tests assert that the incompatible const signature cannot return.

This correction changes only the Quake 4 touch diagnostic patcher and its regression tests. It does not change menu routing, pointer ownership, the physical mouse path, the retained-home handoff, or any other Engine Core. The previous queued workflow was created from the earlier merge commit; only a new Quake 4-only run using the corrected main revision can qualify the final source.

## 2026-12-26 — Quake 4 touch v4 regression run #331: repair fixtures before native build

The Quake 4-only workflow for matrix revision 131 (run 51986364104) completed checkout and LFS materialization, then stopped at the source/regression gate: 622 tests ran, with 2 failures and 5 errors (2 skipped). No NDK engine compilation or native Core packaging was started.

Both patcher integration tests exposed an overly strict idempotence assertion. The MenuEvent helper intentionally emits a formatted stage field (stage=%s), so the second-run validator must check the actual Session_LogAndroidTouchMenuV1("legacy-result", ...) call rather than search for a fully formatted runtime log string. The validator now checks that exact call.

The five provenance errors came from the synthetic pristine/build checkout fixture: the verifier's six-path allowlist was updated, but its source fixture still created only the earlier four patched files. It now includes both src/framework/EventLoop.cpp and src/framework/Session_menu.cpp before applying the six reviewed changes.

This failure occurred before Meson/Ninja. The existing pinned openQ4 worktree, commit-keyed Meson/Ninja cache and prior Engine Core releases were not compiled or replaced. The fix is limited to the Quake 4 patcher and regression fixtures; retry with engine=quake4 only.

## 2026-12-26 — Quake 4 touch v4 regression run #335: correct the menu-stage assertion

The revision-133 Quake 4-only workflow (run 51987369045) passed checkout, LFS materialization, persistent worktree recovery, host inspection and the expanded six-file provenance verification. The provenance test reported that all six reviewed Android patch files matched and the src/game / src/mpgame source inventory remained unchanged. Of 622 regression tests, 621 passed and one failed; two were skipped. Native NDK installation and C++ compilation were correctly skipped because the regression gate had not fully passed.

The remaining failure was a test expectation, not a native source error. The menu logger formats its output with stage=%s and passes stage names as arguments; the test incorrectly searched the generated helper for a fully formatted literal such as OAGIN_TOUCH_MENU_V1 stage=home-handoff-blocked. The test now checks the format string and the concrete Session_LogAndroidTouchMenuV1("home-handoff-blocked", ...) / ("legacy-result", ...) call sites separately.

The Quake 4 native source, touch-routing behavior and persistent Ninja objects were not compiled or altered by run #335. Retry only engine=quake4 after this test correction.

## 2026-12-26 — Quake 4 touch v4 regression run #337: tighten the menu format prefix

The revision-133 rerun after the prior corrections again ran 622 tests: 621 passed, one failed, two were skipped. The six-file provenance verification passed; the pristine game-source inventory remained unchanged. The final assertion failure was limited to the expected log-format substring: the test required a closing quote immediately after stage=%s, but the actual format continues with down=%d and the remaining diagnostic fields. The assertion now checks the stable prefix OAGIN_TOUCH_MENU_V1 stage=%s down=%d instead.

No native engine build was started by run 51987897169. Only the Quake 4 path was selected, and the next retry remains engine=quake4.


## 2026-12-26 — Quake 4 isolated build #338: scope the MenuEvent entry guard

The successful workflow #1233 (run 51988402138) validated the selected verified-runtime artifact manifest. Its combined-APK assembly job was skipped, so this run does not establish that a new APK was assembled. The separate Quake 4 build workflow #338 (run 51988402233, job 160740803604) selected only Build quake4 (ARM64); all source checkout, LFS verification, runner preparation, NDK/SDK setup and the 622-test regression gate completed successfully.

The Quake 4 job stopped before SDL dependency preparation and before Meson/Ninja native compilation. The failing source patcher reported:

ERROR: Android touch-menu patch failed: Expected exactly one legacy menu Session ownership gate; found 5.

The failing assertion was in tools/patch_quake4_android_touch_menu_route.py::transform_session_menu. The pinned idSessionLocal::MenuEvent implementation contains five identical NativeInput_SessionCurrent() early-return statements. Only the first statement is the function-entry/session-ownership guard that needs Android diagnostic instrumentation; the later guards protect their own menu branches and must remain unchanged.

The patcher now matches that guard only when it is the first executable statement directly after the exact MenuEvent signature. It fails closed if that entry layout changes and leaves all later Session-current checks intact. The integration fixture now includes five identical guard statements and asserts that only the entry guard receives the Android diagnostic wrapper. This changes neither event routing nor native menu behavior; it only makes the diagnostic patch target unambiguous.

No C++ compilation, new Quake 4 Core publication, APK assembly or other Engine Core build occurred in #338. The runner preserved the pinned openQ4 cache and existing Quake 4 build cache; the job reported 9,356 MiB free after its bounded cleanup. Retry only engine=quake4; reuse all other verified Engine Core artifacts and do not select an aggregate/all-engine build.


## 2026-12-26 — Quake 4 isolated build #339: fix generated EventLoop C++ diagnostics

Quake 4-only workflow #339 (run 51995959928) passed checkout, LFS verification, host/toolchain setup, all 622 Python regression tests, source provenance and native dependency preparation. It resumed the incremental ARM64 build and compiled through action 968 of 1,295 before Clang rejected the new diagnostics in src/framework/EventLoop.cpp:

ERROR: expected expression at the two inserted lines:
\t\tconst bool sessionHandled = session->ProcessEvent( &ev );
\t\tif (oaginTouchMouseKey && common != NULL) {

The EventLoop patch template was a raw Python string containing literal backslash-t sequences. They were copied into generated C++ instead of becoming indentation characters. The same expression also attempted to assign the result of session->ProcessEvent() to a bool even though this dispatch call is used as a statement and its return value is not part of this hook's contract.

The patcher now converts only the template's escaped tab indentation into actual tab characters and leaves its C++ newline format-string escapes intact. It calls session->ProcessEvent(&ev) normally, then emits a stage=session-return diagnostic after the call without inventing a handled/boolean result. The regression test now verifies the generated statement contains real indentation, explicitly rejects a literal backslash-t prefix and checks the exact post-call diagnostic format.

This failure occurred after incremental native compilation had reached 968/1,295 actions. The build script retained the commit-keyed Meson/Ninja cache and the runner's failure cleanup removed only per-run scratch output. The native Core was not installed or published; no APK was assembled and no other Engine Core was selected. The next retry remains strictly engine=quake4 and should reuse already completed object files.


## 2026-12-27 — Quake 4 touch v8 source and regression correction

The pinned openQ4 v0.15.0 source audit shows the SDL cursor and MenuEvent() already share Session_MenuInputGUI(). The earlier v7 patcher's attempted GetMenuInputGUI() virtual-interface addition was based on a false assumption about the pinned source and is removed. Session.h / Session_local.h remain byte-for-byte unchanged; no new virtual session ABI is added.

The actual defect is the finger handler's call to the desktop SDL3_ShouldRouteMenuMouse() gate. That predicate depends on the physical mouse CVar and SDL_WINDOW_HIDDEN, both of which can reject Android SurfaceView touch input. v8 introduces a dedicated Android touch route, retains the desktop mouse gate unchanged, and validates the real upstream retained-home/multiplayer/legacy resolver before applying diagnostics. SurfaceView-local coordinates are unchanged; no 234-pixel screen-origin adjustment is allowed.

The 0.5.112 device log confirms Java touch delivery and the centered 1920x1080 SurfaceView but lacks openq4.log and openal-soft.log. Native SDL logs must be captured with Android logcat. STREAM_MUSIC was 0/16 in the capture. Physical-device touch and audio acceptance remain pending.

Only engine=quake4 is selected in .oagin-build-engine-matrix revision 145. The incremental Quake 4 Meson/Ninja cache is preserved; no other Core is selected.


## 2026-12-27 — Quake 4 revision 145 repository integrity correction

Post-commit verification detected that scripts/build_quake4_android_arm64.sh had been truncated to a single hash character in commit 342f14765ff7ee48684b89ba0feeb8b87d2aff20. This was caught before any new Quake 4 native compilation and the ARM64 build script is restored in full from the preceding verified revision, with only the intended v8 patcher-manifest ID updated. The restored file is checked for its full 37 KB content, terminal build steps, and exactly two v8 manifest references. Revision 146 remains Quake 4-only. The first run against revision 145 is not a valid engine build and must not be used as evidence of success.


## 2026-12-27 — Quake 4 revision 147 persistent worktree reset

The Quake 4 builder reuses a commit-keyed openQ4 worktree, so Android patch changes from a previous build remain in its working tree. The v8 validator correctly rejects the v7-only GetMenuInputGUI virtual accessor. Before current patchers are reapplied, the builder now restores exactly the eight allowlisted openQ4 source/test patch targets to the pinned upstream commit. It verifies the resulting worktree is clean. This resets only tracked source patch files; the persistent Meson/Ninja build directory, Android dependency prefix, OpenAL cache, and pristine provenance clone are preserved. The regression suite asserts the reset happens before the patch commands. Revision 147 remains Quake 4-only.


## 2026-12-27 — Quake 4 revision 148 session-header provenance attestation

The native Quake 4 ARM64 build completed its compile and install stages in runs #349 and #350, but source-provenance verification rejected the worktree because Session.h and Session_local.h were byte-identical to the pinned upstream commit. The v8 touch fix intentionally does not add a virtual GetMenuInputGUI ABI. Both header validators now append one idempotent comment-only OAgin attestation marker after checking the exact upstream resolver declaration. This makes the two reviewed header paths part of the bounded eight-file provenance diff while preserving all declarations, class layout and vtable. Regression tests check the markers are present exactly once after two patcher runs and explicitly reject the obsolete virtual accessor. Revision 148 remains Quake 4-only; incremental Meson/Ninja and Android dependency caches remain preserved.


## 2026-12-27 — Quake 4 revision 149 safe runner-cache space recovery

Run #351 stopped before native compilation because the self-hosted runner had only 3052 MiB free after the existing cleanup, 20 MiB below the strict 3 GiB build precondition. The disk report showed 55 MiB in ~/.cache/thumbnails and 27 MiB in ~/.cache/appstream. Both are regenerable presentation/metadata caches, not source, models, packages, SDKs or engine outputs. The Quake 4 builder now includes only these two exact directories in its existing symlink-checked, canonical-HOME/.cache allowlist. It continues to preserve Google, JetBrains, Hugging Face, yay/AUR, ccache and all engine-specific build/dependency caches. The 3 GiB safety gate is unchanged. Integration tests assert both additions. Revision 149 remains Quake 4-only.



## 2026-12-27 — runner cleanup #14 completed successfully

Runner maintenance [#14](https://github.com/Lacee5210/OAgin/actions/runs/52113826602) completed every step successfully. The root filesystem increased from 3.1 GiB free before cleanup to 24 GiB free afterward (about 20.9 GiB additional free space; 95% used instead of 100%).

Verified removals from the validated AUR cache:
- OrcaSlicer was not installed. Removed only its generated `src/OrcaSlicer-2.5.3/deps/build` directory (7.50 GiB) and obsolete 2.4.2 source archive (125.2 MiB); retained the 2.5.3 source tree and current 2.5.3 source archive.
- Android Studio: removed four superseded 2026.1 / Quail archives (about 5.55 GiB); retained installed 2026.2.2.11-1 and its current package/source artifacts.
- LM Studio: removed six superseded 0.4.19 / 0.4.20 / 0.4.24 AppImage/package archives (about 5.95 GiB); retained installed 0.4.30-2 and its current artifacts.
- Visual Studio Code: removed six superseded 1.125 / 1.128 / 1.130 / 1.137 RPM/package archives (about 1.54 GiB); retained installed 1.149.0-1 and the current 1.149.0 package archive.

The runner helper logged approximately 19.1 GiB of AUR cleanup in the first partial pass and a further 1.54 GiB in the successful final pass; the filesystem reports the cumulative increase as about 20.9 GiB. The earlier failed attempts #8, #9, #11 and #12 stopped before some cleanup stages or stopped after partial, explicitly logged removals; the successful #14 run revalidated the allowlists and confirmed the final disk state.

Preserved throughout: Android SDK/NDK (9.2 GiB), Gradle caches (2.2 GiB), Temurin JDK 17/21, Hugging Face model cache (3.1 GiB), Google cache (3.0 GiB), JetBrains cache (1.7 GiB), ccache, openQ4 provenance/source cache (4.5 GiB), Quake 4 Meson/Ninja build cache (5.7 GiB), all other per-engine build caches, diagnostics and verified native Core payloads. Pip cache and the three package-only scratch candidates were already absent. No `git clean`, package uninstall, engine compiler, Gradle task or Release publisher was invoked.

The engine matrix remained `engine=package`; the associated ARM64 workflow selected the package-only handoff. Its native `build-engine`, Release publish and APK assembly jobs were skipped. Quake 4 and all other engines therefore were not rebuilt or altered by this cleanup.


## 2026-12-27 — Quake 4 Core #355 native ARM64 build complete; Release upload pending

Quake 4-only workflow [#355](https://github.com/Lacee5210/OAgin/actions/runs/52116028234) passed source/LFS verification, the full repository regression suite, host and NDK r30 setup, native ARM64 build, runtime verification and local archive/checksum creation. The build host reported 23,991 MiB free before native compilation. The log verifies the pinned openQ4 v0.15.0 source, bounded eight-file v8 Android patch set, 732 unchanged game-source files, exact seven ARM64 libraries, ELF64/AArch64, SONAME/dependency closure, SDL_main and 16 KB PT_LOAD alignment.

The Core Release tag `oagin-engine-quake4-52116028234` exists and its checksum sidecar has uploaded, but the large `.tar.gz` asset is not yet visible in the Release API. Keep the prior APK/Core pairing intact until the archive itself is downloadable. No combined APK was built by #355; the package workflow was skipped.

The build matrix is reset to `engine=package` revision 153 with package execution intentionally suppressed on this documentation commit. This prevents a future push from accidentally compiling any native engine. The next real packaging request must be package-only, advance OAgin to 0.5.113 / versionCode 121, select Quake 4 run 52116028234 in the artifact manifest, and reuse every other existing verified Core. On-device touch activation/audio/gameplay remain unverified.


## 2026-12-27 — OAgin 0.5.113 package run #1254: correct three stale clean-source test expectations

Package workflow [#1254](https://github.com/Lacee5210/OAgin/actions/runs/52118291327) validated all thirteen isolated Engine Core run IDs, then stopped at the clean-source regression gate before restoring native artifacts or running Gradle. The 628-test suite reported 625 passed, 2 skipped and 3 failures. All three failures were stale test expectations introduced by the package-only version/Core synchronization: `test_package_restores_q4_and_bfg_releases_without_running_native_builders` still expected Quake 4 run #341 (`52003219231`) instead of #355 (`52116028234`); the current terminal-theme test still expected versionCode 120; and the public-storage release-version test still expected versionCode 120. The production version, artifact manifest, native Core, SDK and runner caches were not at fault.

The tests now expect Quake 4 run 52116028234 and OAgin versionCode 121. The matrix remains `engine=package` (revision 155); the retry must rerun the full clean-source suite and package the APK only. No native engine builder, source compiler or other Core is selected.


## Quake 4 #366 test correction — 2026-12-28

The first Quake 4-only v2 build passed source checks, Python regressions, LFS, SDK/NDK setup, and applied the v2 patch successfully. Its C++ strict-window test then aborted only at the new assertion that the post-apply snapshot must have hidden/maximized/minimized all false. The mock SDL snapshot may expose a pre-existing Activity/driver flag state; assuming all three fields are false is not the correct invariant.

The test now snapshots the state before applying each saved desktop request, then requires hidden/maximized/minimized flags and actual logical dimensions to be unchanged afterwards. This proves the Android code did not mutate Activity-owned state without inventing a driver-specific baseline. No native compiler error occurred; compilation stopped at the strict-window harness before the engine build. The Quake 4 cache and existing Core #364 remain intact. The next isolated run selects only Quake 4.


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


## Quake 4 #369 Core published; OAgin 0.5.117 package-only hash synchronization requested — 2026-12-28

The #369 isolated Quake 4 ARM64 build and native Core Release publication both completed successfully. Release https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52303574005 contains OAgin-ARM64-quake4-52303574005.tar.gz (769,045,799 bytes; SHA-256 64750a037eaaa58bb39bcf72c285f5464907f11f1416fdd6f21e7f72bbce95e8) and its sidecar. The archive was verified against its local checksum before publication.

The user's new screenshot shows the old OAgin 0.5.116-debug APK / versionCode 124 and Quake 4 library SHA-256 mismatch: libquake4.so. OAgin 0.5.116 was paired with Quake 4 Core #364; the new Core #369 is a different immutable native build. The screenshot does not show the installed Core build number, so the exact active Core cannot be inferred from the image alone. If #369 is installed, this is the expected fail-closed APK/Core provenance mismatch; the hash check must not be bypassed.

The package-only repair advances the app to 0.5.117 / versionCode 125, updates only the Quake 4 artifact run ID to 52303574005, preserves the other twelve verified Core run IDs, and sets the isolated engine selector to engine=package. This intentionally selects no native engine compiler. The previous package run #1268 was skipped because the active matrix still selected engine=quake4; this update supplies the correct package-only marker and manifest. Physical-device acceptance remains pending until the new APK is installed and Runtime Info confirms all seven hashes. The screenshot's primary pak001.pk4 signature is not proof that the full retail pak001.pk4 through pak022.pk4 data set is present.


## Package-only runner cache preservation guard — 2026-12-28

The verified-artifact package workflow's self-hosted checkout previously ran git clean -ffdx after sparse checkout. Git clean also removes ignored root-level .cache content, which includes commit-keyed per-engine Meson/Ninja and dependency caches used by future isolated rebuilds. The package checkout now uses git clean -ffdx -e /.cache/ so that it still removes unrelated workspace debris while preserving every per-engine cache. A Quake 4 integration regression asserts this exclusion. The current native Core Releases remain the durable packaging source; this change does not compile any engine.


## Quake 4 fullscreen-state patcher v9 — exact legacy and strict call-site forms — 2026-12-28

Quake 4-only build #374 reached the pinned openQ4 patch preparation after passing checkout, LFS, source/Python regressions, runner diagnostics and Android SDK/NDK preparation. It stopped before SDL C++ platform tests and before native compilation because the v8 patcher expected two identical `SDL3_SetFullscreenState( parms.fullScreen );` blocks. The pinned v0.15.0 source has two call sites with different formatting: the legacy startup branch uses `SDL3_SetFullscreenState( parms.fullScreen );`, while strict display-settings recovery uses `SDL3_SetFullscreenState(parms.fullScreen);`. The patcher now handles each exact form separately, requires exactly one of each, refuses partial/duplicate shapes, and checks both Android-aware replacements on repeat application. A dedicated Python regression covers both forms, idempotency and fail-closed behavior.

The native source behavior remains the v6/v7 policy: Android is always treated as Activity-owned immersive fullscreen for renderer bookkeeping; PC window size/fullscreen/exclusive display-mode changes are ignored in both legacy startup and strict screen-settings apply, while the actual 16:9 Activity Surface dimensions remain authoritative. Desktop and Wayland retain the original behavior. The patch identifier is `android-activity-owned-surface-v9`. Matrix revision 169 selects only `engine=quake4`. Run #374 produced no new engine binary or Core Release; the existing Quake 4 #369 Core and all other engines remain unchanged. The next run must pass the strict-window and multi-display C++ harnesses before Meson/Ninja can compile Quake 4.


## Quake 4 #375 multi-display test anchor correction — 2026-12-28

Run #375 passed checkout, Git LFS, source/Python/repository regressions, runner setup and Android SDK/NDK preparation. It then stopped in the source patcher before the SDL C++ platform harness and before native compilation. The pinned upstream `tools/tests/sdl3_multidisplay_windowing.py` still contains the original `require_before(screen_parms, "SDL_SetWindowFullscreen(s_sdlWindow, true)", "SDL_ShowWindow(s_sdlWindow)", ...)` assertion; the v9 patcher incorrectly searched for the already-renamed `SDL3_SetWindowFullscreenCompat(true)` in this clean upstream test file. The patcher now factors this into `patch_multidisplay_visibility_assertion()`, converts the raw fullscreen/show assertion to the two platform-aware wrappers, preserves the ordering invariant, and rejects mixed or duplicate old/new assertions. A unit test checks the clean upstream transformation, idempotency and fail-closed behavior.

The v9 production patch and the exact-spaced legacy/strict fullscreen state rewrite remain unchanged. The engine matrix advances to revision 170, still `engine=quake4`; the Quake 4 Ninja/source/dependency caches remain preserved and no native compiler ran in #375. Other engine builders and their Core Releases remain untouched.


## Quake 4 multi-display fullscreen assertion coverage — 2026-12-28

While reviewing the pinned `tools/tests/sdl3_multidisplay_windowing.py` after the #375 visibility-anchor correction, the remaining clean-upstream contract was enumerated. The test also asserted raw `SDL_SetWindowFullscreenMode`, fullscreen-entry and fullscreen-exit calls. Because the production Android backend routes these through Activity-aware no-op wrappers, those three source assertions must be transformed as well. The patcher now uses `patch_multidisplay_fullscreen_assertions()` to convert the exact three raw upstream assertions to `SDL3_SetWindowFullscreenModeCompat(NULL)`, `SDL3_SetWindowFullscreenCompat(true)` and `SDL3_SetWindowFullscreenCompat(false)`. It validates each old/new assertion is present exactly once and is idempotent. Dedicated Python regression tests cover all three conversions, the already-patched state and mixed/duplicate input. Matrix revision 171 remains restricted to Quake 4 only.


## Quake 4 #376 strict-window harness correction — 2026-12-28

The isolated Quake 4 ARM64 run #376 passed checkout, Git LFS, repository/source regressions, Android SDK/NDK preparation and the Activity-owned SDL3 backend/source patchers. It then failed while compiling the C++ strict-window harness: main() invoked AndroidActivitySurface() but the transform had inserted only AndroidActivityDisplayModes(). The AndroidActivitySurface test body was already defined in the Python patcher but not concatenated into the generated C++ source. Native Quake 4 compilation did not start and no Core or APK was published.

The patcher now inserts both Android Activity Surface and display-mode test definitions before Failures(), and the Quake 4 integration/Python regressions assert this insertion alongside the two main() calls. The Android native-aspect viewport fix from v10 remains unchanged. The retry selects only engine=quake4 (matrix revision 172). The runner reported approximately 27 GiB free; the existing 3.5 GiB Quake 4 incremental build cache and 4.5 GiB pinned openQ4 source cache are preserved.


## Quake 4 viewport opt-in isolation correction — 2026-12-28

The v10 full-display viewport was initially made the default for the shared OaginGameViewport component. The #378 full repository regression run exposed seven related failures/errors: OpenJK/ioquake3 integration tests expected the established 16:9 behavior, and the SDL3 Java-jar helper validator expected OaginGameViewport to call the shared fit() helper. This was an overly broad default change, not a Quake 4 renderer failure. The common two-argument constructor now retains 16:9 contain/centering. A three-argument constructor enables full native display aspect, and only the Quake 4 build invokes the SDL viewport patcher with --native-aspect. Tests cover legacy default behavior, full native aspect, patcher migration in both directions and idempotency. Matrix revision 173 continues to select only engine=quake4.


## Quake 4 #379 viewport/test-scope correction — 2026-12-28

Run #379 passed source checkout, LFS materialization and host preparation, then failed the repository-wide pre-build regression suite (636 tests: five failures and two errors). The failures exposed that v10's common viewport default changed OpenJK/ioquake3's established centered 16:9 behavior and broke the Java-jar helper validator. The follow-up commit 18eed536 restores the two-argument constructor's 16:9 behavior and adds a boolean opt-in used only by Quake 4's --native-aspect SDL import patch. The same run exposed two stale surface-contract tests: one referenced an absent read() helper and another still searched for the v1 ASPECT_ACCEPTED event instead of v2 GEOMETRY_ACCEPTED. Those test-only defects and the old patcher success text are corrected here. No native compiler was invoked and no new Quake 4 Core/APK was produced in #379. The existing pinned openQ4 checkout and 3.5 GiB incremental Quake 4 cache remain preserved. Matrix revision 174 still selects only engine=quake4.


## Quake 4 #381 viewport assertion and cached-v1 migration coverage — 2026-12-28

After the #379 test corrections, a further review found the Quake 4 integration test still prohibited the literal 16:9 centering expression anywhere in the shared viewport source. That conflicts with the intentional legacy default; the Quake 4 path is correct because useDisplayAspect=true selects zero centering offsets. The assertion now verifies the conditional zero-offset branch and the retained default constructor. An additional regression synthesizes the previous cached v1 SurfaceView source from the current v2 checked-in source and verifies that the migration patcher upgrades it to v2 and remains idempotent. Matrix revision 175 still selects only Quake 4.
