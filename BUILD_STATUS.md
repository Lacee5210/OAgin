# OAgin 0.5.57 — DOOM 3 BFG isolated-process launch diagnostics (package pending)

> **Target app version:** versionCode 65 / versionName 0.5.57. The 0.5.56 device log proves the full BFG data import and Activity hand-off, but not a successful BFG process/JNI/native-thread start.

## 2026-12-15 — 0.5.57 package compile failure and source-scope correction

- Package workflow [#551 / run 49636743803](https://github.com/Lacee5210/OAgin/actions/runs/49636743803) successfully restored all twelve immutable engine bundles, passed the 13-engine ARM64 inventory and SHA-256 checks, and passed the DOOM 3 BFG Android host/game-data attestation.
- APK assembly then stopped at `:doom3bfg-runtime:compileDebugJavaWithJavac`: `Doom3BfgActivity.java:202: cannot find symbol: variable base`. The new diagnostic statement was inside `startNativeEngine()`, but `base` was only a local variable in the separate Activity setup method. This was an app-side Java source error; no native engine compilation failed.
- Corrected the diagnostic path to resolve `new File(gameRoot, "base")` from the Activity's retained `gameRoot` field. Added a Python regression test that isolates `startNativeEngine()`, requires the valid path expression and rejects the out-of-scope `base.getAbsolutePath()` expression.
- No BFG, GZDoom, Quake 4 or other native builder is selected. The next package-only workflow reuses the already validated 12 immutable engine artifacts.
- **Current status:** source correction committed; fresh Python regression and APK package workflow are required. The 0.5.57 APK and physical-device BFG test remain pending.

---

## 2026-12-15 — BFG process-level diagnostics and native-thread guard

- Reviewed the supplied `oagin.log`: all 394 source files (8,107,693,409 bytes) were staged and validated, and `ENGINE_ACTIVITY_HANDOFF` was recorded. No subsequent BFG-process event was present because the isolated `:doom3bfg` process did not use the main app's `OAginLogger`.
- Added `Doom3BfgDiagnostics` to the BFG runtime. It writes PID-tagged Activity, JNI callback registration, data-root, surface, extracted native-library, native initialization, thread-start, lifecycle and failure events to the shared `OAgin/Logs/oagin.log`, with the app-private log path as fallback. It records uncaught Java exceptions; native signal crashes still require Android logcat.
- Added an explicit non-zero native-thread-handle check after `Q3EJNI.StartThread()` instead of marking the engine started unconditionally.
- Extended the package host verifier's source hash to cover `Doom3BfgDiagnostics.java`; extended the APK DEX verifier to require the diagnostics class; added Python regression coverage for the event sequence, log paths and thread-handle guard.
- Bumped the app to 0.5.57 / versionCode 65. GZDoom source and binaries are untouched. This is Java/packaging-only: restore immutable BFG ARM64 #130 and the other already-successful engine artifacts; do not invoke any per-engine native builder.
- **Current status:** package-only CI must pass before publishing the 0.5.57 candidate. Device-level root cause remains unconfirmed until the new BFG launch log contains either `BFG_NATIVE_THREAD_STARTED` or a specific failure event. Keep `androidDeviceSmokeTested=false`.

---

# Previous OAgin 0.5.56 — BFG resource-path compatibility correction (APK build pending)

> **Target app version:** versionCode 64 / versionName 0.5.56. OAgin 0.5.55-debug still fails BFG launch on the target device and is not considered fixed.

## 2026-12-15 — Outlast / Whistleblower ARM64 source preparation

- Created a separate branch `integrate/outlast-arm64-runtime`; the in-progress OAgin 0.5.56 package run and the GZDoom/BFG/Quake 4 native artefact manifest were not changed.
- Selected `zwaetschge/outlast-android` v0.1.3, pinned to commit `92f2795cac9b265b83dd58441b2623380ec7436d`. This is a clean-room Android ARM64 compatibility runtime for the user's Linux x86-64 Outlast executable, using Cranelift lazy JIT and an OpenGL 3.2-to-GLES 3.2 bridge; it is not an open-source replacement for the proprietary Unreal Engine 3 engine source.
- Added a dedicated Gradle module `:outlast-runtime`, source lock and fail-closed runtime manifest. The manifest currently has `sourceTreeImported=false`, `nativeBuildCompleted=false`, empty native hashes and all launch/device readiness flags false. The module contains no Activity/JNI host and no native libraries yet.
- Added `outlast` and `outlast-whistleblower` Game Library metadata. `EngineRegistry` deliberately uses a metadata-only `EngineDescriptor`; both IDs remain non-launchable until the upstream source/licensing, JNI host, data importer and isolated ARM64 build are complete.
- Upstream source-code license review is cleared for the pinned repository code: its `LICENSE` explicitly grants MIT rights. The final Mewgenics paragraph clarifies that Mewgenics code/data are not in the repository and are excluded; GitHub `NOASSERTION` is only automated metadata. Preserve the full MIT notice. Audit each third-party Cargo dependency separately. No upstream source files have yet been copied into OAgin.
- The upstream pinned tree references but does not contain `third_party/SDL2-2.32.10-src`. Pinned the official SDL 2.32.10 source archive separately: 7,630,262 bytes, SHA-256 `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`; SDL's zlib `LICENSE.txt` notice must be retained.
- Upstream build target is `arm64-v8a`, Android API 29, NDK `27.3.13750724`, Rust target `aarch64-linux-android`, Cranelift 0.138. Expected native outputs are `libmain.so` and `libSDL2.so`. Both must pass AArch64 dependency and 16 KB ELF checks; the upstream CMake file's explicit 16 KB link option for `libmain.so` must also be applied/verified for SDL2.
- Whistleblower is a separate Linux DLC depot 238325 that adds `OLGame/CookedLinuxDLC/`; Steam states the DLC requires the Outlast base game. It uses the same candidate runtime, not a second native engine. The DLC marker in Game Library is detection-only; complete DLC tree import and in-game campaign activation remain unverified.
- No Outlast native build has been started. `.oagin-build-engine-matrix` remains `engine=gzdoom`, revision 25. Existing GZDoom, DOOM 3 BFG, Quake 4 and other engine Release IDs remain untouched.
- Added `tests/test_outlast_runtime_preparation.py` to check the source pin, license gate, SDL dependency digest, game profile separation and fail-closed state. CI result is pending.
- Implementation gates: clarify upstream license; import pinned Outlast + SDL sources; relocate `org.libsdl.app` and upstream `ch.plum.outlast` JNI references to OAgin namespaces; implement transactional base/DLC data import and per-profile user paths; implement and verify an isolated `outlast` builder; publish its own immutable engine Release; then package it with unchanged existing runtimes and test base Outlast followed by Whistleblower on the target device.

---

## 2026-12-15 — 0.5.55 device log: BFG resource path validator correction

- Reviewed the user's new screenshot and full `oagin.log`. On HONOR CRT-NX1 with OAgin 0.5.55-debug, the BFG import stages all 394 files (8,107,693,409 bytes), then `Doom3BfgResourceInspector` rejects a `.resources` key with the generic `BFG resource path contains an unsafe component.` message. The Android Activity hand-off is not reached. The older duplicate/case-collision blocker is no longer the failing check.
- The error is emitted by the `.resources` table path normalizer, not by source-file staging. The current log does not include the offending path because the exception message omits the resource filename and record index.
- Reviewed the pinned RBDoom3BFG reader at `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1`. `idResourceContainer::Init` only converts backslashes to slashes and lowercases resource keys; it preserves `.` components and repeated separators. The engine's `OpenFileReadFlags` rejects `..` and `::` markers.
- Updated OAgin to accept `.` and repeated separators without canonicalizing or rewriting the hash key. It continues to reject `..`, `::`, absolute/drive paths, control characters, invalid UTF-8, symlinks, malformed table bounds and payload ranges. It now includes `.resources` filename, table record index, offending component and normalized path in validation errors.
- Added JVM regression coverage for `./maps/...`, repeated separators, parent traversal and `::`; extended the Python packaging regression to assert the fail-closed guards.
- Bumped the next APK to versionCode 64 / versionName 0.5.56. This is Java/app-side validation only: do not rebuild GZDoom, DOOM 3 BFG, Quake 4 or any other engine.
- The next package workflow must restore the unchanged 12 engine Release IDs, verify the 13-engine ARM64 matrix, run `Doom3BfgLaunchPlanTest`, assemble the APK and pass the final native/DEX/16 KB checks. Device smoke-test remains false until the same 394-file import reaches the game menu on the HONOR device.

---


## 2026-12-15 — GZDoom ARM64 rebuild #133 succeeded

- The earlier isolated GZDoom runs #131 / `49555971523` and #132 / `49557088639` stopped at the pre-build regression gate. Their NDK setup and native compilation were skipped; these were not compiler failures.
- Fixed the combined APK verifier fixture to model `libGZDM.so` and its relocated JNI payload; restored shared SDL prefix relocation for both the ordinary `org_libsdl_app` macro and the OpenTouch `org_libsdl_app2012` variant; updated stale 0.5.54/versionCode 62 expectations to 0.5.55/versionCode 63.
- Python regression #648 / `49559736812` passed (387 tests, 2 optional OpenJK archive tests skipped). PR regression #649 / `49559754076` also passed. The later GZDoom build's own pre-build test step passed as well.
- **Isolated GZDoom ARM64 build #133 / `49559926803` — SUCCESS.** Only `Build gzdoom (ARM64)` was selected and compiled. BFG, Quake 4 and all other native engines were not rebuilt.
- Upstream SDL source relocation passed for both the audit copy and the actual NDK source tree. The generated GZDoom `libGZDM.so` has the relocated `com/oagin/gzdoom/sdl2012/SDLActivity` registration and `Java_com_oagin_gzdoom_sdl2012_` JNI symbol prefix. The stale SDL lookup check passed.
- Native checks passed: ARM64 ELF64/AArch64, dependency closure, engine-specific `libGZDM.so` SONAME, GNU_RELRO 16 KB boundary and all PT_LOAD 16 KB alignment.
- Immutable engine Release: [oagin-engine-gzdoom-49559926803](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-gzdoom-49559926803). Uploaded bundle: `OAgin-ARM64-gzdoom-49559926803.tar.gz`, 8,271,129 bytes, SHA-256 `cd3784e4e57f6c7fa197ec85074285ed88f54b5e72feed82b8b915e4506ac24c`; the `.sha256` sidecar is also published.
- Updated `.oagin-engine-artifact-runs.json` to GZDoom run `49559926803`, revision 31. Existing BFG run `49367346653` and Quake 4 run `49219816681` are unchanged; all other engine run IDs are unchanged.
- Enabled the package workflow on this branch. Package run [#543 / `49564875640`](https://github.com/Lacee5210/OAgin/actions/runs/49564875640) validated all **12/12** independently built engine job IDs, including GZDoom #133, BFG #130 and Quake 4 #120. Its `select-artifacts` job succeeded.
- **Current package status:** `Assemble and verify combined ARM64 APK` job `152614740155` is queued for the self-hosted runner. No 0.5.55 APK has been assembled or published yet. Do not mark the app release complete until the combined APK, final package verifier and 16 KB ZIP alignment check all pass.
- **Device status:** install and test the eventual 0.5.55 APK on the target phone. The existing 0.5.54 screenshots remain the last device evidence; GZDoom native/ELF and combined-package checks do not prove gameplay. Keep device-smoke attestations false until BFG import/launch and GZDoom launch are confirmed on-device.


---

## 2026-12-15 — BFG resource-table compatibility and GZDoom SDL JNI correction

### DOOM 3 BFG resource-table parser

- The device reported `Duplicate or case-colliding BFG resource path: newfonts/microgrammadbolext/48.dat`.
- Reviewed the pinned RBDoom3BFG 1.4.0 resource reader at `glKarin/com.n0n3m4.diii4a` commit `413a7b318078286ce5c4f2c4c1923491586999c1`. Its `idResourceContainer::Init` lowercases every table key and inserts every record into the hash index; the old duplicate-key rejection block is commented out. Lookup resolves the first matching entry. Duplicate and case-only-colliding records inside a valid `.resources` table are therefore accepted by the engine.
- Removed only the app-side duplicate-table-key rejection. Retained UTF-8 validation, absolute/traversal/control-character rejection, table and count bounds, payload range checks, payload-before-table enforcement, symlink checks and staging size/file-count limits.
- Added JVM regression tests for exact duplicate keys, case-only collisions and continued rejection of unsafe traversal paths. Source-filesystem collisions during import remain rejected separately; the change applies to records inside the binary `.resources` table.

### GZDoom SDL Activity lookup

- The device reported `Didn't find class "org.libsdl.app2012.SDLActivity"`.
- Root cause: the existing import process relocated SDL package references in the OAgin audit copy at `gzdoom-runtime/src/main/jni`, but `build_gzdoom_native.sh` actually compiles the upstream tree at `third_party/GZDoom-Android-2026/doom/src/main/jni`. The resulting `libGZDM.so` could therefore retain the old JNI class lookup even while DEX correctly contained the relocated Java Activity.
- Extended `tools/relocate_sdl_java_package.py` with additional native source roots, and changed `scripts/import_gzdoom_runtime.sh` to rewrite both the audit copy and the exact upstream NDK compiler tree. The importer now fails closed unless upstream `SDL_android.c` registers `com/oagin/gzdoom/sdl2012/SDLActivity`, rewrites the `SDL_JAVA_PREFIX` macro with its `app2012` suffix, and no longer contains the legacy registration or underscored JNI prefix.
- Added native ELF verification in `scripts/verify_gzdoom_runtime.sh` and final APK verification in `scripts/verify_oagin_arm64_apk.py`. Both require the relocated SDL Activity registration and `Java_com_oagin_gzdoom_sdl2012_` method-symbol prefix in the actual `libGZDM.so`, while rejecting stale dotted/slash class names and old underscored JNI symbols. This supplements (does not replace) the existing DEX direct-superclass and raw-string checks.
- Added `tests/test_gzdoom_sdl_namespace.py` to test rewriting of both native source roots and acceptance/rejection by the final native verifier.

### Isolated build and packaging order

- `.oagin-build-engine-matrix` now selects **only** `gzdoom` (revision 24). The per-engine workflow push filter includes this development branch.
- The combined package workflow push filter is temporarily disabled for this branch so an APK cannot be assembled with the old GZDoom native artifact before the new isolated build succeeds.
- Next gate: run the per-engine workflow with the `gzdoom` selection, verify its native ELF/JNI and 16 KB checks, then update only the `gzdoom` entry in `.oagin-engine-artifact-runs.json`. Keep the existing DOOM 3 BFG run #130 / `49367346653`, Quake 4 run #120 / `49219816681` and all other successful engine artifacts unchanged. Then re-enable the package workflow and package from the existing immutable artifacts; do not rebuild BFG, Quake 4 or any other engine.
- **CI status:** no new GZDoom workflow run or APK package run has yet been confirmed for these commits. The source regression tests have been added but their CI result is pending.
- **Device status:** install and test the newly packaged APK on the target phone. The existing 0.5.54 device screenshots remain evidence that the old candidate fails; DEX/ELF/package checks alone do not prove gameplay. Keep the runtime device-smoke-test flag false until launch is verified.

---

# OAgin 0.5.54 — BFG readiness and GZDoom class-loading fixes (development)\n\n> **Version:** versionCode 62 / versionName 0.5.54.  \n> **Branch:** `fix/game-library-bfg-nfsmw-catalog`; PR #14 remains draft.  \n> **Release state:** OAgin 0.5.54 BFG/GZDoom test APK successfully built and published as a non-latest prerelease by package workflow #528 / 49546451131. Python and package regression gates passed. Physical-device launch/gameplay testing remains pending.\n\n## Device feedback from OAgin 0.5.53\n\n- BFG is detected (`base/_common.resources`), but its diagnostic says: `Commercial DOOM 3 BFG game data must not be bundled.` Inspection found an inverted condition in `Doom3BfgRuntimeStatus`: a correct `commercialGameDataBundled=false` manifest value was treated as a blocker. OAgin 0.5.54 now blocks only when the flag is true or missing. JVM tests cover false / true / missing.\n- The phone still reports `Didn't find class org.libsdl.app2012.SDLActivity` when starting GZDoom, even though 0.5.53 package #508 passed the DEX direct-superclass check. The previous verifier only examined DEX type descriptors. OAgin 0.5.54 also scans raw DEX strings for dotted/slash legacy names and checks the final APK AndroidManifest with `aapt dump xmltree` for stale Activity declarations.\n- User screenshots show a BFG `base/` directory containing `_common.resources`, `_ordered.resources`, language-specific `_sound_pc*.resources` files and the `maps/`, `sound/`, `strings/`, `video/` directories. The app already detects the primary signature. Complete import and on-device launch still need to be retested after the corrected runtime gate is installed.\n\n## 0.5.54 change set\n\n- Fix the BFG retail-data flag polarity without bundling or changing user game content.\n- Add JVM and Python regression tests proving false allows user-owned game data, while true/missing metadata blocks.\n- Scan raw DEX bytes for reflective `org.libsdl.app2012` references, not just descriptors and superclass links.\n- Verify the actual APK AndroidManifest declares `com.msa.freedoom.Game` and does not declare the old SDLActivity.\n- Keep BFG full-base import, resource validation and rollback unchanged.\n- Keep all native engine build steps out of this package-only correction. Restore the existing BFG #130 and Quake 4 #120 artefacts and the remaining verified ARM64 runtime artefacts.\n\n## 0.5.54 CI and Release results

- **Python regression #600 / 49546451210 — SUCCESS:** 383 tests passed, 2 optional OpenJK uploaded-archive tests skipped. Shell syntax checks passed.
- **Package-only workflow #528 / 49546451131 — SUCCESS:** [workflow run](https://github.com/Lacee5210/OAgin/actions/runs/49546451131). The package job restored the existing engine releases, verified the 13/13 ARM64 matrix and SHA-256 inventories, passed the BFG host/data verifier, executed Gradle unit tests, assembled the APK, checked DEX hierarchy and stale DEX strings, verified the final AndroidManifest, and passed the 16 KB APK ZIP alignment gate.
- The Gradle command included `Doom3BfgLaunchPlanTest`; `:app:testDebugUnitTest` and `:app:assembleDebug` completed with `BUILD SUCCESSFUL in 1m 9s`.
- BFG host verifier passed: extracted ARM64 files matched their attested hashes; Activity/JNI/callback/isolated process and shared touch controls were present; full-base importer, transactional rollback and `.resources` validation were wired.
- Final APK contains 57 declared ARM64 native libraries with matching hashes, no undeclared/non-ARM64 `.so` files, the OAgin BFG Activity/JNI/SDL host DEX classes, and no stale Q3E DEX classes.
- GZDoom DEX checks passed: `com.msa.freedoom.Game` directly extends the relocated OAgin SDLActivity; raw DEX string scanning found no dotted/slash `org.libsdl.app2012` references. The merged APK AndroidManifest check passed: it declares `com.msa.freedoom.Game` and no legacy `org.libsdl.app2012.SDLActivity`.
- **Published test candidate:** [OAgin 0.5.54 BFG and GZDoom class-loading fixes](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.54-49546451131). APK: `OAgin-v0.5.54-Android-ARM64-debug.apk` (1,004,606,603 bytes). SHA-256: `5f5e75bd803794be9de082fe97769e79cbbd7be42c64b4820460c45c193e1a32`. Both APK and `.sha256` sidecar are uploaded. This is a prerelease, not latest stable.
- **Native build isolation:** the package-only workflow restored the immutable BFG #130 and Quake 4 #120 artefacts, as well as the other previously verified engine artefacts. It invoked no engine native compiler; no successful motor was rebuilt.
- **Device validation remains open:** the 0.5.54 package statically fixes the BFG manifest gate and expands GZDoom class-name verification, but it does not prove a real game launch. Install this exact APK and test BFG `base/` import/launch and the previously failing GZDoom profile. Keep `androidDeviceSmokeTested=false` until recorded.
## Previous 0.5.53 package reference\n\n- [0.5.53 BFG integration prerelease](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.53-49533897804), package workflow [#508](https://github.com/Lacee5210/OAgin/actions/runs/49533897804), source commit `8e367c0c9d40901c59efd16840ce9435c5b5df5e`.\n- APK SHA-256: `cd1e6af087a7b24ba385d768cf3860dbf04918811944a2fbe9ca1a916541d7e9`.\n- Workflow #508 verified the BFG host/data integration statically, but did not prove a real game launch. The inverted manifest test is why the installed app still showed runtime verification pending.\n- Package #508 restored the successful BFG #130 and Quake 4 #120 native bundles; neither was rebuilt.\n\n## 0.5.54 validation required\n\n1. Python regression suite and Gradle `Doom3BfgLaunchPlanTest` pass.\n2. Package-only Android build passes BFG host attestation, final DEX string + class hierarchy checks, merged AndroidManifest SDLActivity check, 13/13 native matrix, checksums and 16 KB APK verification.\n3. Publish a non-latest 0.5.54 test candidate with APK SHA-256 sidecar.\n4. Install that exact APK on the device. Confirm BFG readiness no longer reports the incorrect commercial-data blocker; import the complete user-owned `base/` directory and launch BFG.\n5. Launch the same GZDoom game profile that triggered the SDL error. If it persists, collect the current app version, APK SHA-256 and full `oagin.log` including `GZDOOM_ACTIVITY_PREFLIGHT`.\n\n## Build isolation\n\nThe 0.5.54 workflow is package-only. It must restore immutable per-engine native Releases and must not invoke Quake 4, BFG or any other engine compiler. Keep `androidDeviceSmokeTested=false` until actual phone testing has been recorded.\n\n---\n\n# OAgin 0.5.53 — DOOM 3 BFG launch and full-base import (development)

> **Version:** versionCode 61 / versionName 0.5.53.  
> **Development branch:** `fix/game-library-bfg-nfsmw-catalog` (target: `main`).  
> **Release state:** OAgin 0.5.53 BFG launch-integration test APK was successfully built and published as a non-latest prerelease by package workflow #508 / 49533897804. The Python regressions #575 and #576 also passed. Physical-device launch/gameplay testing remains pending.

## 2026-12-15 — BFG adapter and full game-data import

- Replaced the BFG metadata-only `EngineDescriptor` with the concrete fail-closed `Doom3BfgRuntimeAdapter`. Runtime activation still depends on the package-stage host attestation, native-library extraction and checksum verification.
- Added a profile launch path in `MainActivity`. It locates the user-selected BFG `base/_common.resources`, maps the complete selected `base/` tree into the private staging transaction and rejects unreadable, duplicate or case-colliding entries.
- Added `Doom3BfgGameDataStager`: the importer copies the whole base tree to `game-incoming-next/`, checks every `.resources` container using the pinned RBDoom3BFG 1.4.0 parser, and promotes it to `game-incoming/` only after successful validation. A previous import is preserved and restored if copy/validation/promotion fails. Limits are 8 GiB per file, 16 GiB total and 50,000 regular files.
- Added BFG-specific launch-plan JVM tests using generated metadata-only resource containers. The tests cover valid root and nested map containers, a mismatched primary file, malformed nested resources, wrong engine IDs and disabled external mods.
- Added a package-only host verifier that checks the isolated Activity/process, native JNI declarations, Java callback surface, OAgin touch-control implementation, app registry/launch path, full-base importer and exact native library hashes. It records source hashes and host-integration flags into the BFG runtime manifest immediately before Gradle packaging. The final APK verifier checks that same attestation and manifest asset.
- **Not device-playable yet:** the repository source manifest remains fail-closed until this package-only verifier succeeds. A successful package still does not equal a real game launch. Physical-device GLES3, audio, input, pause/resume, menu, campaign and save/load checks remain mandatory. Multiplayer and external mods remain disabled.
- **Native build isolation:** reuse immutable BFG ARM64 Release #130 / run `49367346653` and Quake 4 #120 / run `49219816681`. The current 0.5.53 package workflow restores these verified artifacts; it must not invoke either native builder or rebuild any other already-successful engine.

## 0.5.53 package and regression results

- **Package-only workflow #508 / 49533897804 — SUCCESS:** [workflow run](https://github.com/Lacee5210/OAgin/actions/runs/49533897804). The workflow restored the twelve previously built engine artefacts, passed the 13/13 ARM64 runtime inventory and SHA-256 checks, ran the BFG host/data verifier, executed Gradle unit tests, assembled the APK, verified DEX/native inventory and 16 KB ZIP alignment, and published the non-latest prerelease. It did not rebuild Quake 4 #120, BFG #130 or the other engine libraries.
- **Published test candidate:** [OAgin 0.5.53 BFG launch integration](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.53-49533897804). APK: `OAgin-v0.5.53-Android-ARM64-debug.apk` (1,004,606,439 bytes). SHA-256: `cd1e6af087a7b24ba385d768cf3860dbf04918811944a2fbe9ca1a916541d7e9`. The Release includes the matching `.sha256` sidecar. This is a prerelease, not latest stable.
- BFG host/data verifier passed: the three extracted ARM64 libraries match attested hashes; the OAgin Activity/JNI/callback/isolated process and shared touch-control bridge are present; the complete-base importer, transactional rollback and `.resources` validation are wired into the launcher. The package verifier updated the manifest inside the build workspace with the host-integrity flags and source hash before Gradle packaging.
- The Gradle command included `Doom3BfgLaunchPlanTest` and `GameCatalogTest`; `:app:testDebugUnitTest` and `:app:assembleDebug` completed, with `BUILD SUCCESSFUL` (329 tasks).
- Final APK checks passed: OAgin BFG Activity/JNI/SDL host DEX classes present, no stale Q3E DEX classes, 57 declared ARM64 native libraries with matching hashes, no undeclared/non-ARM64 `.so` files, and successful 16 KB native-library ZIP alignment.
- Python regression runs #575 / 49533897718 and #576 / 49533909656 both passed 380 tests; 2 OpenJK uploaded-archive tests were skipped because the optional uploaded archive was not mounted.
- **Device testing remains mandatory:** the successful APK package proves static host/data integration and packaging, not that a commercial BFG installation boots or reaches gameplay. The target-device test must cover complete user-owned `base/` import, Activity startup, GLES3, audio, touch/keyboard, pause/resume, title/menu, campaign and save/load. Keep `androidDeviceSmokeTested=false` until this is recorded.
- Prior OAgin 0.5.52 candidate `oagin-apk-rc-0.5.52-49524389753` was the catalogue-only package and is superseded by this 0.5.53 BFG candidate for testing.

---

# OAgin 0.5.52 — Game Library and runtime status corrections

> **Version:** versionCode 60 / versionName 0.5.52.  
> **Development branch:** fix/game-library-bfg-nfsmw-catalog (target: main).  
> **Release state:** source changes and documentation are committed; the branch regression and package-only workflows are the remaining CI checks. This is not yet a published APK.


## 2026-12-15 — 0.5.52 package candidate successfully published

- **Package-only workflow #460 / 49518021504 — SUCCESS:** [workflow run](https://github.com/Lacee5210/OAgin/actions/runs/49518021504). The artifact-selection job restored the existing immutable per-engine Releases. The packaging job then passed source regression, 13-engine ARM64 artifact/hash verification, Gradle unit tests and APK assembly, merged DEX host checks, the 16 KB APK verification step, and Release upload. It did not rebuild Quake 4, BFG or the other engine libraries.
- **Published test candidate:** [OAgin 0.5.52 catalogue correction](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.52-49518021504). APK: `OAgin-v0.5.52-Android-ARM64-debug.apk` (1,004,593,887 bytes). SHA-256: `127da01f347c7269f3576dbc76fc499ef337803a9596c133497a8e7103e1a5d5`. Matching `.sha256` sidecar is included in the Release.
- Python regression workflow #490 / 49518162296 passed 376 tests with 2 skips. Package workflow's own clean-source regression gate also passed.
- Final DEX verification passed: GZDoom Game directly extends the relocated OAgin SDLActivity; Quake4Activity extends its isolated SDL3 host; BFG Activity/JNI/SDL host classes are present in the OAgin namespace and stale Q3E DEX classes are absent.
- Final APK contains 57 declared ARM64 native libraries with matching attested SHA-256 manifests; no non-ARM64 or undeclared native library was packaged. The 16 KB APK verification stage completed successfully.
- BFG is still catalogue-only: DEX/host and native package verification does not complete the retail-data staging contract or the physical-device launch test. NFS MW is also a detection placeholder only; there is no integrated NFS runtime.
- This is a prerelease test candidate, not latest stable. The repository's `/releases/latest` endpoint still reports `v0.5.51`; the candidate remains attached to draft PR #14 until code review and device validation are complete.

## Current findings

- **GZDoom SDLActivity report:** a device screenshot showed a lookup for the original org.libsdl.app2012.SDLActivity class. Main-branch combined package run [#455 / 49481364713](https://github.com/Lacee5210/OAgin/actions/runs/49481364713) passed DEX verification that com.msa.freedoom.Game directly extends the relocated OAgin SDLActivity and no stale upstream app2012 DEX references remain. It also passed the GZDoom native library/hash checks. This is APK static verification only; the screenshot does not contain an installed version/hash and a device gameplay launch remains unconfirmed. See [GZDoom Android integration](docs/GZDOOM_ANDROID_INTEGRATION.md).

- **Quake 4 — preserved:** existing ARM64 engine run #120 / 49219816681 remains pinned; its working SDL3 host and launch path are not changed by this catalogue correction. No Quake 4 recompilation is part of this branch.

- **DOOM 3 BFG — native bundle verified, launch not enabled:** isolated ARM64 build #130 / 49367346653 remains pinned, with its immutable per-engine Release and three expected native libraries. Combined package run #455 restored that existing bundle and passed the BFG DEX namespace/presence check. Retail-data staging and real-device launch remain pending. The Game Library now recognizes base/_common.resources and registers a catalogue-only EngineDescriptor; isRuntimeBundled() stays false and no Play action is shown. No BFG rebuild is required.

- **Need for Speed: Most Wanted (2005) PC / Black Edition — candidate only:** Game Library can recognize a candidate installation by Speed.exe. The registry deliberately maps it to a catalogue-only descriptor. The reviewed upstream PC Android ARM64 recompilation expects a specific executable SHA-256; Black Edition compatibility, source/dependency licensing, generated C, Android host integration and native ARM64 compilation are not yet verified. No NFS engine has been added to the OAgin build matrix and no NFS source has been misrepresented as integrated. See [NFS MW Android integration plan](docs/NFSMW_ANDROID_INTEGRATION.md).

## 0.5.52 change set

- Add per-engine diagnostic text to EngineDescriptor without changing its non-bundled/launch-blocked behavior.
- Add separate Game Library signatures for DOOM 3 BFG base/_common.resources and NFS MW 2005 PC Speed.exe.
- Add registry metadata for both engine candidates; neither has a concrete launch adapter.
- Add Java and Python regression tests for detection and fail-closed Play gating.
- Update the BFG, GZDoom and NFS integration documentation and versioned release notes.
- Package-only CI must restore the existing per-engine immutable artifacts. It must not invoke Quake 4 or BFG compilers.

## Required validation before release

1. Python regression suite and Gradle GameCatalogTest.
2. Combined APK package-only workflow; verify GZDoom DEX superclass/no-old-namespace, BFG DEX/native inventory, all engine hashes and 16 KB alignment.
3. Confirm the generated APK and SHA-256 sidecar are uploaded as a non-latest 0.5.52 test candidate.
4. Install that exact APK on the target Android device and verify BFG/NFS entries appear as non-launchable candidates, and reproduce/clear the GZDoom test using the installed package hash and logs.
5. Keep BFG and NFS unplayable until their separate game-data and device-validation gates pass.

## Build isolation

The package workflow restores the existing immutable per-engine Releases. It is a package-only workflow and must not run native engine builders. A failed package or catalogue test must not rebuild Quake 4, BFG or other successful engines.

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
- BFG is not yet a playable launcher entry. The combined branch now contains the OAgin-owned Activity and relocated Q3E Java/JNI host source, but the latest version still needs a successful Gradle/DEX/APK check. Complete retail-data staging and target-device tests remain pending, and the app keeps BFG out of `EngineRegistry`.
- Combined package: the earlier 0.5.51 snapshot restored #120 and #125 artefacts and passed the 13-runtime ARM64 package verification. It predates the latest BFG Activity/JNI source changes; see the current validation gate above.
