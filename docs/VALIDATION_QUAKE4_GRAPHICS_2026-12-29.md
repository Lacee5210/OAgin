# Quake 4 Android graphics and display validation — 2026-12-29

## Scope and evidence boundary

This record continues the Quake 4 / openQ4 v0.15.0 Android graphics investigation. It is based on the checked-in OAgin source, the existing Quake 4 validation records and GitHub Actions state inspected on 2026-12-29. The uploaded image is a GitHub Actions run-list screenshot, not a gameplay capture; it does not establish whether the rendered image on the handset is stretched or whether an in-game setting was applied.

The active build selector is `.oagin-build-engine-matrix` with `engine=quake4`, revision 187. The native build is isolated to Quake 4; no other Engine Core is selected.

## Findings: display resolution, scene scale and apparent zoom are different controls

Android owns the physical display, immersive fullscreen state, orientation and Surface dimensions through the Quake 4 Activity. The old PC controls for exclusive display mode, desktop window size, refresh rate, custom width/height and multi-display cannot change the Android Surface. They are hidden on Android and guarded in the native command handlers.

The in-game `r_screenFraction` / Resolution Scale setting changes the 3D scene render target only. The HUD and menu remain at the native drawable size. On the Android GLES backend, supported scale choices are 10%, 25%, 50%, 75%, 85% and 100%; values above 100% require the desktop supersampling path and are not supported by this Android GLES configuration. Sub-native scaling requires MSAA Off. A saved Android value above 100 is clamped to 100 when the video settings are populated.

The System GUI is shared by desktop and Android. Patch `android-activity-managed-display-settings-v3` therefore keeps the original PC widget and its full 10–200% choices, gated to desktop, and creates a separate Android-only widget with the GLES-supported 10–100% choices. Both bind to `r_screenFraction`. This avoids breaking the upstream renderer safety check or changing desktop behavior.

## Apparent zoom and aspect-ratio investigation

The earlier viewport history contains two competing hypotheses. The centered 16:9 wrapper limited a recorded 2388×1080 Activity to a 1920×1080 SDL drawable. A later change passed the full 2388×1080 drawable to openQ4. That later change was intended to preserve more horizontal view, but the handset screenshots still show a wide-angle/zoom-like presentation and perspective stretching during turns. The native-aspect change is therefore being rolled back for Quake 4 pending direct device validation; it is not being treated as a proven visual fix.

The game computes its projection from the drawable aspect. With the standard 90-degree horizontal 4:3 reference, a 2388:1080 drawable (2.211:1) expands the horizontal FOV to about 117.8 degrees; a 16:9 drawable produces about 106.3 degrees. The larger horizontal projection exposes more of the extreme side field, where perspective distortion is more apparent during camera rotation. This changes camera projection, not the physical proportions of stored texture pixels. The selected correction is to restore Quake 4's centered 16:9 game viewport, while keeping the Android Activity and physical display at their native dimensions.

The existing SDL surface contract still validates exact agreement between the SurfaceHolder buffer, SurfaceView, measured View and OAgin viewport. It is an integrity/geometry check, not a requirement that the game's drawable fill every horizontal pixel. It continues to record `QUAKE4_SURFACE_GEOMETRY` with the buffer, view, measured bounds, screen origin, full display size, aspect and render viewport before publishing a resize to openQ4.

For a 2388×1080 Activity, the expected game drawable is 1920×1080, centered with 234 pixels of unused horizontal space on each side. The geometry log should therefore show buffer, view, measured view and render viewport all at 1920×1080, while the display remains 2388×1080. A rejected or mismatched geometry is still a failure; do not add a touch-coordinate screen-origin offset because input coordinates remain SurfaceView-local.

## CI findings and current state

- Quake 4 Core #391 (workflow run 52384125038) is the previously verified seven-library ARM64 Core paired in the OAgin 0.5.118 / versionCode 126 manifest. The package record reports 642 regression tests passed, two skipped, and 16 KiB ELF load alignment verified. These are build/package checks, not physical-device graphics acceptance.
- Isolated build #393 (run 52400902675) failed before Meson/Ninja native compilation. Its old v2 GUI patch removed the PC supersampling choices from the shared `system.gui`; upstream `renderer_supersampling_safety.py` then failed because it could not find the full 10–200% range. This was a source-test failure, not a compiler or renderer failure.
- Patch v3 restores the desktop list and creates the Android-only GLES list. Its isolated Quake 4 build #394 (run 52403360704, source commit 6deeff2195, selector revision 187) was queued on the self-hosted runner at the time of this record. The newer run #395 (run 52404247346, commit d78081e850) had not yet published a job result. Neither is counted as a successful build here.
- Ghidra renderer symbolication run #10 (run 52404247307) was in progress against the exact APK/ELF diagnostic workflow at the time of inspection. The earlier Ghidra #7 output was invalid/incomplete because the Java post-script did not compile. The current workflow now fails closed on script compilation/load errors and requires the expected renderer caller/CFG sections.
- The separate renderer GLES SIGSEGV at renderer PC 0x304788 remains under exact-binary analysis. The current evidence does not prove which object producer supplied the invalid base pointer. Do not patch the renderer or attribute the fault to MSAA, Balanced quality or the GPU driver without the completed Ghidra trace and matching crash/build identity.

## Next acceptance gates

1. Complete the queued Quake 4-only build and inspect the source/regression, native link, ARM64 library inventory, dependency closure, provenance and 16 KiB alignment results. Other Engine Cores must remain untouched.
2. Update the APK artifact manifest to the newly verified Quake 4 Core only after the Core archive and checksum are published; then run the package-only workflow. The package-only workflow must reuse all other verified Engine Cores and must not invoke native engine compilers.
3. On the handset, confirm that Runtime Info reports the matching APK/Core hash pair. Export `oagin.log` after one launch with the Android Resolution Scale at 100%, then inspect `QUAKE4_SURFACE_GEOMETRY`. Confirm buffer, view, measured view and render viewport are identical and match the actual landscape Activity bounds.
4. Verify 100% scene scale first. Then test a sub-native scale only with MSAA Off. Test Balanced/MSAA recovery separately and retain `openq4.log` around renderer initialization. Do not treat cursor visibility, successful CI or successful EGL context creation as proof of menu interaction, gameplay stability or every graphics preset.
5. If the full native-aspect drawable is accepted but texture proportions still appear wrong, inspect the matching renderer logs and a gameplay screenshot before changing FOV, texture filtering, projection or framebuffer code.

## Decision

The source already contains the correct separation between Android physical display ownership, native-aspect drawable sizing and 3D scene scaling. Patch v3 fixes a concrete shared-GUI regression from v2, but its isolated native build and physical-device behavior are still pending. The apparent zoom has a plausible, documented viewport/FOV cause; it is not yet possible to certify the handset symptom as fixed without the current geometry log and a gameplay capture. The independent GLES renderer crash remains a separate Ghidra investigation.


## Follow-up: pre-build regression failures and corrected retry — 2026-12-29

Two isolated attempts exposed the same missing helper in patch v3:

- Quake 4 build #394 (run 52403360704, source commit 6deeff2195) ran 647 repository tests, with two skipped, then stopped because `translated_text()` called `replace_localization_value()`, which was absent from the patcher module. No Meson/Ninja native compilation started.
- Quake 4 build #395 (run 52404247346, source commit d78081e850) repeated that same pre-compilation error. Its checkout predates the helper restoration below; it is not evidence that the corrected source failed.

The helper was restored in `tools/patch_quake4_android_display_settings.py` (commit `96df80b5d86b813dd0247b71de63f794dd756f5f`). It updates exactly one matching language key, preserves indentation/key formatting and fails closed if the key is missing or duplicated. A focused uniqueness/format regression was added in `tests/test_quake4_android_display_settings.py` (commit `34144b6f79b9597a96856a8ee692886f5571796f`). A direct logic check passed for one replacement and duplicate-key rejection; the repository's full suite still must confirm it.

The isolated engine selector was advanced to revision 188, still with `engine=quake4` only. Build #396 (run 52405415753, source commit `9bbdb16ddbb93b67b203a43af59a8a9edc6a207e`) is queued to test the corrected source. Do not start another Quake 4 compilation while this run is queued/in progress.

## Ghidra workflow shell correction

Ghidra run #10 (run 52404247307) verified the exact OAgin 0.5.116 APK digest and extracted both target ARM64 ELF files, then failed before invoking AnalyzeHeadless. The shell's `if grep ...` error gate contained two trailing backslashes on continuation lines, so Bash reported a syntax error near `||`. This was a workflow shell-quoting defect, not a Ghidra analysis result.

The two line continuations were corrected to one backslash in `.github/workflows/quake4-renderer-crash-symbolication.yml` (commit `0d4a9f05778f0fcf3a67f568c6f1746c6746504e`). A regression now asserts the error-gate lines contain exactly one continuation slash (commit `2d82da77e8ecf7cf13b05c96d1fafb450f046232`). Ghidra run #11 (run 52405182472) was queued/in progress after this correction; its successful post-script completion and required caller/CFG output are not yet established.

The #10 temporary 213 MiB APK/Ghidra workspace was removed by the workflow cleanup step. Persistent Quake 4 build caches, SDKs and unrelated user caches were not deleted.


## Verified-package workflow gate

Package workflow runs #1299/#1300/#1302 must not be interpreted as new APK builds while the selector still says `engine=quake4`. The workflow deliberately reports `ready=false` and skips `Assemble and verify combined ARM64 APK` until the Quake 4-only native request finishes, its successful Core run ID is written into `.oagin-engine-artifact-runs.json`, and the selector is changed to `engine=package`. This gate prevents a failed or still-running Core from being paired into an APK and prevents other verified engine Cores from being rebuilt.


## RmlUi 6.3 dependency integrity repair — 2026-12-29

### Failure evidence

Quake 4 ARM64 build #396 (Actions run 52405415753) passed the source/regression gate and Android toolchain preparation, then stopped at Meson dependency setup before native compilation. The pinned openQ4 v0.15.0 `subprojects/rmlui.wrap` expected codeload archive SHA-256 `d977298bb6147610e5984d5db85ddf284020d655a8713913f6982074f1dbdede`; the runner actually received `a2b794d62404da1e7832ac09e05d701a5577231991e44dfc43cd25e20de7e6ab`. The build correctly rejected the source bytes. The expected hash was not weakened or replaced with the mismatching digest.

### Corrected dependency pin

The official RmlUi 6.3 release tag resolves to immutable Git commit `ba95ffe8bfb6370efb2cdcca927eaad4710c5413` (see [the upstream release commit](https://github.com/mikke89/RmlUi/commit/ba95ffe8bfb6370efb2cdcca927eaad4710c5413)). The Quake 4 builder now migrates only the exact pinned upstream wrap to a Meson `wrap-git` entry for that full commit SHA. It retains the required `RmlUi-6.3` directory name, openQ4's local `subprojects/packagefiles/rmlui` overlay and the explicit `diff_files` list for all six existing compatibility patches. Meson's wrap documentation supports `diff_files` for current `wrap-git` dependencies; the patches are applied after the overlay copy. Meson's wrap documentation explicitly supports a pinned Git revision, `directory`, and `patch_directory` for `wrap-git` dependencies: [Meson Wrap dependency system](https://mesonbuild.com/Wrap-dependency-system-manual.html).

The builder downloads RmlUi separately before the SDL3 dependency and checks `git rev-parse HEAD` against the pinned full commit before Meson setup proceeds. It removes only a stale RmlUi 6.3 extracted source directory when that directory is not the expected Git commit, plus the old archive-cache file; it does not remove the openQ4 checkout, the persistent Ninja/Meson build directory, SDL3/OpenAL caches, SDKs or unrelated caches. The RmlUi wrap file is included in the bounded 22-file Android/dependency patch inventory and its SHA-256 is recorded in the native Core manifest.

### Regression protection and retry

Added `tools/patch_quake4_rmlui_wrap.py` and `tests/test_quake4_rmlui_wrap.py`. The patcher is idempotent, verifies the exact prior upstream wrap, rejects unknown wrap contents and symlinks, and checks its post-write contents. Tests cover exact migration, commit/overlay retention, idempotency, unknown-content rejection and symlink rejection. The main Quake 4 integration suite verifies builder call order, exact Git commit validation and provenance inclusion.

Quake 4 build #397 (Actions run 52515740193, source commit `233f419e3452ee632de95a17554c2bc221691118`) was queued with `engine=quake4` only. It includes the immutable RmlUi pin, source provenance allowlist update and regression test. The next acceptance gate is a completed source/regression gate, successful RmlUi Git checkout/hash verification, then a completed ARM64 native build and the exact seven-library/ELF/dependency/16 KiB checks. No new Core or APK is claimed until those steps and publication succeed.


## Final Quake 4 manifest gate correction and current queued build — 2026-12-29

The first two runs after the RmlUi Git pin were intentionally stopped before native compilation by a stale literal list in the final generated-Core-manifest verifier:

- #397 (run 52515740193, source commit 233f419e34) passed the new RmlUi Git pin helper and the 22-file source-provenance check, then its Python suite reported one failure in `test_quake4_builder_runs_only_quake4_touch_and_openal_source_patches_before_build`: the final `doc["androidPatchedSourceFiles"]` assertion did not yet include `subprojects/rmlui.wrap`.
- #398 (run 52516120322, source commit bdd23697dc) repeated the same assertion failure. It also passed the new wrap-git patcher tests. Both runs completed 657 tests with two skipped and one failure; neither started Meson/Ninja native compilation.

The build script's final artifact-manifest allowlist now includes `subprojects/rmlui.wrap`, and the integration regression extracts the final assertion block rather than relying on the earlier generated manifest list. This is separate from the already-added provenance verifier and source-hash list, both of which accepted the 22nd reviewed file.

Quake 4 ARM64 build #399 (run 52516427322, source commit `56594b3bd557c3d0fcf09cfd5fa3a950dc1c0e30`) is the corrected attempt. It keeps `engine=quake4` and uses the existing Quake 4 source/build cache; all other Engine Cores remain unchanged. At the time this note was written, #399 had not yet been assigned a running self-hosted job, so no successful native build or new Core is claimed. The previous verified Core #391 remains the installed/publishable baseline until #399 completes native compilation, ELF/dependency/16 KiB verification and Release publication.


## Isolated Quake 4 Core #399 passed; package runner startup remains blocked — 2026-12-29

The corrected Quake 4-only workflow [#399](https://github.com/Lacee5210/OAgin/actions/runs/52516427322) completed successfully. Its source gate ran 657 tests (655 passed, 2 skipped). The native openQ4 v0.15.0 / ARM64 build resolved RmlUi 6.3 to the immutable upstream commit `ba95ffe8bfb6370efb2cdcca927eaad4710c5413`, retained the six openQ4 dependency patches and packagefiles overlay, and passed the independent seven-library ELF64/AArch64, SONAME, dependency-closure, SDL_main and 16 KiB `PT_LOAD` checks. The provenance verifier confirmed the pinned upstream openQ4 commit, 22 reviewed Android source patches and 732 unchanged game-source files. The published Core archive is 769,049,305 bytes with SHA-256 `2de4f0d52c58dd2b86c03e3476e085ce8a6566221bae1fa70eb738a59a414b10`: [Core Release #399](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52516427322).

The package manifest now points only the Quake 4 entry to run `52516427322`; its other twelve independently verified Core run IDs are unchanged. The selector is `engine=package` (revision 189) and the artifact manifest is revision 59. This requests OAgin 0.5.118 / versionCode 126 as a package-only build: no native engine compiler is selected.

Package workflow #1308 (run `52522493721`) was assigned to the self-hosted `Ghostware-laptop` runner but remained `in_progress` without reporting any steps. The subsequent package run #1309 was cancelled by the retry; package-only run #1310 (run `52522847508`) is pending behind the stuck runner assignment. Isolated engine workflow #400 is also queued and its `engine=package` selector must expand only to the non-compiling package sentinel. **No new OAgin APK or stable v0.5.118 application Release is claimed until package run #1310 completes the thirteen-Core verification, Gradle assembly, APK hash/ELF/16 KiB checks and publication.**

A successful Core build is not physical-device acceptance. Android Surface geometry, Resolution Scale changes, image proportions, Balanced/MSAA behavior, renderer stability, menu touch and gameplay still require a matching v0.5.118 install and handset evidence.


## Package-only workflow #1310 regression-test correction — 2026-12-29

Package workflow [#1310](https://github.com/Lacee5210/OAgin/actions/runs/52522847508) successfully validated all thirteen independently verified ARM64 Core run IDs, including the updated Quake 4 Core #399 (run `52516427322`). It then stopped at the clean-source regression suite before Android SDK restoration or Gradle assembly. The only two failures were stale test literals: `tests/test_doom3bfg_packaging.py` and `tests/test_quake4_integration.py` still asserted Quake 4 run `52384125038` (an older Core), while the checked-in artifact manifest correctly selected `52516427322`.

Both tests now validate that the Quake 4 manifest run ID is positive and that the package request string contains that exact manifest ID. This retains the cross-check between the verified Core selection and the package request without freezing a transient GitHub Actions run ID in source tests. No application/runtime source, native libraries, engine build cache or verified Core was changed.

The artifact manifest is advanced to revision 60 with the same thirteen verified Core IDs and a new package request identifier. The engine selector remains `engine=package` at revision 190. The corresponding isolated-engine workflow may run its package-only sentinel handoff, but its `build-engine` job is explicitly skipped in this mode. The verified-package workflow is the only workflow that may assemble the APK; it must restore existing Releases and must not invoke native engine compilers.

The next acceptance gate is a clean 657-test source suite (two pre-existing skips are permitted), restoration and checksum verification of all thirteen Core Releases, Gradle ARM64 APK assembly, APK/native-library hash and 16 KiB ELF alignment verification, then upload of both the versioned APK and its SHA-256 sidecar. No new OAgin APK or stable `v0.5.118` Release is claimed until all gates and publication complete. Physical-device graphics, display-scale, touch and renderer stability checks remain separate and pending.


## Package-only workflow #1311 — Quake 4 native-aspect v2 contract mismatch — 2026-12-29

Package workflow [#1311](https://github.com/Lacee5210/OAgin/actions/runs/52524796556) passed the corrected full-source regression suite, Android SDK/NDK preparation and the Quake 4 Android host unit tests. It restored the preceding Core payloads and verified the Quake 4 #399 Release archive SHA-256 `2de4f0d52c58dd2b86c03e3476e085ce8a6566221bae1fa70eb738a59a414b10`, then stopped in `scripts/download_engine_release_artifact.py`: the restore validator still required `oagin-sdl3-validated-16-9-surface-v1`, while the already successful Quake 4 Core #399 manifest records `oagin-sdl3-native-aspect-surface-v2`.

This is a stale packaging-verifier contract, not a Core archive checksum or native build failure. The #399 builder invokes `tools/patch_quake4_sdl_surface_contract.py` after the `--native-aspect` viewport patch and records that patcher SHA-256 in the immutable Core manifest. The same patcher source is present at the exact #399 source commit and the current package source. Its v2 contract validates a landscape surface with valid bounded dimensions and exact agreement between the SurfaceHolder buffer, measured SurfaceView, viewport and render dimensions; it deliberately does not force a 16:9 ratio. The Java `SDLSurface.java` carries the `OAGIN_QUAKE4_SURFACE_CONTRACT_V2_NATIVE_ASPECT` marker.

The downloader and final ARM64 runtime-matrix verifier now require that exact v2 patch ID, verify the recorded patch hash against the checked-out patcher source, require the v2 marker in the restored SDL3 Java surface and reject the obsolete v1 marker. Regression coverage accepts the current v2 contract and rejects a legacy ID, a mismatched patcher hash and a Java source containing only the legacy marker. These changes preserve native-library SHA-256, Java-source SHA-256, asset inventory and ELF/alignment checks; they do not relax archive or runtime validation.

The retry remains package-only: all thirteen previously successful engine Core IDs, including Quake 4 #399, are reused. No native engine is rebuilt. APK assembly, final inventory/hash/16 KiB verification, publication and physical-device validation remain pending.


## OAgin 0.5.118 package-only APK — successful publication — 2026-12-29

Package workflow [#1312](https://github.com/Lacee5210/OAgin/actions/runs/52527020586) completed successfully from commit `71629666ececccad8f8e8ebb829606e880733079`. The complete Python regression suite passed: 658 tests, 2 skipped. The Quake 4 Android host JUnit suite, SDK/NDK preparation, Core Host SDK ABI v1 example and all package-verification stages also passed.

The package workflow validated all thirteen manifest-selected successful ARM64 Core runs and restored their published artifacts without rebuilding any engine. The full fourteen-engine native runtime matrix and exact SHA-256 inventories passed. Quake 4 Core #399 (`52516427322`) was restored with its published archive SHA-256 `2de4f0d52c58dd2b86c03e3476e085ce8a6566221bae1fa70eb738a59a414b10`; the native-aspect v2 surface contract ID, patcher SHA-256 and Java source marker were accepted. The package also passed the APK/native manifest verification and 16 KiB ELF PT_LOAD alignment checks.

Gradle assembled OAgin `0.5.118` (versionCode `126`). The stable GitHub Release [v0.5.118](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.118) is published (not draft or prerelease) with both assets: `OAgin-v0.5.118-Android-ARM64-debug.apk` (212,283,993 bytes) and its `.sha256` sidecar. The published APK SHA-256 is `cd5a650b9019661bcad1da6f0f3485ee47c88fc04464f04c0aae7e019dd3b99f`.

The package-only selector remained `engine=package`; isolated engine `Build` and `Publish` jobs were skipped. No engine was recompiled. CI packaging and ELF validation do not replace physical-device acceptance: Quake 4 display scaling/aspect, renderer stability, menu touch and gameplay input still require installation and testing on the target Android device.


## 2026-12-29 — Quake 4 16:9 gameplay viewport restored for OAgin 0.5.119

The newly supplied handset captures still show the 3D view as unusually wide/zoom-like, with strong perspective stretching while turning. The earlier recommendation to keep the full 2.21:1 handset drawable in the Quake 4 renderer is superseded. The camera projection uses the drawable aspect: at the recorded 2388×1080 dimensions the classic 90-degree 4:3 reference produces approximately 117.8 degrees horizontal FOV, versus approximately 106.3 degrees at 16:9. The 2.21:1 path increases the extreme peripheral field and makes edge perspective more noticeable.

The APK-owned SDL host is now returned to the existing shared centered 16:9 viewport by removing Quake 4's `--native-aspect` opt-in from the native builder and using the two-argument `OaginGameViewport(this, mLayout)` constructor in the checked-in Java overlay. On a 2388×1080 Activity, the expected SDL/GL drawable is 1920×1080, centered with 234-pixel side margins. The Android Activity remains immersive and full-size at 2388×1080; Android display resolution, fullscreen ownership, input coordinate normalization, the GLES backend, and Resolution Scale behavior are not changed. The 16:9 surface contract still demands exact buffer/View/measurement agreement and records the physical display dimensions separately.

OAgin is bumped to 0.5.119 / versionCode 127. The package request reuses the already published Quake 4 Core #399 and all twelve other verified Engine Cores: `engine=package` is required, and no engine compiler may run. CI must pass source regressions, restore and hash-verify all thirteen Core artifacts, assemble the APK, verify APK/native hashes and 16 KiB ELF alignment, and publish the versioned APK plus SHA-256 sidecar.

This source correction is not yet a claim of device acceptance. After installing 0.5.119, inspect `QUAKE4_SURFACE_GEOMETRY`: the display should remain 2388×1080 while the buffer, View, measured View and render viewport agree at 1920×1080. Then compare gameplay screenshots during a slow camera turn. If the distortion remains with the expected 16:9 geometry, the next investigation must trace projection/viewport transforms and texture sampling separately rather than reverting to a guessed FOV setting. The separate GLES renderer crash investigation remains independent.


## Package-only workflow #1324 — final stale version assertions corrected

Package workflow [#1324](https://github.com/Lacee5210/OAgin/actions/runs/52562351663) validated all thirteen existing ARM64 Core run IDs successfully. The clean-source regression suite then completed 658 tests with 2 skipped and 3 failures. All three failures were repository assertions that still expected the previously published OAgin 0.5.118 / versionCode 126 after the deliberate bump to 0.5.119 / versionCode 127:

- `tests/test_oagin_storage_lifecycle.py` — `test_release_matrix_marker_is_valid_for_isolated_engine_or_package_stage`.
- `tests/test_oagin_terminal_theme.py` — `test_current_app_version_retains_the_oagin_terminal_theme`.
- `tests/test_public_oagin_storage.py` — `test_app_release_version_is_incremented_for_the_feature`.

These were test-fixture version literals, not Quake 4 renderer, Java host, Core archive, hash or Android toolchain failures. The tests now expect versionCode 127 and versionName 0.5.119, matching `app/build.gradle`. No Core artifacts were restored and no APK assembly, Gradle build or Release publication began in #1324.

The artifact manifest is now revision 65 and continues to select the same thirteen verified Core runs, with Quake 4 #399 unchanged. The engine matrix remains `engine=package` at revision 195. Isolated workflow #407 confirmed its package-only handoff succeeded while its native Build and Release jobs were skipped. The intermediate #1329 retry was cancelled during runner-queue recovery. The authoritative package retry is #1330 (run `52564526700`), which completed successfully and published OAgin 0.5.119; the detailed successful result is recorded below.


## OAgin 0.5.119 — centered 16:9 viewport host fix packaged and published

Package workflow [#1330](https://github.com/Lacee5210/OAgin/actions/runs/52564526700) completed successfully from commit `29c1b298cdb6646c5e6c18fbc8dbd2cb8906ff00`.

The clean-source regression suite passed **658 tests with 2 skipped**. The Quake 4 Android host unit tests and Android SDK/NDK setup passed. All thirteen manifest-selected Engine Core releases were restored, including Quake 4 Core #399 (run `52516427322`); the fourteen-runtime ARM64 matrix, native-library SHA-256 inventories, shared C++ runtime checks, Core Host SDK ABI v1 example and final APK/ELF checks all passed. The APK's native libraries meet the **16 KiB ELF load-alignment** requirement. The package selector remained `engine=package`; the isolated workflow's native Build and Release jobs were skipped. **No engine Core was recompiled.**

The stable GitHub Release [OAgin 0.5.119](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.119) is published (not draft or prerelease). Assets:

- `OAgin-v0.5.119-Android-ARM64-debug.apk` — 212,283,961 bytes.
- `OAgin-v0.5.119-Android-ARM64-debug.apk.sha256` — 105 bytes.

APK SHA-256: `db9eac6ffceab4e8dfd3887eeb4d96c0056e480a444d3056ba37568e738e995e`.

The APK-owned Quake 4 SDL host and builder now both select the existing centered 16:9 viewport. For the previously recorded 2388×1080 display, the required accepted geometry is a 1920×1080 buffer, SurfaceView, measured View and render viewport, with 234-pixel side margins; Android's Activity and physical display remain at 2388×1080. The source geometry regression verifies 2388×1080 to 1920×1080 containment. The user subsequently installed OAgin 0.5.119 on the target Android device and confirmed that Quake 4 now works fully as expected. The previously reported zoom-like/wide gameplay presentation and texture distortion while turning are confirmed resolved. This user confirmation supersedes the earlier pending-device-acceptance note.


## Quake 4 physical-device acceptance — user-confirmed — 2026-12-29

After installing the published OAgin **0.5.119** APK (versionCode **127**), the user confirmed that Quake 4 now operates fully as expected on the target Android device. The previously reported symptoms are considered resolved:

- Gameplay no longer has the reported zoom-like / excessively wide presentation.
- Texture/perspective distortion previously noticed while turning the character is no longer present.
- The centered 16:9 Android gameplay viewport correction is accepted by the user.

This is a user-confirmed physical-device acceptance result, not an inference from CI. The corresponding CI evidence remains workflow [#1330](https://github.com/Lacee5210/OAgin/actions/runs/52564526700), which passed the 658-test source suite (2 skipped), Quake 4 Android host tests, all thirteen verified Core restores, the fourteen-runtime ARM64 matrix, native SHA-256 inventories, Gradle APK assembly and 16 KiB ELF verification. The stable APK is [OAgin 0.5.119](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.119), SHA-256 `db9eac6ffceab4e8dfd3887eeb4d96c0056e480a444d3056ba37568e738e995e`.

No native Core was rebuilt for this viewport correction; Quake 4 Core #399 and the other twelve verified Engine Cores were reused. The earlier renderer-crash/Ghidra investigation remains a separate diagnostic history and is not being reclassified by this gameplay-graphics acceptance statement.
