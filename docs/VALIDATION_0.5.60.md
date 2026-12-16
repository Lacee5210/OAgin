# OAgin 0.5.60 — device validation findings and corrections

Date: 2026-12-16  
Target device: HONOR CRT-NX1 / Android 15 (API 35)  
Historical initial failure: OAgin 0.5.59-debug; follow-up device run: OAgin 0.5.60-debug

## 2026-12-16 follow-up device result — OAgin 0.5.60

GZDoom is **user-confirmed working** in the published 0.5.60 APK on HONOR CRT-NX1 / Android 15 (API 35). The attached log records the GZDoom Activity preflight and multiple engine Activity hand-offs. See [VALIDATION_GZDOOM.md](VALIDATION_GZDOOM.md) for the recorded device result and native Release provenance.

DOOM 3 BFG remains **not device-validated**. The latest 0.5.60 run now passes the previous resource-index/VFS-key rejection and reaches JNI/native thread startup, but the log stops before renderer/GLES readiness, the menu, audio initialization or a native game-state callback. Do not mark BFG smoke testing complete.

## Evidence from the uploaded device log and screenshots

### DOOM 3 BFG

The app log records a successful scan and staging operation:

- 394 game-data files staged.
- 8,107,693,409 bytes copied into the private profile directory.
- The 0.5.59 attempt then stopped with `BFG resource path contains an unsafe component`.
- The error is emitted by the Java-side `.resources` index validator before BFG Activity hand-off. It is not evidence of a native engine crash.

The previous validator incorrectly treated internal `.resources` index strings as host filesystem output paths. The pinned BFG reader stores these names as VFS lookup keys, converts backslashes to slashes and lowercases them. OAgin does not extract those records to the filesystem. The fix now preserves that engine behavior, while retaining fixed-header/table bounds, string byte-length bounds, payload bounds and table-overlap checks. Physical `base/` staging remains confined to the private game directory and rejects symlinks.

### GZDoom SDL Activity

The screenshots show Android reporting:

`Didn't find class "org.libsdl.app2012.SDLActivity"`

The 0.5.59 log records the GZDoom Doom 1 request, successful file staging, a passing `GZDOOM_ACTIVITY_PREFLIGHT` for the relocated Activity and `ENGINE_ACTIVITY_HANDOFF`. The supplied app log does not include Android logcat's class-loader stack trace, so it does not identify which call site requested the legacy name.

The existing package check validated the `Game -> com.oagin.gzdoom.sdl2012.SDLActivity` direct superclass and searched DEX type descriptors. A reflective class name can be encoded only as a DEX string, without a `type_id`. The 0.5.60 verifier now scans every DEX `string_id` for the upstream dotted/slashed namespace and checks the built GZDoom ARM64 shared libraries for the same stale class-name literals. The runtime package/import relocation and JNI/SONAME layout remain unchanged; this is a verifier/Java-side correction and does not rebuild GZDoom.

## OAgin 0.5.60 package and stable Release validation — run 49756261208

The package-only workflow completed successfully and published the stable/latest GitHub Release.

- Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.60 (published; `draft=false`, `prerelease=false`).
- Workflow: https://github.com/Lacee5210/OAgin/actions/runs/49756261208 — conclusion `success`.
- All 12 isolated engine run IDs were checked against their expected `Build <engine> (ARM64)` jobs. The newly built GZDoom Release run `49753493713` was restored; no engine compilation ran in the package job.
- Full 13-runtime ARM64 matrix, ELF64/AArch64, SONAME/DT_NEEDED closure, 16 KB PT_LOAD and GNU_RELRO checks passed.
- SHA-256 inventory attestation passed for all 13 native runtime manifests.
- The APK contains 57 declared ARM64 native libraries; package-time verification found no undeclared or non-ARM64 native payloads.
- DEX validation passed for GZDoom's relocated Activity and absence of old SDL `app2012` type/string references; Quake 4 SDL3 and DOOM 3 BFG host namespaces also passed.
- All six pinned GZDoom support assets passed size and Git-blob identity checks.
- Final APK ZIP alignment passed the 16 KB native-library requirement.
- Published APK: `OAgin-v0.5.60-Android-ARM64-debug.apk`, 1,004,612,363 bytes.
- SHA-256: `b8184f0f0dece1fad1cb33a54a7ea61efa04f490710b12bd2683902bb287c8a9`.
- The APK size is largely driven by the Quake 4 openQ4 redistributable runtime overlay included under `baseoq4/`; this is distinct from commercial retail Quake 4 data. Retail `q4base/*.pk4` files remain user-provided and are not bundled. The separate Quake 4 engine archive is 769,058,152 bytes.
- Device-side DOOM 3 BFG and GZDoom gameplay remains unverified. Keep their device-smoke-test flags false until the target phone reaches the game menus and rendering/audio/input are confirmed.

## GZDoom-only native build and immutable Release verified — run 49753493713

- The isolated workflow built GZDoom only; the native compiler and runtime verifier both completed successfully.
- Native verification reported a unique `libGZDM.so` filename/SONAME, engine-specific `DT_NEEDED` references and no upstream `org/libsdl/app2012` literals in the ARM64 binaries.
- The separate publisher verified the persistent archive and SHA-256 before uploading both files. GitHub reports the Release as published (not draft), prerelease, with both assets in uploaded state.
- Release asset: `OAgin-ARM64-gzdoom-49753493713.tar.gz`, 8,270,878 bytes; checksum: `OAgin-ARM64-gzdoom-49753493713.tar.gz.sha256`.
- The package manifest now refers to run `49753493713` for GZDoom; the marker changes to `engine=package` to enable package-only CI. No other engine is rebuilt.
- Native build success does not prove device gameplay. The combined APK, 16 KB alignment, DEX/native dependency closure and HONOR CRT-NX1 launch still require validation.

## Runner-workspace publisher regression correction — 2026-12-16

The first test run for the split native build/Release publisher found that the older BFG build contract still expected the Release action inside `build-engine`, and asserted that Actions artifact actions were absent from the entire workflow. The APK workflow legitimately uses a separate short-lived artifact upload; the no-quota requirement applies only to native runtime hand-off.

The BFG and shared packaging tests now scope that rule to `build-engine` and `publish-engine-release`. Python regression run `49752806050` passed with **382 tests, 2 skipped**. The package workflow now also accepts the optional `OAGIN_RELEASE_TOKEN` for artifact validation/download and final APK Release publishing, falling back to `GITHUB_TOKEN`.

The isolated marker is incremented to revision 27 with `engine=gzdoom`, so the next native workflow selects only GZDoom.

## GZDoom-only native build and Release-publication result — run 49748572415

The corrected GZDoom ARM64 source build completed successfully:

- NDK/platform setup: success.
- Native build step: success (6m13s).
- Verified runtime archive packing: success.
- Release creation: failed with GitHub REST HTTP 403, `Resource not accessible by integration`.
- The API did not create tag `oagin-engine-gzdoom-49748572415`; no Release asset was published. The 0.5.60 APK package job remained unstarted/skipped.

The earlier workflow left the archive only in a temporary job directory. The revised pipeline retains it in a run-specific folder under the self-hosted runner's `RUNNER_WORKSPACE`, then verifies the checksum and runner identity in a separate publisher job. A failed Release publication can be retried without rebuilding the engine and without using Actions artifact storage quota.

## Second isolated GZDoom build attempt — SDL2_OpenTouch app2012 macro

The GZDoom-only run `49747603101` completed checkout, LFS materialization, host setup, NDK r27 installation and the project regression suite. It then stopped before native compilation at the added source preflight:

`Unrelocated SDL Java/JNI namespace remains in the native build source: SDL2_OpenTouch/SDL2-2.0.12/src/core/android/SDL_android.c, SDL2_OpenTouch/SDL2-2.0.12/src/hidapi/android/hid.cpp`

The two files define conditional `SDL_JAVA_PREFIX` branches. Under `OPENTOUCH_SDL_EXTRA` they use `org_libsdl_app2012`; otherwise they use `org_libsdl_app`. The relocator's prior word-boundary check matched only the non-suffixed prefix and skipped the `app2012` macro value.

The relocator now rewrites both variants by preserving the suffix after the shared `org_libsdl_app` prefix. Its post-rewrite audit checks the underscore-macro form, and the regression fixture exercises both conditional values. The native preflight remains enabled.

## Newly confirmed GZDoom native-build root cause

The CI log from package run `49745833395` stops in the combined native matrix step with:

`ERROR: GZDoom native binaries still contain the upstream SDL Activity namespace: libGZDM.so: org/libsdl/app2012`

The native library was restored from the old GZDoom isolated run `49090849350`. The package workflow correctly refused to continue; no new APK was assembled.

The imported SDL Java/JNI source was relocated under `gzdoom-runtime/src/main/jni`, while the native builder compiled the separate upstream checkout at `third_party/GZDoom-Android-2026/doom/src/main/jni`. The latter was not synchronized, leaving old JNI class-name literals in `libGZDM.so`.

The correction makes the single-engine GZDoom builder temporarily compile from the already-relocated JNI source tree, preserve the NDK 16 KB `Application.mk` setting, and restore the original upstream checkout on exit. Only GZDoom requires rebuilding; the other engine artefacts remain immutable.

## Follow-up 0.5.60 BFG native startup evidence

- The latest BFG attempt stages 394 files / 8,107,693,409 bytes, confirms the staged base/_common.resources file (80,383,351 bytes), and creates the isolated Activity.
- The JNI callback registration completes with 37 methods; Q3E pre-init completes.
- Android reports a valid 2388x1080 Surface. Q3E native init returns ready=true and StartThread returns a non-zero handle.
- Only four stdout messages are captured: native library load, game-data path, native-event-queue use and pthread use. No later renderer/GLES, audio, game-state/menu, backtrace, explicit failure or Activity-destroy event is present in the supplied log.
- This is evidence that the earlier Java/VFS and thread-creation stages now pass, not evidence that the BFG game loop or renderer becomes operational.
- OAgin 0.5.61 adds 10-second native output and Activity/surface/focus/thread heartbeats, audio/game-state callback records and native backtrace forwarding. The BFG native artifact #130 is unchanged; no engine rebuild is required.

## Changes in OAgin 0.5.60

- Treat BFG resource-table names as VFS keys; do not apply host path-component restrictions to them.
- Retain resource-container table, string-length, payload-range and table-overlap validation.
- Retain private base-directory staging, canonical directory confinement and symbolic-link rejection.
- Extend DEX validation to all string IDs, in addition to type descriptors and the direct Activity superclass.
- Scan existing GZDoom ARM64 native libraries for old SDL Activity class-name literals.
- Add regression fixtures proving that a reflective old class name stored only in DEX strings fails APK validation.
- Reuse the previously verified native artefacts. Do not rebuild any engine.

## Validation gates

Completed for the published 0.5.60 package:

- Python/source regression gate and package-only Gradle assembly.
- All twelve isolated engine Release assets restored and the complete thirteen-runtime ARM64 ELF/dependency/SHA-256 matrix passed.
- DEX hierarchy/stale-string checks, GZDoom native SDL-namespace scan and six pinned support-asset identity checks passed.
- APK native inventory, SHA-256 provenance, 16 KB ELF/PT_LOAD/GNU_RELRO and final APK ZIP alignment passed.
- Stable GitHub Release v0.5.60 is published.

Physical-device status is separate from package CI:

- **GZDoom:** user-confirmed working on HONOR CRT-NX1 / Android 15 (API 35) with 0.5.60. See `docs/VALIDATION_GZDOOM.md`.
- **DOOM 3 BFG:** native Activity/init/thread start is observed, but renderer/menu/audio/game-state success is not. Keep `androidDeviceSmokeTested=false`; collect 0.5.61 diagnostic heartbeats and Android logcat on the next attempt.
