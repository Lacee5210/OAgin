# Return to Castle Wolfenstein — Android ARM64 Engine Core

## 2026-12-22 — Published Core and package-only restore path

The isolated native build and host compile completed successfully in workflow [#51065013897](https://github.com/Lacee5210/OAgin/actions/runs/51065013897). The immutable Core Release is [oagin-engine-rtcw-51065013897](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-rtcw-51065013897); its seven-library archive SHA-256 is `6366a3aa4f74ac7928c1afc5b0481679f56acde7b215e88697fd2df5ceae1461`. The separate GPL corresponding-source archive SHA-256 is `faceff536223ebd9bd7bb25d45b1cf64606fa367d0aa23f19744b8628b6ee577`.

The package-only APK workflow consumes that immutable Release by run ID. The downloader maps the Core's `rtcw/arm64-v8a/` USTAR entries into the module's verifier-only native directory, checks pinned source revisions, exact seven-library inventory, SHA-256 values, five license notices and Core-package flags, then mirrors the inventory into `.cache/rtcw` for the APK Core-exclusion check. This mirror is build-time verification staging only: `:rtcw-runtime` still has empty `jniLibs` and `assets` source sets, and the base APK must not contain RTCW native libraries or Core manifest assets.

The artifact-run manifest pins `rtcw=51065013897`; the engine selector is `engine=package`. Existing engine run IDs are unchanged, and no engine recompilation is part of this handoff. The combined OAgin `0.5.92` APK must still pass CI before it can be treated as delivered. Physical-device Core installation, first interactive scene, rendering, audio, touch/gamepad and lifecycle remain device-side acceptance tests.


**Status (2026-12-22):** The RTCW ARM64 Engine Core, APK-owned Android host, app adapter and separate GPL corresponding-source package have passed the isolated OAgin Linux self-hosted build and were published successfully. Run [#51065013897](https://github.com/Lacee5210/OAgin/actions/runs/51065013897) completed the RTCW-only matrix job; the native NDK build, ELF/SONAME/dependency and 16 KB checks, 14 Python integration tests, 7 Android host JUnit tests, app Java compilation, AAR inspection, Core packaging and source packaging all passed. The Core Release is [oagin-engine-rtcw-51065013897](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-rtcw-51065013897). **Physical Android-device installation, first gameplay launch, graphics, audio, touch/controller input and lifecycle testing remain pending**, so RTCW is not yet marked device-verified or playable.

## 2026-12-22 — First-checkout Android path correction

The package-only run #1059 passed all 563 Python regression tests (2 skipped), restored all thirteen immutable Core artifacts, verified the full 14/14 ARM64 matrix and completed native SHA-256 attestation. Gradle then exposed a first-checkout-only bootstrap defect: when the persistent RTCW source checkout did not yet exist, the upstream setup.sh applied the complete 3DRTCW 0002-android-main.patch, including its legacy SDL_AndroidGetExternalStoragePath() directory creation and fs_basepath/fs_homepath defaults.

tools/prepare_rtcw_android.py previously inserted the OAgin private-path guard after argument construction but left that legacy Android block in place. The source preparer now finds the exact #ifdef __ANDROID__ block enclosing that call, verifies the reviewed upstream hunk markers, removes that entire legacy block, and then installs the fail-closed OAgin guard immediately before Com_Init. Unknown or structurally changed blocks are rejected rather than broadly deleted.

RtcwLaunchPlan already supplies canonical private fs_basepath and fs_homepath plus the fullscreen, renderer and joystick defaults as individual launch arguments. The Android engine therefore no longer needs to create an external-storage game directory. The patch remains idempotent on a persistent checkout and does not alter native Core libraries or any other engine.

## Pinned upstream inputs

| Component | Repository | Commit |
|---|---|---|
| Android reference port | [3DRTCW](https://github.com/Noneawe/3DsbsRTCW) | \`a96888bbd3c1ac42e7300d2526c4f71194371ed2\` |
| Single-player engine | [iortcw](https://github.com/iortcw/iortcw) | \`438e7d413b5f7277187c35b032eb0ef9093ae778\` |
| SDL2 | [SDL](https://github.com/libsdl-org/SDL) | \`0aef2c3612294b8ed4fb9626b8426f4c9c835c6d\` |
| GL4ES | [GL4ES](https://github.com/ptitSeb/gl4es) | \`a025615bc79ac43ec911dced8fe5b8eb45a0b72d\` |

The RTCW target is single-player only. Multiplayer, user mods and Ogg music are not claimed as supported. Android ABI is \`arm64-v8a\`, minimum native API is 29, and the pinned NDK is \`28.2.13676358\`.

## OAgin runtime architecture

RTCW is split into two independently versioned parts:

1. **APK-owned Android host:** \`:rtcw-runtime\` contains the isolated SDL2 Java/JNI namespace, Android Activities, touch controls, game-data validation and the Core loader. Its Gradle source sets deliberately exclude assets and JNI libraries. The host AAR is checked to contain the expected Java classes and no \`jni/arm64-v8a/*.so\` payload.
2. **Separately downloadable Core:** the Core Release contains only the seven verified native libraries, the runtime provenance manifest and upstream license notices. The generic \`EngineCoreInstaller\` installs the archive under OAgin-private storage and verifies its checksum, inventory, AArch64 ELF headers and dependency order.

The Core native library inventory is:

| Library | Purpose |
|---|---|
| \`libRTCWSL.so\` | Isolated SDL2 runtime |
| \`libRTCWGL.so\` | Isolated GL4ES runtime |
| \`libRTCWMain.so\` | iortcw single-player entrypoint |
| \`libRTCWCG.so\` | Native client game module |
| \`libRTCWQG.so\` | Native single-player game module |
| \`libRTCWUI.so\` | Native UI module |
| \`libc++_shared.so\` | Pinned NDK C++ runtime |

\`RtcwCoreLoader\` reads the active Core pointer and installed metadata from \`files/oagin/engine-cores/rtcw\`. Before calling \`System.load\` on an absolute path, it validates the Core build identity, pinned source provenance, exact library inventory, per-library SHA-256, ELF64 little-endian AArch64 headers, 16 KB \`PT_LOAD\` alignment and same-directory constraint. It rejects path traversal, symlinks, missing libraries, unexpected modules and unverified package manifests. The isolated \`:rtcw\` process loads SDL2 and GL4ES before the engine entrypoint.

The engine dynamically loads cgame/qagame/UI modules after startup. The OAgin patch in \`tools/prepare_rtcw_android.py\` changes the Android branch of iortcw \`Sys_LoadGameDll\` to resolve only \`libRTCWCG.so\`, \`libRTCWQG.so\` and \`libRTCWUI.so\` under the exact private Core directory passed as \`+set oagin_core_dir <path>\`. Desktop library loading remains unchanged. This prevents Android's linker from accidentally resolving the modules from the APK or an unrelated directory.

## Game-data contract

Commercial game data is never included in the APK, Core archive or source archive. The user imports the required single-player PK3 files through OAgin; the existing RTCW game-data validator checks archive structure and the supported data set before launch. The engine is not exposed as launch-ready until both the Engine Core and the required game profile are present. No arbitrary command-line shell string is accepted: launch arguments are passed as a validated array.

The Core archive intentionally does not contain PK3, PAK or EXE files. The corresponding-source archive contains source code, build scripts, applied patches, source provenance and license notices, but no compiled native payload and no commercial game data.

## Reproducible, one-engine build

Use the repository's existing per-engine workflow and select \`rtcw\` only. It runs on the OAgin Linux self-hosted runner and invokes:

\`\`\`bash
bash scripts/build_one_android_arm64.sh rtcw
\`\`\`

The RTCW build script:
- fetches the four pinned source trees;
- skips upstream patch replay only when all pinned child commits and OAgin patch markers are already present, then revalidates/reapplies OAgin's idempotent preparation;
- configures CMake for \`arm64-v8a\`, Android API 29, and the pinned NDK;
- writes the seven native libraries and a generated manifest into \`.cache/rtcw/native-output/arm64-v8a\`;
- verifies each ELF's SONAME, dependency closure, SHA-256 and 16 KB alignment;
- runs \`:rtcw-runtime:testDebugUnitTest\` and separately builds the release host AAR with \`:rtcw-runtime:assembleRelease\` (the Android library module has no \`:testReleaseUnitTest\` task);
- rejects any native payload inside the host AAR and records host/API attestations only after AAR class and packaging checks pass.

After that, \`scripts/package_rtcw_core.py\` creates the independent USTAR runtime Core and SHA-256 sidecar. \`scripts/package_rtcw_source_bundle.py\` creates a separate GPL corresponding-source archive and checksum. Both are published on the RTCW Core Release. A packaging-only or Release failure can rerun those steps without recompiling RTCW. Other engines are not selected or rebuilt.

## Combined APK packaging boundary (2026-12-22)

The per-engine RTCW job is deliberately limited to the RTCW native Core, its APK-owned host AAR, Java adapter compilation and the independent Core/source Release. It does **not** assemble the complete OAgin APK or restore/build any other engine. This keeps the one-engine-at-a-time build guarantee intact.

The combined APK is assembled by `.github/workflows/android-arm64-package-verified.yml` after that workflow has restored all thirteen independently published Core artifacts, including the latest RTCW Core, with their matching provenance manifests. The workflow's two sparse-checkout declarations explicitly include `rtcw-runtime`, so Gradle can compile the RTCW Java/SDL host. It runs `:rtcw-runtime:testDebugUnitTest` alongside the app unit tests and then assembles `:app:assembleDebug`. OpenJK uses its already prepared, verified JNI payload; its bootstrap task is excluded from the final Gradle invocation and its native CMake tasks remain disabled by `OAGIN_USE_VERIFIED_OPENJK_JNILIBS=true`.

The combined APK verifier always requires the RTCW launch and SDL Activities in DEX, verifies their Activity inheritance and unique SDL namespace, and rejects all six RTCW-specific native engine libraries plus any `assets/rtcw/` Core manifest from the APK. The shared APK's `libc++_shared.so` may remain for other engines; the matching RTCW `libc++_shared.so` is retained inside its separately installed Core and is validated by the common pinned-NDK unifier. RTCW native build provenance is checked after the package-only workflow restores the immutable RTCW Core into verifier-only staging paths. The Gradle host source sets remain empty, so this staging does not put RTCW native libraries or Core manifest assets into the APK.

The 72nd isolated RTCW-only run confirmed that the combined debug APK itself assembled successfully and OpenJK native CMake tasks were skipped. Its first attempt then ran the combined multi-engine APK verifier inside the isolated RTCW job and correctly failed closed because the job had not restored GZDoom's previously verified native manifest. That APK step was removed from the RTCW-only build script and moved to the artifact-restoring package workflow described above. No other engine was rebuilt to address that packaging-boundary issue.

## CI verification and published Core (2026-12-22)

The final isolated RTCW-only workflow [#51065013897](https://github.com/Lacee5210/OAgin/actions/runs/51065013897) completed successfully on `Ghostware-laptop`. Only `rtcw` was selected; no other Engine Core was rebuilt.

Verified CI gates:
- 14 RTCW Python integration/regression tests and shell syntax checks passed.
- The complete pinned Android/iortcw/SDL2/GL4ES source preparation and upstream patch sequence 0001–0017 passed.
- The NDK 28.2.13676358 ARM64 build completed all 100 Ninja compile/link actions.
- The seven-library inventory, AArch64 ELF identity, SONAMEs, DT_NEEDED closure, SHA-256 provenance and 16 KB `PT_LOAD` alignment passed.
- All 7 `:rtcw-runtime` Android host JUnit tests passed; the release AAR was built and checked for the expected SDL/RTCW Java classes and absence of embedded native libraries.
- The OAgin app-side RTCW adapter passed `:app:compileDebugJavaWithJavac`.
- The independent Core USTAR package and the GPL corresponding-source archive were built, checked and uploaded with SHA-256 sidecars.

Published assets:
- Core Release: [`oagin-engine-rtcw-51065013897`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-rtcw-51065013897).
- Native Core archive: `OAgin-ARM64-rtcw-51065013897.tar.gz` (10,935,025 bytes), SHA-256 `6366a3aa4f74ac7928c1afc5b0481679f56acde7b215e88697fd2df5ceae1461`.
- GPL source archive: `OAgin-RTCW-Source-51065013897.tar.gz` (83,567,871 bytes), SHA-256 `faceff536223ebd9bd7bb25d45b1cf64606fa367d0aa23f19744b8628b6ee577`.
- Each archive has a matching `.sha256` sidecar. The Core Store release tag and archive naming follow the existing `GitHubCoreRepository` discovery contract; prerelease Core Releases are included because discovery excludes drafts, not prereleases.

The Core contains seven ARM64 libraries, the generated runtime manifest and five upstream license notices. It contains no commercial PK3/PAK/EXE game data. The separate source asset contains corresponding pinned source, OAgin Android/Core patches, build scripts and license notices, but no native binaries or commercial game data.

**Still pending:** install this Release through the OAgin Core Store on a physical ARM64 Android device, import the user's single-player PK3 files, and verify first launch to an interactive scene, rendering, audio, touch/gamepad input, pause/resume and clean exit. CI compilation and packaging success alone do not prove gameplay compatibility.

## License and attribution

The source distribution preserves 3DRTCW's GPL-3.0 notice, the iortcw copying terms, SDL2's license and GL4ES's license. The separate corresponding-source archive carries the pinned upstream code and OAgin Android/Core patches. Review the final combined distribution and comply with each upstream license before shipping. Game assets remain the user's responsibility.


## Retry diagnostics and source archive safety (2026-12-22)

The latest RTCW-only runner attempt passed the targeted source/regression checks and completed all 813 Ninja actions, linking the six RTCW native targets. It then stopped in the post-build Bash inventory loop because the library-array expression was emitted as a literal string instead of `${LIBRARIES[@]}`. This was a build-script validation defect, not a C/C++ compile or linker error. The loop is corrected. The runner checkout now preserves the RTCW-specific CMake/Ninja cache, and the build script no longer deletes native outputs before configuring and running Ninja; an unchanged source tree therefore uses the incremental cache.

The pinned SDL2 source tree includes two legacy Android Ant-project symlinks. The GPL corresponding-source packager safely dereferences these only when the resolved target stays within the selected SDL2 source tree, rejects cycles and external targets, and writes regular POSIX USTAR entries. Targeted regression tests cover both accepted and rejected link cases.


The corresponding-source asset includes the complete pinned 3DRTCW reference project, including its Gradle wrapper/build metadata and all nested engine/dependency source trees, rather than only selected native-source folders. VCS metadata and prebuilt binary/game-data suffixes are pruned and the staging directory is checked again before archiving.


## Partial upstream Android patch reconciliation

The retry after the native-array correction stopped in source bootstrap, before CMake, because upstream `0002-android-main.patch` includes the Android external-storage block that OAgin deliberately replaces with private, validated game paths. Git's all-or-nothing reverse patch check could not classify that partially overridden patch as already applied. The bootstrap now applies each other pinned upstream patch independently, recognizes fully applied patches, and skips only the overlapping `0002` patch. The OAgin source preparer applies its remaining Android logging and signal-handler changes idempotently while retaining the private game-path implementation. A regression test runs this patcher twice and asserts identical resulting source.

## Android controller and soft-keyboard patch (2026-12-22)

The pinned 3DRTCW patch `0005-pick-game-controller.patch` is not discarded. It addresses Android devices that enumerate virtual uinput/accelerometer joystick devices before physical controllers, and changes SDL text input so the soft keyboard appears only while the console or chat catcher is active. The OAgin preparer reproduces these changes hunk-by-hunk with stable markers and idempotent recognition; a unit test applies the preparation twice and asserts identical source. The upstream patch is skipped by the generic patch loop only because its hunks are now applied by this explicit, testable preparer.

The first job after adding the gamepad patch test exposed a second matching `SDL_StartTextInput()` call in `IN_Frame()` and `IN_Init()`. The preparer now locates the `IN_Init()` function body and modifies only its initialization call. The test asserts that both functions retain exactly one intended call, while the Android soft keyboard is enabled only by the console/chat state check in `IN_Frame()`.


## RTCW regression-test function-boundary correction (2026-12-22)

The follow-up RTCW-only CI run verified that the `IN_Init()` source patch is now scoped correctly, but exposed a test-harness boundary bug: the test searched for the prefix `void IN_Init`, which also occurs in the earlier `IN_InitJoystick()` function and produced an empty `IN_Frame()` slice. The test now locates the complete signatures `void IN_Frame( void )` and `void IN_Init( void *windowData )`, asserts their ordering, and checks the text-input calls within the two separate function bodies. This is a test-only correction; it does not change RTCW engine source, native library outputs, or any other Engine Core. The isolated RTCW build remains pending until this regression run and all native/package verification gates pass.

## Native touch controls and SDL finger-event routing (2026-12-22)

The upstream `0006-touch.patch` is retained without replaying its overlapping `sdl_input.c` hunks. The bootstrap applies its renderer call (`CL_TouchDraw`), header declarations and complete `cl_touch.c` source separately, each with its own idempotency check. The OAgin SDL preparer adds SDL finger down/motion/up routing to `CL_TouchEvent`, updates gamepad presence and calls `CL_TouchFrame` after event processing, and disables SDL's touch-to-mouse emulation so finger gestures are not double-delivered as mouse clicks. The Android touch hint is applied inside `IN_Init()` without changing the console/chat soft-keyboard state machine. The pinned upstream Android CMake source list already compiles `cl_touch.c`; the RTCW target therefore includes the touch implementation in the main game library. Regression coverage applies both gamepad and touch preparations twice and checks the full event/input contract.


## SDL finger-event regression fixture correction (2026-12-22)

The first RTCW-only run after splitting the upstream `0006-touch.patch` reached the targeted test suite but the synthetic `sdl_input.c` fixture used a one-tab `SDL_MOUSEBUTTONDOWN` case label. The pinned upstream `iortcw` input switch uses a three-tab case label, so the touch preparer correctly refused to modify the mismatched fixture. The test fixture now mirrors the upstream indentation and still applies the gamepad and touch preparations twice to verify idempotence. No engine implementation or unrelated Core changed in this test correction.


## Gamepad/touch soft-keyboard patch idempotency correction (2026-12-22)

The next RTCW-only run found that the touch preparer extends the `IN_Init()` soft-keyboard comment, so a second invocation of the earlier gamepad preparer no longer matched its original complete block and wrapped it a second time. The gamepad preparer now also recognizes the stable `OAGIN_RTCW_ANDROID_TOUCH_INPUT` marker as proof that the shared Android initialization wrapper is already present. The regression test now explicitly requires exactly one `#ifndef __ANDROID__` wrapper and one `SDL_StartTextInput()` call in `IN_Init()`, while retaining the separate console/chat runtime call in `IN_Frame()`.

## Combined gamepad and touch patch idempotency correction (2026-12-22)

The latest RTCW-only run passed the archive/source tests but found a cross-patcher ordering defect in the final input test. The touch preparer expands the Android `IN_Init()` text-input branch after the gamepad preparer has inserted its console/chat logic. The second full preparation must recognize the touch marker and preserve the already-expanded block. The gamepad preparer now treats `OAGIN_RTCW_ANDROID_TOUCH_INPUT` as proof that the shared initialization wrapper is present. The regression test continues to run both patchers twice and requires byte-for-byte identical output, exactly one initialization wrapper, and the separate runtime console/chat text-input path.


## Stale generated touch-source cache repair (2026-12-22)

The RTCW-only retry passed source/regression tests but the bootstrap could not classify `SP/code/client/cl_touch.c` as either the original or the exactly-applied new-file hunk. The pinned iortcw commit does not contain this path; it is created only by 3DRTCW's pinned `0006-touch.patch`. The bootstrap now verifies the new-file blob against the pinned `fc4d70f` Git object ID. If it differs, the bootstrap replaces it only when the target is a regular, untracked file carrying the expected 3DRTCW touch-source identity markers. It then applies the file directly from the pinned patch. Tracked files, symlinks, directories and unrecognized content remain fail-closed. The static regression guard covers the blob check and tracked-file protection. No other engine source/cache is touched.


## Bootstrap guard assertion spelling correction (2026-12-22)

The first run with the unified touch-source cache repair passed the gamepad/touch idempotence test but the static bootstrap guard test expected the substring `git ls-files --error-unmatch`. The implementation correctly scopes the command to the iortcw checkout as `git -C "$repository" ls-files --error-unmatch`; only the test expectation was too narrow. The assertion now matches the complete scoped command. No bootstrap behavior or native source changed in this correction.

The tracked-source cache-repair regression check now asserts the exact nested-repository command `git -C "$repository" hash-object "$target"`. This keeps the test tied to the correct iortcw Git working tree rather than accepting a command that would inspect the OAgin root repository.


## RTCW-only shallow checkout (2026-12-22)

The isolated RTCW builder and bootstrap do not use the OAgin root repository's commit history: the Android engine, iortcw, SDL2 and GL4ES sources are fetched and verified independently at fixed full commit IDs. The per-engine workflow now uses `fetch-depth: 1` only for `matrix.id == 'rtcw'`; all other engine jobs retain their previous full-history checkout. This reduces unnecessary root-history transfer without changing any pinned upstream dependency or persistent build cache. A regression test guards the RTCW-only conditional and confirms the RTCW build script does not invoke `git describe` or `git log`.


## Adoption of pre-applied gamepad input cache (2026-12-22)

The RTCW-only run after the upstream `0007-gamepad-menu.patch` staging reached the full bootstrap but the persistent runner cache contained the OAgin `0005` gamepad-selection and console/chat soft-keyboard changes without the later stable marker comments. The patcher now recognizes the already-applied code by checking the complete gamepad selection contract (`SDL_IsGameController(joyIndex)`, `SDL_GameControllerOpen(joyIndex)` and its selected-device diagnostics) and the complete `IN_Frame()` console/chat text-input state machine. Only after those contracts are present does it add the missing markers in their exact function blocks. It does not replay the source modifications or duplicate the SDL text-input wrapper. The regression test removes both markers from an already-patched fixture, reruns the preparer, and verifies that the markers return once while the underlying code and two intended `SDL_StartTextInput()` calls remain singular. This cache compatibility fix does not alter any other Engine Core.


## Gamepad input preparer reconstruction and cache-marker guard (2026-12-22)

The first run after adding the legacy-cache regression fixture exposed a malformed source edit in `patch_android_gamepad_input()` before any native build began. The complete preparer was restored from the previously tested implementation, then the marker-adoption logic was reintroduced as one bounded block before the file write. The adoption path accepts only the full, already-present gamepad-selection code and the complete console/chat text-input state machine; it inserts the missing OAgin markers at their intended locations without replaying the patch. The RTCW test now removes the whole marker lines (including indentation) from a patched fixture, reruns the preparer, and checks that each marker and each functional block occurs exactly once. The RTCW-only build was not considered successful during the syntax-error run.


The first run with the reconstructed preparer passed Python compilation but the legacy-cache regression test exposed one incorrect literal in the recognition contract: the test code had interpreted the C diagnostic string's `\\n` escape as a real newline. The contract now matches the two-character C escape exactly; it does not change the engine source or runtime diagnostics.


## Deterministic recovery of the upstream 0007 gamepad-menu patch (2026-12-22)

The 62nd RTCW-only run passed all 13 targeted regression tests and source checks, then stopped because the pinned `0007-gamepad-menu.patch` was only partially present in the persistent nested iortcw cache. It modifies only `SP/code/sdl/sdl_input.c`, which also receives OAgin's gamepad and touch input adaptations. The bootstrap now restores that one tracked file from the exact pinned iortcw commit before processing 0007, verifies the restored blob against `git rev-parse <pinned-commit>:SP/code/sdl/sdl_input.c`, applies the OAgin Android gamepad/soft-input preparation, and finally applies the complete pinned upstream 0007 patch. The full RTCW preparer then re-applies the SDL touch-event integration idempotently after the upstream patch series. No other iortcw file, engine cache, or Engine Core is reset.


## Deterministic pinned dependency reset before the full upstream patch series (2026-12-22)

The 63rd RTCW-only run passed all 13 targeted tests and successfully applied upstream `0007-gamepad-menu.patch`, but the next pinned `0008-stereo-sbs.patch` conflicted with a partially patched renderer file left in the persistent nested iortcw cache. Because patches `0008` through `0017` share renderer, client, SDL and UI files, the bootstrap now resets the tracked files in the three RTCW dependency repositories (`iortcw`, SDL2 and GL4ES) to their already-verified pinned commits before replaying the patch series. Each reset checks the current HEAD before acting and verifies the resulting HEAD afterward. The operation uses `git reset --hard` only within those pinned RTCW dependency repositories; it does not run `git clean`, remove untracked source bundles, touch the OAgin root tree, or access other Engine Core caches. The 0006 `cl_touch.c` untracked source remains and is validated/restored against its pinned patch blob by the existing narrow helper. The upstream patch sequence is then replayed in order, including OAgin's 0005/0006 adaptations and the staged 0007 application. A targeted regression test enforces reset scope and ordering before the patch loop.


## Private game paths on the pristine iortcw Android host (2026-12-22)

After the dependency reset, the full upstream patch series (0001–0017) applied successfully, but OAgin's private-path preparer still expected a comment anchor introduced by the deliberately skipped upstream `0002-android-main.patch`. The pinned iortcw base source does not contain an Android external-storage block at all; the old anchor existed only after applying 0002. The OAgin preparer now inserts its guard at the unique `CON_Init()` / `Com_Init(commandLine)` boundary in the pristine `SP/code/sys/sys_main.c`. Before engine initialization on Android it requires both `+set fs_basepath` and `+set fs_homepath` in the launch command assembled from argv, which `RtcwLaunchPlan` supplies from the canonical, validated OAgin private profile and save directories. Missing either path fails closed before `Com_Init()`. This preserves the private-profile design without importing or depending on the upstream 0002 external-storage implementation. A new RTCW regression test verifies the guard is idempotent and that the Java launch plan supplies both private path arguments.


The first run with the new private-path launch-guard test reached 14 RTCW tests; 13 passed and the new test failed because its synthetic `sys_main.c` fixture encoded `\\n` and `\\t` as literal backslash sequences rather than actual source line endings/tabs. The fixture has been corrected to emit the exact pinned iortcw `CON_Init( );` and `Com_Init( commandLine );` lines. The production preparer and native C guard were not changed by this test-only fix.


The 66th RTCW-only run passed the 14-test source suite after the private-path guard was introduced, but the subsequent bootstrap called `patch_android_runtime_hunks()` before `patch_android_paths()`. The former correctly required the OAgin private-path marker, which had not yet been inserted on the freshly reset iortcw source. The preparer now establishes the private argv guard first, then applies the remaining 0002 Android logging/signal compatibility hunks. The regression test explicitly checks this order. The existing test fixture was also corrected to use actual source line endings and tabs matching the pinned iortcw `main()` block.


## Strict Android VM module mapping at the initial VM_Create assignment (2026-12-22)

The 67th RTCW-only run passed all 14 targeted tests and all 17 upstream 3DRTCW patch applications, then stopped while inserting OAgin's strict Core SONAME loader in `SP/code/qcommon/vm.c`. The pinned iortcw `VM_Create()` function contains two identical `Q_strncpyz(vm->name, module, sizeof(vm->name))` assignments: the first initializes the VM before the load loop; the second restores the name after a failed QVM attempt. The previous fallback searched the entire file and correctly refused to choose between them. The preparer now locates the actual `VM_Create()` function definition, isolates the function body, and inserts the Android Core loader only after the unique first assignment before the `do` load loop. The later QVM retry assignment remains untouched. The regression fixture now includes both identical copies and verifies the loader's placement between them.


## First verified ARM64 native build and Android library Gradle test task correction (2026-12-22)

The 68th RTCW-only CI run configured the pinned Android NDK toolchain, compiled and linked the complete 100-step ARM64 native target graph, and passed `verify_rtcw_native.py`. The verifier confirmed the exact seven-file ARM64 inventory (`libRTCWSL.so`, `libRTCWGL.so`, `libRTCWMain.so`, `libRTCWCG.so`, `libRTCWQG.so`, `libRTCWUI.so`, `libc++_shared.so`), expected SONAMEs, DT_NEEDED closure, SHA-256 provenance, and 16 KB PT_LOAD alignment. The physical-device gameplay test remains pending.

The enclosing workflow then failed after native verification because `rtcw-runtime` is an Android library module and does not expose `:rtcw-runtime:testReleaseUnitTest`; this was a Gradle task-selection error, not a C/C++ compile or link failure. The post-native host validation now runs the library's `:rtcw-runtime:testDebugUnitTest` task and independently assembles the actual release host AAR with `:rtcw-runtime:assembleRelease`. This preserves unit-test coverage while compiling the exact release artifact. A regression test prevents reintroducing the unavailable release unit-test task.


## Android host unit-test fixture correction (2026-12-22)

The 69th RTCW-only run again built and verified the complete native ARM64 Core successfully, then compiled the Android library host and ran its seven JUnit tests. Six passed; `rejectsCaseCollidingPk3Entries` failed because its fixture used `maps/escape1.bsp` and `MAPS/ASSAULT.BSP`, which are different paths even after case normalization. The fixture now writes `maps/assault.bsp` and `MAPS/ASSAULT.BSP`, making them the same case-insensitive path as intended. The production PK3 validator was not changed; it already lowercases entry paths with `Locale.ROOT` and rejects duplicate normalized names.


## RTCW application Java compilation fixes (2026-12-22)

The 70th RTCW-only run passed all 14 Python integration tests, rebuilt and verified the complete seven-file native ARM64 Core, and passed all seven `rtcw-runtime` JUnit tests. The workflow then compiled the OAgin application sources and found two Java errors in the new staging path. `RtcwGameDataStager.selectFiles()` had placed the `SourceFile<T>` wrapper itself into `StagedFile<T>` instead of its underlying `source` payload; it now returns `source.source`, matching the existing `RtcwGameDataStagerTest` expectation. `MainActivity.launchRtcwProfile()` assigned a `final stageFailure` in both the try and catch paths; it now records the branch result in a temporary local and captures one final value for the asynchronous launch task. These changes do not alter native Core binaries or any other engine.
