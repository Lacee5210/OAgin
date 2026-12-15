# DOOM 3 BFG Edition Android runtime — OAgin integration design

## 2026-12-15 — 0.5.57 isolated-process startup diagnostics

The 0.5.56 device log confirms that the complete 394-file BFG base import (8,107,693,409 bytes) finishes and Android accepts the hand-off to `com.oagin.doom3bfg.Doom3BfgActivity`. It contains no events from the isolated `:doom3bfg` process, so it cannot distinguish an Activity startup failure, a missing/invalid render surface, a JNI loader failure or a native-thread failure.

OAgin 0.5.57 adds `Doom3BfgDiagnostics` inside the BFG runtime module. It appends process-tagged lifecycle, surface, native-library, JNI initialization and native-thread events to the same `OAgin/Logs/oagin.log` as the main app. When shared-storage access is not available, it uses the app-private `files/oagin/Logs/oagin.log` fallback. The helper also records uncaught Java exceptions from the isolated process. Native signal/abort crashes still require Android `logcat` because a Java exception handler cannot intercept a native fatal signal.

The Activity now verifies that `Q3EJNI.StartThread()` returns a non-zero native thread handle before marking BFG as started. The native-startup diagnostic resolves its `base/` path from the retained Activity `gameRoot` field; it must not reference the local `base` variable that exists only in the initial setup method. CI hashes the diagnostics helper as part of the BFG Java host source set and requires its DEX class in the final APK. These changes are Java/packaging-only: the existing immutable BFG ARM64 native bundle and all other engine artifacts must be restored, not rebuilt. A successful package still does not count as a device smoke test; keep `androidDeviceSmokeTested=false` until the user confirms the BFG menu/gameplay on the phone.

## 2026-12-15 — 0.5.57 APK compilation correction

Package workflow #551 restored all twelve engine artifacts and passed the thirteen-engine ARM64 matrix, the SHA-256 inventories and the BFG host attestation. APK assembly failed at Java compilation because the BFG startup diagnostic referenced `base.getAbsolutePath()` in `startNativeEngine()`, although that local variable is declared in a different method. The diagnostic now uses `new File(gameRoot, "base").getAbsolutePath()`. A regression test requires this method-safe expression and rejects the invalid local-variable reference. No engine source or native artifact changed; retry with the package-only workflow.


## Status

This combined branch preserves the Quake 4 / openQ4 ARM64 integration and carries a separate **DOOM 3 BFG Edition** source, native-build and Android-host implementation. The BFG ARM64 native engine was successfully built and published from `main` in isolated workflow [#130 / 49367346653](https://github.com/Lacee5210/OAgin/actions/runs/49367346653). Its immutable, license-complete native bundle is available at [oagin-engine-doom3bfg-49367346653](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653).

The #130 run compiled only `doom3bfg`, passed the native ELF64/AArch64, dependency closure, JNI/SDL export and 16 KB PT_LOAD checks, packaged the manifest and three upstream legal notices, and uploaded the archive plus SHA-256 sidecar. Quake 4 remains independently pinned to successful isolated run #120 / 49219816681. The package manifest now selects BFG #130 and Q4 #120; the package-only workflow is expected to restore those existing artifacts without invoking any native engine compiler.

Native success is not the same as a playable launcher entry. The BFG Activity/JNI source now passes the combined DEX presence/namespace check in package run #455. Complete retail-data staging validation and a real ARM64 Android device launch are still pending. The manifest must keep `androidLaunchHostIntegrated` and `androidDeviceSmokeTested` false. BFG is registered as a catalogue-only `EngineDescriptor` so compatible installations can be detected and displayed, but `isRuntimeBundled()` remains false and no Play action is exposed until those gates pass.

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

OAgin's scanner validates the fixed header and directory table without extracting content: check file length before reads, verify the magic, bound table offset/length and every resource offset/length, cap the resource count and path length, reject invalid UTF-8, absolute paths, parent traversal markers and control characters, and keep every payload before the table. Resource-table names are hash keys, not extracted filesystem paths: the pinned reader converts backslashes to slashes and lowercases them, but preserves `.` components and repeated separators. OAgin therefore accepts names such as `./maps/a.proc` and `maps//a.proc` without rewriting them, while rejecting `..` and `::` markers consistently with the upstream `OpenFileReadFlags` guard. **Do not reject duplicate or case-only-colliding names inside a .resources table.** In the pinned upstream reader at commit 413a7b318078286ce5c4f2c4c1923491586999c1, idResourceContainer::Init converts backslashes to slashes, lowercases each name and adds every record to the hash index; the old duplicate check is commented out. Lookup walks that chain and returns the first matching entry. `OpenFileReadFlags` rejects `..` and `::`, but does not collapse `.` or repeated separators. Rejecting those records in OAgin therefore rejects containers the engine itself accepts. This rule applies to records in the binary resource table; the separate filesystem importer may still reject conflicting source-file paths when it cannot stage them unambiguously.

A read-only developer validator is present at `tools/doom3bfg_resources.py`; it performs bounded header/table reads, count and string checks, payload range validation and path-safety checks without extracting retail payloads. Its synthetic suite is `tests/test_doom3bfg_resources.py` (13 cases). An app-side BFG resource inspector and launch/data classes are also present, but the complete mandatory retail file set and end-to-end staging behavior still need verification against a legitimately owned installation. The developer tool's 13-case suite has not yet been re-run successfully on the latest combined branch.

The upstream `base/extract_resources.cfg` references `_common.resources`, `_ordered.resources`, `_sound_pc.resources` and `_sound_pc_en.resources`. This is useful source evidence for candidate archive names, but that developer extraction script alone does not prove that the four files form the complete mandatory retail set. Confirm the mandatory list against the BFG filesystem startup path and a legitimately owned BFG installation before enabling game detection.

The pinned `FileSystem.cpp` startup path calls `SetupGameDirectories(BASE_GAMEDIR)`. The directory loader enumerates `.resources` containers in the game-directory root and in `maps/`; when resource containers are present, that code path deliberately ignores legacy `.pak` files for the same directory. The Android importer must therefore preserve the complete BFG `base/` tree, including nested map resource files, instead of staging a short hard-coded list of root archives. This source behavior confirms the directory layout, but not the complete mandatory retail file list.

The exact required BFG retail archive set and valid format signatures still need to be established from the pinned BFG virtual-filesystem/parser code and a test fixture made only from redistributable metadata. Until then, detection must remain a candidate result, not a launch-ready profile. The final scanner should:

- require a BFG-specific mandatory package set, including the verified core resource archive(s);
- validate the BFG resource archive header/index bounds using BFG-specific rules, not ZIP/PK4 parsing copied from dhewm3;
- reject path traversal, duplicate/case-colliding entries, symlinks, oversized files and partial package sets;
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
### 2026-12-15 Game Library catalogue registration

The 0.5.52 development branch adds a distinct doom3bfg game definition. It detects base/_common.resources independently from original DOOM 3 .pk4 archives and routes the candidate to a metadata-only EngineDescriptor. The user can see the game and runtime diagnostics, but cannot launch it. This is intentionally weaker than a runtime-ready status and does not change the native manifest's two false host/device attestation flags.
### 2026-12-15 BFG commercial-data readiness condition

The first OAgin 0.5.53 device report showed that the correct source manifest field `commercialGameDataBundled=false` was incorrectly treated as a blocker by `Doom3BfgRuntimeStatus`. The check was inverted: it rejected the safe state instead of rejecting an APK that actually contains commercial game data. OAgin 0.5.54 changes this to a fail-closed positive check: `true` or missing metadata blocks; `false` allows user-supplied game data to be staged privately. A JVM regression test covers all three cases. This correction does not bundle retail data or remove the separate physical-device gameplay gate.

## Required tests before launch is enabled

1. Source audit confirms the exact BFG version, source commit, license inventory and no unexpected submodules.
2. CMake configuration proves only the BFG OpenGL/GLES target is enabled.
3. NDK build creates the exact verified ARM64 shared-library set.
4. JNI relocation tests show no stale Q3E Java package or native callback names remain.
5. Native verifier confirms ELF64, little-endian AArch64, ET_DYN, SONAME uniqueness, complete dependency closure and 16 KB PT_LOAD alignment.
6. BFG data tests cover the valid owned-game directory, missing archives, truncated/corrupt resource indexes, path traversal, duplicate entries and symlink escapes.
7. App tests prove original DOOM 3 and BFG are detected as different profiles and route to different runtime adapters.
8. APK tests verify the BFG Java Activity, process, DEX package, native inventory, notices and absence of commercial game content.
9. On an ARM64 Android device: Activity startup, GLES3 renderer, sound, touch input, keyboard, pause/resume, base-game menu, campaign load, save/load and sustained play are recorded.
10. No multiplayer, online service or external-mod support is enabled until separately implemented and tested.

Until all mandatory CI and device gates pass, OAgin must not display BFG as launch-ready.


### 2026-12-15 BFG launch adapter work in progress

The BFG catalogue-only descriptor has been replaced by a dedicated fail-closed `Doom3BfgRuntimeAdapter`. OAgin's profile launch path now stages the full user-owned `base/` directory into a private `game-incoming-next/` tree, validates every `.resources` container using the pinned RBDoom3BFG 1.4.0 format, then atomically promotes the validated tree while preserving the previous import for rollback. On a subsequent launch/import, it also recovers a process interruption between the two directory renames before cleaning stale staging state. The launch plan checks the validated `_common.resources` primary file and creates separate user/save/log directories. External mods and multiplayer remain disabled. The final package-only workflow adds a host-integrity verifier after native artifact restoration and checksum attestation; physical-device launch and gameplay remain pending. The native BFG #130 and Quake 4 #120 artifacts remain unchanged and are restored, not recompiled.
