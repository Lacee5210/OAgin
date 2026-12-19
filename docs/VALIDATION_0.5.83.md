# OAgin 0.5.83 validation — startup cache and loading screens

Date: 2026-12-19

## Scope

This version changes the app-side staging, launch-plan validation and Java Activity UI for Quake 4 and DOOM 3 BFG. It does not change pinned upstream native source or rebuild any ARM64 engine.

## Source contracts added

- Per-profile game-data manifests are keyed by engine, source URI, normalized relative path, source size and source modification time.
- Unknown/unsupported SAF metadata disables reuse for that source instead of risking a stale cache.
- Cache refresh is staged in a temporary directory, committed by directory renames and rolled back on failure. The active cache is not deleted before a new copy is complete.
- Reuse checks the private file inventory, size/mtime, canonical path containment and symlink rejection.
- Only BFG's generated base/stdout.txt and base/stderr.txt are allowed as files added after initial staging.
- Quake 4 PK4 central-directory validation and BFG _common.resources validation are versioned and reusable only while the private inventory remains current.
- Quake 4 and BFG launch methods share a single preparation guard and present progress until Activity handoff.
- The BFG overlay is created before Core loading and is removed only after the first native Q3E game-state callback or a startup failure.
- The Quake 4 overlay is attached after SDL's content view is ready and is removed after the first native window-title callback.
- engine=package remains selected. The package workflow must restore the twelve pinned Core artefacts; it must not invoke Quake 4, BFG or other native build scripts.

## Automated validation

The new Python source-contract tests are in tests/test_game_data_startup_cache.py; Quake 4 and BFG-specific launch/splash contracts are added to their existing integration test modules. The complete package workflow must still pass the full Python regression suite, Android Java/Gradle compilation, native Core manifest/hash/ELF matrix, APK verification and 16 KB alignment checks.

Python/JVM validation: passed on commit f288bc6dd472c1dc2f1b485ccee684381d274ccd (workflow #50542611864). The complete Python regression suite, Android app JVM unit tests (173 tests), Java/Kotlin compilation and shell syntax checks all passed. Combined APK package: pending in package workflow #50542607813; at the last status check, artifact restoration was still in progress. No final APK checksum or physical-device result is claimed yet.

## Physical-device acceptance — pending

1. Launch Quake 4 once from a selected profile; record first-copy time and confirm the progress screen reports the current file.
2. Exit Quake 4 and launch the same profile again. Confirm the log reports GAME_DATA_CACHE_HIT and QUAKE4_PK4_VALIDATION_CACHE_HIT, with no full retail-data recopy or complete PK4 revalidation.
3. Launch DOOM 3 BFG once; record first-copy and _common.resources validation time.
4. Launch the same BFG profile again. Confirm GAME_DATA_CACHE_HIT and BFG_RESOURCE_VALIDATION_CACHE_HIT, and confirm the full-screen overlay remains visible until native game-state initialization.
5. Change/replace one source file and repeat. Confirm the cache is invalidated and refreshed transactionally.
6. Deny a SAF provider's modification-time metadata or test a provider that omits it. Confirm the app safely restages rather than claiming a cache hit.
7. Verify renderer output, title/menu, audio, touch/controller input, pause/resume and process-exit diagnostics for both engines.

CI success is not a substitute for these physical-device checks. No target-device startup-time reduction is claimed until these tests are performed and measured.

## Additional integrity-cache contracts

- Quake 4 overlay first use hashes all manifest-declared files and writes a Core-version/archive/manifest-bound verification record under the app cache directory. Later uses compare each canonical path, size and modification time before skipping the large file hashes.
- Quake 4 and BFG launcher-side native-library readiness checks use the shared NativeArtifactHashCache. The BFG isolated Core loader has a separate cache record for its own process.
- Cache loss, corruption, file metadata changes or Core/provenance changes must cause full SHA-256 verification. Cache storage errors must not allow an unverified library or overlay to load; the code falls back to the full check.

## 2026-12-19 — OAgin 0.5.83 Java compilation correction

The first PR validation run completed the full Python regression suite successfully. The Android Java compilation then identified a checked JSONException from JSONObject.toString(int) in the persistent cache manifest writer. Both cache-manifest serialization sites now use JSONObject.toString(), which does not declare that checked exception. A source regression assertion prevents the checked-exception variant from being reintroduced.

The failed compile was app-side Java only. No engine builder was invoked; the package-only matrix remains selected. The corrected PR revision is being revalidated by a fresh Python/JVM/Gradle/package run. No APK or device test is claimed from the failed attempt.

## 2026-12-19 — FTEQW Quake Enhanced manifest unit-test expectation

The next JVM test run compiled the app successfully and completed 173 unit tests with one failure in FteqwLaunchPlanTest. The Quake Enhanced test incorrectly searched for the two literal characters backslash+n, while the manifest builder correctly writes a newline character. The assertion now matches the newline contract already used by the base Quake test. This is a test-only correction: no FTEQW production source, Core artifact or native engine builder is changed.

## 2026-12-19 — Quake 4 SDL Java source overwritten during Core restore

The first package-only workflow restored the twelve native Core artefacts and passed the thirteen-engine ELF/SHA-256 matrix, but Gradle stopped at :quake4-runtime:compileDebugJavaWithJavac. The Quake 4 Core archive contains a historical copy of SDLActivity.java; the package restore tool copied it over the current checked-out SDL bridge, removing the two app-side callbacks used by the Quake 4 startup overlay.

The package workflow now saves the checked-out quake4-runtime/src/main/java/com/oagin/quake4/sdl directory before Core restoration and copies it back after all engine archives are restored. It then verifies that SDLActivity.java contains onSdlContentReady and onNativeActivityTitleChanged before the thirteen-engine matrix and Gradle packaging continue. This changes only package orchestration and regression tests; no Quake 4 native engine/Core is rebuilt or modified.

The failed package run was #50542607813. The full Python regression and JVM/Java compilation workflow previously passed; package build/verification must be rerun after this correction. No APK or device test is claimed from the failed run.


## 2026-12-20 — Quake 4 app bridge and Core provenance hashes separated

Package workflow #50544701042 restored all twelve prebuilt ARM64 engine artifacts and successfully unified the common C++ runtime. The BFG native bundle passed its ELF/dependency/16 KB checks; the complete matrix stopped at Quake 4 because the restored, current OAgin SDL3 Java bridge intentionally differed from the historical Java source hash embedded in the independently published Quake 4 Core archive.

The package path now records two distinct source identities in its temporary build workspace: the Core's original `sdlJavaSourceSha256` remains unchanged, while `oaginPackageSdlJavaSourceSha256` and `oaginPackageSdlJavaSourceCommit` attest the exact checked-out Java bridge that is compiled into this APK. The runtime matrix validates the package bridge against that second hash and still requires the original Core hash to be present and valid. This package-only attestation does not modify the published Core archive or any native library.

The fix is covered by helper and workflow regression tests. The build marker remains `engine=package`; the next package run must restore the same previously verified engine artifacts and must not invoke any native engine builder. APK output and target-device checks remain pending.
