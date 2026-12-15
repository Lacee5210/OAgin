# DOOM 3 BFG Edition — OAgin Android ARM64 validation record

## Scope and current state

This record tracks the standalone RBDoom3BFG 1.4.0 runtime. It is separate from :dhewm3-runtime (original DOOM 3 / Resurrection of Evil) and from the Quake 4 / openQ4 runtime.

**Status (2026-12-15):** the BFG native ARM64 engine build and immutable Release publication passed in isolated run #130. OAgin 0.5.54 package workflow #528 now passes the concrete adapter/host/data verifier, Gradle `Doom3BfgLaunchPlanTest`, 13/13 ARM64 runtime/native hash matrix, final DEX/AndroidManifest checks and 16 KB APK checks. The commercial-data manifest polarity bug found in the user's 0.5.53 screenshot is fixed: `commercialGameDataBundled=false` permits user-owned data imports; true or missing still blocks. The 0.5.54 APK is published as a non-latest prerelease. Real-device import, Activity startup and gameplay are still untested, so BFG is not yet declared playable.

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

### 2026-12-15 0.5.55 device test — remaining unsafe-component rejection

- On the user's HONOR CRT-NX1, OAgin 0.5.55 staged the complete BFG selection successfully: 394 files / 8,107,693,409 bytes. The Activity hand-off was not reached; the app-side .resources inspector rejected a path with the generic message "BFG resource path contains an unsafe component."
- The pinned RBDoom3BFG reader at commit 413a7b318078286ce5c4f2c4c1923491586999c1 stores resource names as keys after only backslash-to-slash conversion and lowercasing. It preserves . path components and repeated separators. Its filesystem OpenFileReadFlags separately rejects .. and ::.
- Updated the OAgin inspector to accept . and repeated separators without canonicalizing the key, while continuing to reject .. and :: markers. On an error, the message now includes the resource container filename, record index, offending component and original normalized path.
- Added JVM regression tests for ./maps/..., repeated separators, and continued rejection of parent traversal and ::. No native engine needs rebuilding; only the Java host/app APK needs a new package.
- Target the next device candidate at versionCode 64 / versionName 0.5.56. The 0.5.55 device result remains a failed BFG launch; this source change is not yet a tested fix until the new APK is installed and the user's same base/ dataset launches.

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
- [x] Register the concrete Doom3BfgRuntimeAdapter and keep isRuntimeBundled() fail-closed until package-stage host/native attestation passes.
- [x] Add full base/ profile staging with source-filesystem collision/path checks, bounded per-file and total size limits, .resources validation and rollback; accept duplicate keys inside valid engine resource tables.
- [x] Add Game Library/profile launch routing, private save/config/log directories, offline-only launch arguments and explicit rejection of external mods.
- [x] Add JVM launch-plan tests and a package-stage verifier for Activity/JNI callbacks, isolated process, touch bridge, full-base importer, native hash inventory and host-source provenance.
- [ ] Pass the new 0.5.53 package-only CI run against the current branch head; only then should the package verifier mark the host/data source flags true in the built manifest.
- [ ] Install that exact APK and validate the user's complete owned base/ data, launch, GLES3 renderer, sound, touch input, keyboard, pause/resume, title/menu, campaign and save/load on a physical ARM64 device. Keep androidDeviceSmokeTested=false until recorded.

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



### 2026-12-15 catalogue visibility correction

- The combined package run [#455 / 49481364713](https://github.com/Lacee5210/OAgin/actions/runs/49481364713) passed the final BFG DEX host check: the OAgin-namespaced Activity/JNI/SDL host classes are present and stale Q3E DEX classes are absent. It also restored and verified the previously published BFG ARM64 native Release #130; it did not compile BFG again.
- BFG still has not passed the complete retail-data staging contract or real target-device launch test. The app manifest correctly remains androidLaunchHostIntegrated=false / androidDeviceSmokeTested=false.
- OAgin now registers doom3bfg as a catalogue-only EngineDescriptor and recognizes base/_common.resources. This makes a candidate installation visible in Game Library and diagnostics while keeping isRuntimeBundled() false and withholding the Play action. It is not a playable-engine enablement.
- Regression coverage now checks both candidate detection and the non-playable runtime gate. The standalone resource-format parser and complete base/ staging requirements remain separate launch gates.


### 2026-12-15 combined OAgin 0.5.52 package verification

- Package-only run [#460 / 49518021504](https://github.com/Lacee5210/OAgin/actions/runs/49518021504) restored the previously published BFG #130 and Quake 4 #120 artifacts; neither native builder was rerun.
- The merged APK verifier passed the OAgin BFG Activity/JNI/SDL class inventory check and rejected stale upstream Q3E DEX classes. The same final APK contains 57 declared ARM64 libraries and passed the native manifest/checksum inventory and 16 KB APK verification stage.
- Published test candidate: [oagin-apk-rc-0.5.52-49518021504](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.52-49518021504).
- These results prove packaging and static class/native integrity only. Complete `base/` retail-data validation and a physical Android device launch/gameplay test remain open; BFG is intentionally a Game Library catalogue-only entry without a Play action.

### 2026-12-15 OAgin 0.5.53 launch/import implementation

The 0.5.52 catalogue prerelease intentionally did not expose a playable BFG entry. The current branch adds the concrete adapter and this profile flow:

1. Game Library detects the base/_common.resources marker regardless of the parent installation folder name.
2. OAgin resolves the source base/ root and stages every regular file beneath it into the private game-incoming-next/base/ tree. It rejects missing SAF/file URIs, ambiguous duplicate or case-colliding source filesystem paths, traversal, unreadable entries and excessive file/total counts.
3. The app-side Doom3BfgResourceInspector validates every .resources header and directory table using the pinned RBDoom3BFG 1.4.0 format. It does not unpack or modify commercial game content. Duplicate or case-only-colliding records inside a .resources file are accepted, matching the pinned C++ parser: idResourceContainer::Init normalizes names to lowercase and adds every record to the hash index (the old duplicate rejection block is commented out); lookups return the first matching entry. OAgin still validates UTF-8, absolute/traversal/control-character paths, table bounds, payload ranges and the non-overlap rule.
4. Only after the complete staged base directory passes validation is it promoted to game-incoming/. The prior successful import is moved to game-incoming-previous/ and restored if promotion fails. A later import also recovers an interrupted rename transaction before removing any stale backup. Saves and writable user data remain separately under user-data/.
5. Doom3BfgLaunchPlan validates the staged primary resource and path confinement, then the adapter starts the OAgin-owned Activity in the isolated :doom3bfg process. External mods and multiplayer remain disabled.

The package-only workflow adds scripts/verify_doom3bfg_android_host.py after the existing ARM64 artifact restoration/hash attestation. It verifies the OAgin Activity/JNI/callback and touch-control source contract, then writes host-source hashes and package integration flags to the BFG manifest. scripts/verify_oagin_arm64_apk.py verifies that the final APK contains the matching host manifest and that the native libraries are extracted and hash-identical. This is static/package verification, not a game boot. The 0.5.53 CI run is still pending; the 0.5.52 APK must not be used as evidence for this new launch path.

Native build isolation is unchanged: the workflow restores BFG #130 and Quake 4 #120 and must not run either native compiler.

### 2026-12-15 0.5.53 device feedback and 0.5.54 gate correction

The installed OAgin 0.5.53 screenshot showed `DATA FOUND` for the BFG primary `base/_common.resources`, but the runtime detail displayed `Commercial DOOM 3 BFG game data must not be bundled.` The underlying manifest correctly records `commercialGameDataBundled=false`; the Java status check had the boolean polarity inverted. Version 0.5.54 changes the rule so `false` is accepted, while `true` or a missing key fails closed. The retail data remains user-supplied and private; the APK continues to include no commercial game data. JVM tests cover all three manifest cases.

The screenshot also confirms the source `base/` tree visibly contains the primary/ordered resources, localized sound resource archives and nested `maps/`, `sound/`, `strings/`, `video/` directories. The full-base importer is designed to copy all of them and validate every `.resources` container without unpacking or modifying retail data. Re-test this import only with the corrected 0.5.54 APK.

### 2026-12-15 OAgin 0.5.54 package and regression results

- Python regression workflow #600 / 49546451210 passed 383 tests, with 2 optional OpenJK uploaded-archive tests skipped.
- Package workflow [#528 / 49546451131](https://github.com/Lacee5210/OAgin/actions/runs/49546451131) passed all steps. The BFG host/data verifier succeeded; `Doom3BfgLaunchPlanTest` ran in Gradle; the merged APK contains the OAgin BFG Activity/JNI/SDL host; 57 ARM64 libraries and their hashes passed; final APK DEX and 16 KB alignment passed.
- Release: [OAgin 0.5.54 BFG and GZDoom class-loading fixes](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.54-49546451131). APK SHA-256: `5f5e75bd803794be9de082fe97769e79cbbd7be42c64b4820460c45c193e1a32`.
- Package restored the existing BFG #130 and Quake 4 #120 native artefacts. No engine-native compilation was run.
- A successful package still does not equal a real game boot. Validate private import of the user's complete `base/`, Activity start, GLES3, audio, touch/keyboard, suspend/resume, title/menu, campaign and save/load on the actual device. Do not set `androidDeviceSmokeTested=true` until the test is recorded.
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
- [x] Add synthetic metadata-only test coverage for endian layout, corrupt/truncated headers and tables, path traversal, duplicate paths, invalid payload ranges and symlink input.
- [ ] Re-run the 13 resource-parser regression cases on the current combined branch and record the successful test run.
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
