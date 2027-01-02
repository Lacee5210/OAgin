# JK2MV Android integration validation — 2026-12-30

## Scope

This record covers the dedicated Jedi Knight II: Jedi Outcast Multiplayer (jko-mp) path implemented on branch feature/jedi-outcast-multiplayer-android. It is deliberately separate from the existing Jedi Academy Multiplayer (jka-mp) OpenJK client.

## Pinned upstream inputs

| Component | Repository | Commit |
|---|---|---|
| JK2MV client | https://github.com/mvdevs/jk2mv | 7d601454c3db68492289d4d4e3dc30bff39e4246 |
| MVSDK modules | https://github.com/mvdevs/mvsdk | 4c7c463638192aead1ff3de8a88cc5de266bf3a2 |

Both pins are recorded in openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json. The bootstrap checks out these exact revisions and runs the Android patcher twice to exercise idempotency.

## Implemented source contracts

- The catalogue and runtime adapter route jko-mp to the shared OpenJK SDL host, but its native client is the dedicated libjk2mvmp.so, not libopenjk_mp.so.
- The Android host preloads the JK2MV game, cgame, UI and menu libraries by their Android SONAMEs before SDL starts the client.
- The JK2MV client uses the existing OAgin SDL2/GL4ES targets, GLES2 context, SDL audio backend, 16 KB linker flags and Android-safe module loading.
- Cross-compiled QVM tools are disabled; the game/cgame/UI libraries are built as native ARM64 shared objects.
- The generated upstream assetsmv.pk3 is packaged as assets/jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3. The Android gate verifies its SHA-256 and copies it into the private Outcast base/assetsmv.pk3 path. This basename is required by JK2MV's menu_patch lookup; a mismatching pre-existing assetsmv.pk3 is not overwritten. It does not replace or bundle commercial game archives.
- The Android runtime gate, native verifier, APK verifier and Core restore helper independently check the source lock, library inventory and/or PK3 SHA-256 as appropriate.
- Build selection is restricted to the openjk engine ID. Other engine Cores are not part of this native build.

## Additional upstream-CMake corrections — 2026-12-30

A source-level audit against the exact pinned JK2MV/MVSDK commits found two upstream defaults that did not match Android loading:

1. MVSDK and JK2MV menu targets explicitly remove the ELF `lib` prefix. OAgin's Android host loads modules with `System.loadLibrary()`, and the patched loader resolves `lib<name>.so`; the patcher now uses the normal Android `lib*.so` prefixes for the JK2MV menu, game, cgame and UI libraries while leaving desktop builds unchanged.
2. With QVM cross-tools disabled, MVSDK does not create `assetsmv2`. JK2MV still added it as a client dependency whenever `BuildMVSDK` was enabled. The patched CMake adds that optional dependency only when the target exists; the Android-native game/cgame/UI libraries and the required GPL `assetsmv.pk3` remain enabled.

The CMake configure gate now checks the actual output SONAMEs for `libjk2mvmp.so`, `libjk2mvmenu_arm64.so`, `libjk2mpgame_arm64.so`, `libcgame_arm64.so` and `libui_arm64.so`, not only the target names. The native ELF verifier additionally requires `GLOBAL DEFAULT vmMain` and `dllEntry` exports in the four JK2MV modules and `GLOBAL DEFAULT SDL_main` in the client before it writes a successful native manifest. A failed symbol check therefore cannot leave a stale success attestation.

## Automated checks prepared

| Check | Expected assertion |
|---|---|
| JK2MV source bootstrap | exact commits; second patcher run is idempotent |
| CMake configure/generate | ARM64 architecture; JK2MV client/menu/game/cgame/UI targets; no QVM build tools |
| Asset generation | assetsmv.pk3 target creates a non-empty, valid ZIP/PK3 |
| Link metadata | 16 KB linker flag and shared OAgin native output directory |
| Native verifier | 19 ELF64/AArch64/ET_DYN libraries; 16 KB PT_LOAD alignment; complete DT_NEEDED closure; JK2MV vmMain/dllEntry GLOBAL DEFAULT exports; source and asset provenance |
| Core restore helper | accepts only the expected JK2MV asset/source-lock paths and rechecks hashes |
| APK verifier | 19 exact libraries, hashes, source lock, JK2MV PK3, DEX host classes, no commercial game data, 16 KB ZIP alignment |
| Regression suite | separate jko-mp route and fail-closed asset checks |

## Execution status

**The isolated Android ARM64 build has been executed through workflow #486, but it has not completed successfully.** The 668-test regression gate, exact JK2MV/MVSDK source bootstrap, repeated patcher pass, Android SDK/NDK setup, CMake target/link checks and `assetsmv.pk3` generation passed. The previous OpenAL selector issue at `src/client/snd_dma.cpp:967` is fixed: the new run compiled past it. Native compilation then stopped at `libs/mp3/towave.c:145` because the Android NDK defines `__linux__` but does not provide the desktop OSS header `sys/soundcard.h`. The current source patch excludes only this OSS-only include block on Android; the MP3 decoder and SDL audio backend remain enabled. No complete 19-library bundle, verified Core release or APK was produced.

- No verified JK2MV Android Core release or APK is claimed.
- No physical Android device or JK2MV server-browser/networking test is claimed.
- jko-mp remains blocked by fail-closed native inventory/provenance checks until a subsequent isolated OpenJK build and artifact verification succeed.

## CI recovery — 2026-12-30

The first isolated run, [workflow #468](https://github.com/Lacee5210/OAgin/actions/runs/52796016756), stopped in the repository-wide regression suite before Android native compilation. The QVM dependency patch itself was not the failing step. The five test failures were stale expectations left behind by the newly integrated JK2MV path: the old 14-library OpenJK inventory, a hard-coded asset path expression, an obsolete Core SHA-256 diagnostic string, an outdated build-matrix reason, and a catalogue-only descriptor expectation.

Commit [5216702](https://github.com/Lacee5210/OAgin/commit/5216702086e2881b93c695eea67d486f6fa1bb81) updates those expectations to the current 19-library inventory, explicit assetPath contract, current verifier message and build marker, and the real OpenJkRuntimeAdapter / supported-game list. The runtime now forms the JK2MV packaged asset path once and opens that exact path; this does not change the required APK asset name or private-profile destination (base/assetsmv.pk3).

The follow-up [isolated OpenJK ARM64 run #469](https://github.com/Lacee5210/OAgin/actions/runs/52802111664) selected only openjk, completed checkout and toolchain preparation, then ran 668 regression tests. It exposed one stale source-lock assertion (`${key}` versus the Python `{key}` f-string), corrected in commit [15a35fd](https://github.com/Lacee5210/OAgin/commit/15a35fd6ee8b13b28674c2628eb3d35d87edbb02).

The next [isolated OpenJK ARM64 run #470](https://github.com/Lacee5210/OAgin/actions/runs/52802537306) passed all 668 tests, prepared the NDK and reached JK2MV source bootstrap. It then failed because the prefix patcher matched each `set_target_properties(... PREFIX "")` command without the trailing upstream inline comment, while the actual pinned JK2MV/MVSDK files contain that comment. No native libraries or Core artifact were produced. This is corrected by matching the full four source lines, with regression assertions. Re-run the isolated OpenJK build and update this record with its final artifact hashes; device validation remains pending.


The [isolated OpenJK ARM64 run #471](https://github.com/Lacee5210/OAgin/actions/runs/52803158911) confirmed that the full upstream-comment anchors work, then exposed a duplicate legacy menu-prefix rewrite later in the same patcher. The follow-up cleanup removes that second transformation and its stale marker check: the single MODULE_PREFIX rule owns the JK2MV menu prefix behavior, and the regression test asserts that no separate MENU_PREFIX pass remains. The persistent-workspace run must verify the patcher's second-pass idempotency.

## Device acceptance after the build

When a verified APK is available, test Jedi Outcast MP separately from both Outcast SP and Academy MP: launch/menu, server browser, LAN and Internet discovery, direct-address connection, disconnect/reconnect, protocol compatibility, touch/gamepad/mouse input, audio, suspend/resume and process recreation. Record device model, Android build, tested game-data version, server version, date and logs before setting any device-verification flag.

## Patcher marker contract — 2026-12-30

Run #472 (workflow https://github.com/Lacee5210/OAgin/actions/runs/52803601307) completed the OpenJK patch stage but failed the JK2MV patcher's final verification because several idempotency marker identifiers were passed to the helper without being embedded in the resulting source: the shared-client CMake rewrite was the first reported mismatch. The same defect affected the SDL audio header, SDL main include, fork-crash guard, MVSDK QVM option and three MVSDK module-prefix rewrites. The patcher now requires every replacement/injected block to contain its marker and embeds each marker as a valid C/C++ or CMake comment. Regression checks cover the marker-bearing replacement contract. This is necessary for the bootstrap's second patcher invocation to be genuinely idempotent rather than silently accepting unmarked source edits.

## Persistent-runner source reset — 2026-12-30

The JK2MV patcher now validates that every replacement and injected block contains its own idempotency marker before it changes a file. Marker comments are included in the output for the MVSDK QVM option, SDL audio header, SDL main include, no-fork crash logger guard, shared-client CMake target and each MVSDK game/cgame/UI prefix patch. Regression checks cover these marker-bearing blocks. The bootstrap now runs git reset --hard against the exact locked commit for both JK2MV and MVSDK immediately after checkout, and verifies that tracked source files are clean before patching. This prevents a failed earlier attempt on the persistent self-hosted runner from leaving partially patched tracked sources that poison a later build. Untracked data and build caches are not broadly cleaned by this reset.

The helper's skip order is deliberate: it first returns when the same marker is already present, then validates that a genuinely new replacement/injection carries that marker. This supports the repeated QVM dependency callsite and the second idempotency pass without weakening marker verification.

The regression test now checks the marker-helper ordering structurally (existing marker short-circuit before new-block validation) and checks the concrete source-comment markers without relying on escaped newline literals.

The #477 attempt stopped during the pre-build checks because the new marker-validation helper contained an unterminated f-string. The missing closing quotes in both helper error messages have been corrected, and the JK2MV integration regression now compiles the entire patcher source with Python's compile() before validating patch anchors and marker contracts.

The #478 runner log showed that the parent JK2MV checkout's clean-status check included the separately pinned MVSDK submodule gitlink. That nested gitlink is intentionally checked out and reset at the independently locked MVSDK SHA, so it may differ from the upstream JK2MV commit's recorded gitlink even when all other JK2MV tracked paths are clean. The parent clean-status assertion now excludes only `src/mvsdk`; the child MVSDK checkout is still independently reset and checked for cleanliness. No other tracked JK2MV paths are ignored.

## JK2MV configure target architecture — 2026-12-30

Run #479 (workflow https://github.com/Lacee5210/OAgin/actions/runs/52805994705) passed the 668 regression checks, the source bootstrap (both JK2MV patch passes), and the dedicated Android NDK setup. The CMake source-graph gate then exposed an architecture-variable mismatch: JK2MV caches its own `SystemProcessor` variable from `CMAKE_SYSTEM_PROCESSOR` at project configuration time. In the host-side stub configure, CMake retained the runner's `amd64` host value despite the attempted `CMAKE_SYSTEM_PROCESSOR=aarch64` cache argument, so the generated SDK target name was `jk2mvmenu_amd64` instead of the required ARM64 `jk2mvmenu_arm64`. The gate now explicitly passes `-DSystemProcessor=arm64` as the upstream project override. This does not change the real Android Gradle/NDK cross-compile; it makes the host-side source graph verification generate the intended Android/ARM64 target names. A regression assertion covers this exact CMake option.

## MVSDK generated setup header for the standalone menu target — 2026-12-30

The isolated [OpenJK ARM64 run #480](https://github.com/Lacee5210/OAgin/actions/runs/52806571339) passed all 668 regression checks, the source bootstrap (both patcher passes), the Android NDK setup and the CMake source-graph/link-metadata gate. The native build then reached 1,474 of 1,722 Ninja actions before the standalone `jk2mvmenu_arm64` target failed to compile `mvsdk/code/ui/ui_main.c` because `mvsdk_setup.h` was not on that target's include path.

The pinned MVSDK generates this header from `code/mvsdk_setup.h.in` to `${CMAKE_BINARY_DIR}/mvsdk_setup.h` in its `code/CMakeLists.txt`. Its own game/cgame/UI targets inherit `MVGLOBALIncludeDirs`, which is extended with the binary directory inside the MVSDK subdirectory; however, JK2MV separately compiles the menu sources in its parent `src/CMakeLists.txt` with `MVMENUIncludeDirs` and did not inherit that generated-header directory. The Android patch now appends the top-level `CMAKE_BINARY_DIR` to `MVMENUIncludeDirs` under `if(ANDROID)`, marked by `OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE`. Desktop include behavior is unchanged.

The CMake source gate now asserts that this patch is present and that the generated `mvsdk_setup.h` exists after configuration. The next isolated run must still compile the full ARM64 native set, pass ELF/export/16-KB alignment checks, package and verify the Core APK, and publish its artifact hashes before the port can be called built. Device-side launch and multiplayer-session acceptance remain a separate pending check.

## JK2MV bundled minizip/mongoose include roots — 2026-12-30

The follow-up [OpenJK ARM64 run #481](https://github.com/Lacee5210/OAgin/actions/runs/52807584611) passed the updated regression and generated-MVSDK-header checks. The `mvsdk_setup.h` failure from #480 is gone. Compilation then reported missing `unzip.h` in `src/qcommon/files.cpp` and missing `mongoose.h` in `src/qcommon/net_http.cpp`. Both files do exist in the exact pinned JK2MV source tree: `libs/minizip/include/minizip/unzip.h` and `libs/mongoose/include/mongoose.h`.

The pinned JK2MV `libs/minizip/CMakeLists.txt` and `libs/mongoose/CMakeLists.txt` export their include roots using `CMAKE_SOURCE_DIR`. Because JK2MV is added as a subdirectory below OpenJK, this resolves to the parent OpenJK source root (which has a different `lib/` tree), not to JK2MV's own `libs/` folder. The patcher now rebases those two exports to each dependency's `CMAKE_CURRENT_SOURCE_DIR`, using separate idempotency markers. The CMake source gate enables `CMAKE_EXPORT_COMPILE_COMMANDS` and checks that the generated compile database actually contains both pinned JK2MV include roots; regression tests also verify the patcher markers and path expressions. This fixes the upstream nested-project path bug without copying vendored code or modifying unrelated engines.

The next isolated ARM64 build must confirm that the JK2MV client now compiles past `files.cpp` and `net_http.cpp`, then complete the remaining native objects, ELF verification, artifact staging and Core APK packaging.

## CMake compile database validation shell continuation — 2026-12-30

The follow-up [OpenJK ARM64 run #482](https://github.com/Lacee5210/OAgin/actions/runs/52808707623) passed checkout/LFS, runner preparation, source bootstrap and the full regression tests. The CMake source-gate script then stopped after configuration because the newly added `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON` line had been inserted without the shell line-continuation backslash after `-DCMAKE_BUILD_TYPE=Release`; the shell therefore tried to execute the option as a separate command. The configure argument continuation is corrected and the regression now asserts the backslash as an individual line entry. The next run will verify the generated compile database contains the pinned JK2MV minizip and mongoose include directories before proceeding to native compilation.

## JK2MV image-library include roots — 2026-12-30

The isolated [OpenJK ARM64 run #483](https://github.com/Lacee5210/OAgin/actions/runs/52809248023) passed the full regression suite, JK2MV/MVSDK source reset and both patcher passes. The generated-header fix also held: the menu target progressed past `mvsdk_setup.h`. The minizip and mongoose headers were now found correctly, confirming the two dependency path rebases. The build reached 1,614 of 1,722 native actions before the renderer failed on `jpeglib.h` in `src/renderer/tr_image.cpp`.

Review of all five pinned JK2MV `libs/*/CMakeLists.txt` files showed the same nested-project path export pattern in JPEG, libpng and zlib: each exported a `CMAKE_SOURCE_DIR/libs/...` include path to its parent, which resolves to OpenJK when JK2MV is a subdirectory. The patcher now rebases all three exports to the respective `CMAKE_CURRENT_SOURCE_DIR/include` path and embeds unique idempotency markers. The CMake source gate verifies all five library CMake markers and checks the actual generated compile database for the minizip, mongoose, JPEG, libpng and zlib include roots. Regression tests cover the added marker/path contract. This closes the whole pinned bundled-library include-root issue rather than fixing only the first missing header encountered.

## Android SDL audio software-mixer guard — 2026-12-30

The isolated [OpenJK ARM64 run #484](https://github.com/Lacee5210/OAgin/actions/runs/52810179393) passed checkout/LFS, all source and regression checks, the pinned JK2MV/MVSDK bootstrap and both patcher passes, Android SDK/NDK setup, the OpenJK/JK2MV CMake target graph, 16 KB link metadata and generation of the 1,528,129-byte valid JK2MV menu PK3. Native compilation reached the JK2MV client sound sources and failed at `src/client/snd_dma.cpp:967` because `S_CheckChannelStomp()` referenced `s_UseOpenAL` outside an `#ifdef USE_OPENAL` block. On Android, OAgin intentionally disables OpenAL and compiles the existing SDL audio backend, so this symbol is not declared. The patcher now surrounds only the `!s_UseOpenAL` selector with `#ifdef USE_OPENAL` / `#endif`; the channel-equality check remains unconditional when OpenAL is absent, preserving the software mixer behavior. Desktop builds retain their original OpenAL-dependent condition. A regression assertion and patcher idempotency marker cover this exact change. The subsequent isolated ARM64 build must recompile the JK2MV audio object and continue through all native targets, ELF/symbol/16 KB checks, Core packaging and APK verification.

Patch review note: the fallback's Python source literals use single escape sequences for tab/newline so that the patch helper matches the actual upstream tab and line endings. The regression test checks those raw source spellings as well as the marker, preventing a literal-backslash mismatch from reaching the native build.

## Android MP3 decoder OSS include guard — 2026-12-30

The isolated [OpenJK ARM64 run #486](https://github.com/Lacee5210/OAgin/actions/runs/52823689051) passed checkout/LFS, all source/regression tests, the JK2MV/MVSDK source reset and both patcher passes, Android SDK/NDK setup, CMake target/link validation and menu-PK3 generation. The corrected `s_UseOpenAL` selector also compiled successfully; the build progressed to 1,661 of 1,722 native actions. It then failed in the pinned JK2MV MP3 helper `libs/mp3/towave.c:145` because the file wraps Linux OSS headers in `#ifdef __linux__`, while the Android NDK also defines `__linux__` but does not ship `sys/soundcard.h`. No OSS calls or symbols are used elsewhere in this MP3 helper. The patcher now narrows this include guard to `defined(__linux__) && !defined(__ANDROID__)`, keeping desktop OSS includes intact and excluding only the unsupported OSS headers from Android. JK2MV's MP3 decoder remains part of the client and the SDL audio backend is unchanged. The source patch has a unique marker and regression coverage. The next isolated run must pass this object and complete the remaining native targets, symbol/ELF/16 KB checks, Core packaging and APK verification.

## Native verifier stale menu-prefix marker — 2026-12-30

The isolated [OpenJK ARM64 run #487](https://github.com/Lacee5210/OAgin/actions/runs/52835606242) passed all 668 source/regression tests, the pinned JK2MV/MVSDK bootstrap and both patcher passes, Android SDK/NDK setup, CMake/source checks and generated the valid 1,528,129-byte `assetsmv.pk3`. Crucially, the full Gradle/NDK native build completed successfully. The ELF verifier then confirmed GLOBAL DEFAULT `vmMain` and `dllEntry` exports for `libjk2mpgame_arm64.so`, `libcgame_arm64.so`, `libui_arm64.so`, and `libjk2mvmenu_arm64.so`, and confirmed the `SDL_main` export from `libjk2mvmp.so`. The job failed only in its final source-provenance check because `scripts/verify_openjk_native.sh` still required the removed `OAGIN_ANDROID_NATIVE_PORT_MENU_PREFIX` marker in `src/CMakeLists.txt`. The current patch intentionally consolidated this into `OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX`; the stale verifier expectation is removed and a regression now asserts that the verifier requires the current marker and rejects the obsolete one. Because the verifier exited early, the exact 19-library inventory, ELF/dependency closure, 16 KB alignment audit, Core provenance packaging and Release artifact were not completed or published. The next isolated run must repeat the native build, pass all post-build verification, and then package/publish the OpenJK Core and combine the APK.


## Successful OpenJK + JK2MV ARM64 native Core — workflow #488

The isolated [workflow #488](https://github.com/Lacee5210/OAgin/actions/runs/52837755299) completed successfully for the single selected engine `openjk` on commit `2e5022e32844f535acde857832a795a62cd55278`. All 668 repository source/regression tests passed. The Android Gradle/CMake native build completed successfully, followed by the post-build verifier.

The verifier accepted the exact 19-library ARM64 inventory:
`libGL.so`, `libOJK2.so`, `libc++_shared.so`, `libcgame.so`, `libcgame_arm64.so`, `libjagame.so`, `libjampgame.so`, `libjk2mpgame_arm64.so`, `libjk2mvmenu_arm64.so`, `libjk2mvmp.so`, `libjospgame.so`, `libopenjk_mp.so`, `libopenjk_sp.so`, `libopenjo_sp.so`, `librd-vanilla.so`, `librdjosp-vanilla.so`, `librdsp-vanilla.so`, `libui.so`, and `libui_arm64.so`. Each was verified as little-endian ELF64/AArch64 ET_DYN with 16 KB PT_LOAD alignment. The complete native `DT_NEEDED` dependency closure passed. The dedicated JK2MV game, cgame, UI and menu modules exported GLOBAL DEFAULT `vmMain` and `dllEntry`; `libjk2mvmp.so` exported GLOBAL DEFAULT `SDL_main`. Native runtime inventory and source provenance were recorded in the packaged Core. The generated JK2MV menu/compatibility PK3 passed ZIP integrity validation and the release kept commercial Jedi game data out of the bundle.

The native Core was published successfully as prerelease [`oagin-engine-openjk-52837755299`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-52837755299). Its archive is `OAgin-ARM64-openjk-52837755299.tar.gz` (50,056,318 bytes), SHA-256:

`5672907e3ae7117242fcf884319dfd3654d6366cd59c7ceff89a62276f85ed6e`

The matching `.sha256` file was also uploaded. The publish job re-verified the persisted archive checksum before uploading and removed the temporary runner-side archive only after successful publication.

**Scope boundary:** the per-engine workflow intentionally deferred application packaging; the combined ARM64 APK job was skipped. This result certifies the native OpenJK/JK2MV Core and its Release asset, not a new combined APK or a physical-device launch. APK assembly and on-device multiplayer validation remain separate follow-up checks.

## Reusing verified JK2MV Core in the next application APK — 2026-12-31

The #488 native Core was successfully published, but that native-only workflow intentionally skipped the combined APK job. The previous installed app build `0.5.126-debug` therefore still showed `jko-mp` as catalogue-only because its packaged OpenJK runtime manifest was the fail-closed source template. The package-only configuration now updates the OpenJK artifact run ID to `52837755299`, selects `engine=package`, and enables the verified-runtime packaging workflow on `feature/jedi-outcast-multiplayer-android`. That workflow validates every required existing Core job, downloads the immutable Releases, restores the #488 OpenJK manifest/native bundle/JK2MV PK3/source lock, and builds app version `0.5.127` without executing any engine native compiler. A dedicated non-latest prerelease publication step makes the verified debug APK available after all APK verifiers pass. Device validation remains required; no physical-device gameplay claim is made by CI.

## Package selector regression recovery — 2026-12-31

The first package-only run [#52960454549](https://github.com/Lacee5210/OAgin/actions/runs/52960454549) successfully validated all thirteen immutable Engine Core build jobs, but its source regression suite caught six stale release-contract expectations: five still pinned the old OAgin `0.5.126` / versionCode `134`, and the Q4/BFG package-request token no longer carried the Quake 4 run ID after the Jedi Outcast package request was added. These tests are updated to the new `0.5.127` / versionCode `135` release, and the package request retains the Q4, BFG and new OpenJK build IDs. No Core build was started by the package-only workflow.

The next package-only attempt [#1413](https://github.com/Lacee5210/OAgin/actions/runs/52961471205) passed 668 of 669 source regressions and exposed one remaining stale assertion in `tests/test_oagin_terminal_theme.py`: the display-name test had been moved to versionName 0.5.127 but still expected versionCode 134. That final expectation is now updated to 135. The APK job had not yet restored native artifacts or run Gradle in #1413; no engine rebuild occurred.

## JK2MV host routing unit-test correction — 2026-12-31

The package-only workflow [#52962090344](https://github.com/Lacee5210/OAgin/actions/runs/52962090344) restored all thirteen immutable ARM64 Core Releases, verified their provenance, unified the shared C++ runtime, passed the complete 669-test repository suite, and passed the global native-library matrix and SHA-256 attestation. The Gradle application build then reached `:app:testDebugUnitTest` and failed one stale Java unit test: `GameCatalogTest.registersOpenJkAsConcreteButFailClosedAdapterForBothJediGames` still asserted that `OpenJkRuntimeAdapter` must not support `jko-mp` and that an obsolete `openjk-jko-mp` metadata descriptor exists. The current catalog correctly routes `jko-mp` to engine ID `openjk`; `OpenJkRuntimeSpec` and `OpenJkRuntimeAdapter` support the dedicated `jk2mv-mp` client through the shared SDL host. The test now verifies this direct engine route, checks that the obsolete metadata-only alias is absent, and separately confirms that the adapter remains fail-closed until the attested Core manifest/native libraries are present. No native engine build was executed in this package-only attempt.


## Combined OAgin 0.5.127 APK — workflow #1415 successful

The package-only [workflow #1415](https://github.com/Lacee5210/OAgin/actions/runs/52964849346) completed with `success` on commit `0396ca9c01c6b304810f0fe11202de5db4ed5b61`. It reused the immutable OpenJK/JK2MV Core from native workflow #488 and the other existing verified Engine Core Releases; no engine-native compiler was rerun. The package selector validated all 13 independently built Core jobs. The clean-source suite passed all 669 tests, the Quake 4 host unit tests passed, and the Gradle app unit-test / assemble tasks completed successfully.

The packaging run restored the 19 OpenJK/JK2MV ARM64 libraries, pinned JK2MV/MVSDK source revisions and generated menu/compatibility PK3. The final APK contains 57 declared ARM64 native libraries across the combined runtimes. APK verification passed the exact native-manifest SHA-256 inventories, no-undeclared/no-non-ARM64 library checks, 16 KB native-library ZIP alignment, Jedi Outcast SP/MP and Jedi Academy SP/MP DEX/SDL host checks, exact JK2MV/MVSDK source/PK3 provenance checks, and explicit exclusion of commercial Jedi PK3 game data. Core Host SDK ABI v1 example compilation and its AArch64/16 KB/export checks passed.

The resulting app is `0.5.127-debug`, versionCode `135`. The branch-specific non-latest prerelease candidate is published at [`oagin-apk-rc-jedi-outcast-mp-52964849346`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-52964849346). APK asset: `OAgin-v0.5.127-Android-ARM64-debug.apk` (220,281,923 bytes). SHA-256:

`3b8a000b69fbc441aa78ed883691a47755991b602446b9b5f942dc87f0465a90`

The matching `.sha256` sidecar is included in the Release. The stable/latest OAgin release was not changed.

**Device acceptance remains separate:** the new APK must be installed over the previous `0.5.126-debug` build and exercised on the target Android device. Confirm that `jko-mp` is no longer catalogue-only, that the JK2MV menu and server browser open, that a multiplayer server can be joined, and that controls, audio, pause/resume and repeated launch work. Jedi Outcast single-player and Jedi Academy single-player/multiplayer should also be regression-checked. Until these physical-device checks are complete, the runtime status remains `NATIVE BUILD VERIFIED / DEVICE TEST PENDING`, not device-tested.


## First GL4ES hotfix attempt — coverage gap found by device retest — 2026-12-31

The OAgin 0.5.127/0.5.128 device screenshot shows the renderer fatal message `bad getprocaddress`. The first source investigation correctly identified the optional `GL_EXT_compiled_vertex_array` entry points as a likely failure point, but it incorrectly treated OpenJK's `codemp/rd-vanilla/tr_init.cpp` as the dedicated JK2MV Multiplayer renderer.

That assumption was wrong: `jko-mp` enters the separately pinned JK2MV client built from `openjk-runtime/src/main/jni/JK2MV`, not OpenJK's `codemp` renderer. The OpenJK-only hotfix updated the OpenJK SP / OpenJK MP renderer sources and `OpenJK/shared/sdl/sdl_window.cpp`, but the original `tools/patch_jk2mv_android.py` did not patch either of the independent JK2MV files:
- `src/sdl/sdl_window.cpp` — `WIN_GL_GetProcAddress()` returned only `SDL_GL_GetProcAddress(proc)`, bypassing the GL4ES generated extension aliases.
- `src/renderer/tr_init.cpp` — missing `glLockArraysEXT` or `glUnlockArraysEXT` still called `Com_Error(ERR_FATAL, "bad getprocaddress")`.

The uploaded `oagin.log` from 2026-12-31 18:12 confirms that the Activity, native library plan, SDL host and client entry point succeeded: `libjk2mvmp.so` was loaded and `SDL_main` was entered. The remaining crash is downstream in the standalone JK2MV renderer, consistent with the screenshot. The successful OpenJK Core workflow #492 and package-only workflow #1418 therefore did **not** establish that the dedicated JK2MV renderer fix was present; #493 was a no-native-build handoff and #1418 reused the already published Core.

### CI regression expectation correction — 2026-12-31

The first source/regression pass for commit `2e1fcb1` completed 672 tests and exposed one stale assertion in the unrelated RTCW Core-preservation test. Its expected OpenJK matrix reason still named the previous JK2MV-only integration revision. The test now checks the current OpenJK-only GL4ES resolver/renderer-fallback selection reason. This changes only the test expectation; the RTCW Core Release reference and all published engine artifacts remain unchanged.


## Verified OpenJK/JK2MV Core hotfix build — 2026-12-31

The isolated [OpenJK build workflow #52977733793](https://github.com/Lacee5210/OAgin/actions/runs/52977733793) completed successfully from source commit `f43d5b0b4fb1d1bdec11a7bdd52c649fb917db93`. All 672 repository tests passed. The clean dependency bootstrap applied the GL4ES private-library/procedure resolver and Android-only optional compiled-vertex-array fallback inside the OpenJK source tree (OpenJK SP and its `codemp` MP renderer). It did not patch the separately checked-out JK2MV `src/sdl/sdl_window.cpp` or `src/renderer/tr_init.cpp`; the successful build verified compilation and the 19-library ABI/inventory, but it did not remove the `jko-mp` device startup failure.

The dedicated JK2MV client, four VM/menu modules and OpenJK SP/MP sets built successfully. All 19 native engine libraries passed ELF64/AArch64, ET_DYN and 16 KB PT_LOAD checks; the complete DT_NEEDED closure passed; JK2MV `vmMain`/`dllEntry` and client `SDL_main` exports passed. The generated JK2MV menu/compatibility PK3 was 1,528,129 bytes and passed ZIP validation. The verified Core Release is [oagin-engine-openjk-52977733793](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-52977733793). Its archive `OAgin-ARM64-openjk-52977733793.tar.gz` is 50,053,805 bytes.

**Device status remains pending:** the fixed APK must still be installed and tested on the target phone. Successful native compilation and static verification do not yet establish that the game opens, renders and connects to an actual multiplayer server.

## Dedicated JK2MV renderer correction — 2026-12-31

The pinned JK2MV patcher now modifies the actual client sources rather than assuming OpenJK's SDL / renderer files are shared:

- Its own `src/sdl/sdl_window.cpp` now opens the app-private `$OAGIN_OPENJK_NATIVE_LIB_DIR/libGL.so` before the SONAME fallback and resolves extension aliases via GL4ES `gl4es_GetProcAddress()` before direct `dlsym` or SDL fallback.
- Its own `src/renderer/tr_init.cpp` now disables both compiled-vertex-array pointers and continues with the already-supported legacy vertex-submission path on Android when either optional pointer is unavailable. Desktop behavior remains unchanged and retains the original fatal diagnostic.
- The bootstrap still checks out the two exact pinned upstream revisions and runs the patcher twice. New source markers are checked by the patcher, repository regressions and `scripts/verify_openjk_native.sh`; an incomplete JK2MV patch can no longer produce a successful native provenance manifest.

The next isolated native build selects **only** `engine=openjk` because that Core includes `libjk2mvmp.so` and the JK2MV modules. Every other verified Engine Core Release remains unchanged. App package target: **0.5.129 / versionCode 137**. Source verification, isolated Core build, package-only APK verification and physical-device retest are pending; no device success is claimed yet.


## Verified standalone JK2MV fix and OpenJK Core Release — 2026-12-31

The follow-up isolated build [workflow #499](https://github.com/Lacee5210/OAgin/actions/runs/53008205206) ran from source commit `c0fe5e139fb9bdcec5cca2de2d7a74f5d12478fb`. The source/bootstrap and regression gate passed **673/673 tests**. The build log confirms that the standalone JK2MV Android patch was applied twice and passed the idempotency check; both `src/sdl/sdl_window.cpp` and `src/renderer/tr_init.cpp` were patched in the separately pinned JK2MV source tree.

The OpenJK/JK2MV ARM64 native build completed successfully. Verification confirmed the JK2MV menu/game VM `vmMain` and `dllEntry` exports, client `SDL_main` entry point, complete native `DT_NEEDED` dependency closure, native runtime inventory and provenance. The generated JK2MV compatibility/menu PK3 passed ZIP validation. The selected engine matrix contained only `engine=openjk`; all other twelve verified Engine Core Releases were reused and no other engine was rebuilt.

The new verified Core is published as [`oagin-engine-openjk-53008205206`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53008205206). Its ARM64 archive is `OAgin-ARM64-openjk-53008205206.tar.gz` (50,050,813 bytes), SHA-256:

`75f2c92f3f7d0718c62936bbe98aa12f7044fda334519375c49185337637e9bf`

The artifact-run manifest selects Core run `53008205206`, and package workflow [#1426](https://github.com/Lacee5210/OAgin/actions/runs/53009038406) completed successfully in **package-only** mode. All thirteen verified Engine Core Releases were restored; no engine was rebuilt during APK packaging. The clean-source suite passed **673 tests** (2 skipped). The combined package passed the fourteen-runtime SHA-256 inventory, ARM64/ELF and dependency-closure checks, 16 KB ELF/PT_LOAD and APK ZIP-alignment checks, Android manifest/version checks, and the Jedi Outcast SP/MP/Jedi Academy SP/MP host-presence checks.

The published OAgin **0.5.129 / versionCode 137** integration candidate is [`oagin-apk-rc-jedi-outcast-mp-53009038406`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-53009038406). APK: `OAgin-v0.5.129-Android-ARM64-debug.apk` (220,284,471 bytes), SHA-256:

`80f1ebf41bd38eae617f5a9310b58112ee860d46bc4a06854574cf1924a780d1`

Download: [OAgin-v0.5.129-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53009038406/OAgin-v0.5.129-Android-ARM64-debug.apk). Checksum sidecar: [OAgin-v0.5.129-Android-ARM64-debug.apk.sha256](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53009038406/OAgin-v0.5.129-Android-ARM64-debug.apk.sha256). The candidate is a prerelease; the stable/latest release was not changed.

**Physical-device validation remains pending:** the APK has not yet been confirmed on the target phone. Install this build and test the Jedi Outcast Multiplayer entry, menu, server browser and a real server join, then controls, audio, pause/resume and relaunch. Until that is done, the fix is source-, native-Core- and APK-verified, but not physical-device-verified.


## Legacy installed JK2MV menu PK3 compatibility repair — 2026-12-31

### Device evidence and root cause

The 2026-12-31 device log shows that the Outcast Multiplayer Java launch gate rejects the existing private `base/assetsmv.pk3` before invoking the JK2MV native client. The same log shows Outcast single-player reaching the native `SDL_main` entry point, while repeated `jko-mp` attempts stop at `OPENJK_GATE_REJECTED` with the screen message:

`A korábban telepített JK2MV kiegészítőcsomag sérült vagy eltér a hitelesített buildtől; nem írom felül.`

This is separate from the earlier renderer `bad getprocaddress` issue, which was corrected in the verified OpenJK/JK2MV Core. The current gate compared the complete ZIP-container SHA-256 of the installed OAgin-generated menu PK3 with the current APK asset. A harmless difference in ZIP timestamps, compression level or central-directory ordering can change that hash without changing a single uncompressed menu file. Therefore an older OAgin-generated `assetsmv.pk3` could be rejected even when its actual file payload was identical.

The error does **not** establish that the legally purchased commercial Jedi Outcast archives are invalid. The commercial `assets0.pk3`, `assets1.pk3` and imported game data are separate from this OAgin-generated JK2MV menu/compatibility add-on. The repair does not rewrite, delete or repackage commercial game archives.

### Safe migration behavior

`Jk2MvPk3Content.hasSamePayload(existing, authenticated)` compares the exact entry path set and SHA-256 of every uncompressed file inside both PK3 ZIP containers. ZIP timestamps, compression level and entry ordering are ignored. It enforces safe relative entry paths, rejects case-insensitive duplicate entries and bounds inspection to 8,192 file entries and 64 MiB uncompressed data.

When the existing `base/assetsmv.pk3` differs at the ZIP-byte level but all internal paths and uncompressed bytes match the authenticated current OAgin PK3, the app installs the authenticated package by same-directory atomic rename and emits `OPENJK_JK2MV_ASSETS_REFRESHED`. This is a safe format/container refresh, not a game-data overwrite.

If any file path or uncompressed content differs, the archive is malformed, contains unsafe/duplicate paths or exceeds the comparison limits, the current file is preserved. The app emits `OPENJK_JK2MV_ASSETS_CONFLICT` and reports that the existing file was left untouched. This fail-closed behavior protects different user/mod PK3 files. It does not silently replace arbitrary content.

### Regression and build status

Five Android/JUnit cases cover equivalent payload with changed ZIP metadata, changed file content, extra/missing entries, duplicate case-insensitive paths and malformed archives. The package workflow now explicitly runs `:app:testDebugUnitTest` before restoring the 13 immutable Engine Core releases or assembling the APK. The source regression also checks the workflow step and the preserve/atomic-refresh branches.

The app target is **OAgin 0.5.130 / versionCode 138**. The previously verified OpenJK/JK2MV Core remains unchanged and is reused. The package matrix selects only `engine=package`; no engine Core is to be rebuilt for this Java/host compatibility repair.

The first 0.5.130 source-regression run reported two failures caused only by stale assertions expecting versionCode 137. Both expectations were corrected to 138 in commit `eb088e7`. The current package run is [#1434](https://github.com/Lacee5210/OAgin/actions/runs/53024732177); at the time of this documentation update its artifact-selection job succeeded, while the self-hosted APK job was queued. The APK, explicit JUnit run and physical-device retest are not yet claimed as complete.

### Device acceptance still required

After the 0.5.130 integration candidate is built, install it over the existing installation/profile that reproduces the error. Confirm that the app logs `OPENJK_JK2MV_ASSETS_REFRESHED` (or `OPENJK_JK2MV_ASSETS_READY` if it was already current), then reaches the JK2MV menu, server browser and a real server join. Also test controls, audio, pause/resume and relaunch. If the gate reports `OPENJK_JK2MV_ASSETS_CONFLICT`, do not delete the file: collect the new `oagin.log` and preserve the conflicting PK3 for diagnosis.


## Build result — OAgin 0.5.130 — 2027-01-01

The corrected package workflow [#1434](https://github.com/Lacee5210/OAgin/actions/runs/53024732177) completed successfully. The clean-source regression suite passed **674 tests (2 skipped)**. The added Android host/JUnit task `:app:testDebugUnitTest` completed with `BUILD SUCCESSFUL`. All 13 previously verified native Engine Core archives were restored; no engine Core was rebuilt. The complete fourteen-runtime inventory, APK manifest, ARM64 ELF/dependency closure and 16 KB ELF/ZIP alignment checks passed.

Published integration prerelease: [`oagin-apk-rc-jedi-outcast-mp-53024732177`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-53024732177).

- APK: [`OAgin-v0.5.130-Android-ARM64-debug.apk`](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53024732177/OAgin-v0.5.130-Android-ARM64-debug.apk)
- Size: **220,290,327 bytes**
- SHA-256: `a97a92dd6512e37f2f7e6235e024e3dae34aacfa05249bcd8cb48a09be607709`
- [SHA-256 sidecar](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53024732177/OAgin-v0.5.130-Android-ARM64-debug.apk.sha256)

The stable/latest release was not changed. The new APK has not yet been confirmed on the physical Android phone. Device acceptance must install it over the existing profile and verify the JK2MV refresh log, multiplayer menu, server browser, a real server join, controls, audio, pause/resume and relaunch.


## JK2MV native startup diagnostics — OpenJK Core verified — 2027-01-01

The latest device log confirmed that the assetsmv.pk3 migration gate, launch validation and handoff now succeed, and Android enters the dedicated libjk2mvmp.so SDL_main. The log stopped at native-main entry: JK2MV native Sys_Print output was only sent to its in-engine console, and the Android build had the desktop fork-based crash logger disabled. Therefore an early native Com_Init, renderer or signal failure could terminate the launch without an actionable record in OAgin oagin.log.

The pinned JK2MV source patch now opens the protected OAgin native log target supplied as OAGIN_OPENJK_NATIVE_LOG_FILE, appends the engine native console messages with the JK2MV_NATIVE prefix, and mirrors them to Android logcat under OAgin.JK2MV. It records the logger handshake JK2MV_NATIVE_LOG_READY and explicit OAGIN_JK2MV_STARTUP milestones after console and common initialization.

The Android fatal-signal path now appends OPENJK_NATIVE_SIGNAL signal=... fault=0x... using bounded local formatting and write() calls from the signal handler, without calling non-async-signal-safe logging APIs. The desktop crash logger path remains unchanged. Java sets the log target before SDL starts the native main thread, and the SDL surface lifecycle reports created/skipped/ready/destroyed states and dimensions.

Isolated per-engine workflow [#510](https://github.com/Lacee5210/OAgin/actions/runs/53203225980) succeeded. The clean source regression suite passed **675 tests (2 skipped)**. The JK2MV patcher applied twice and passed idempotency checks. The native verification confirmed the SDL_main client entry point, multiplayer/menu VM exports, complete native dependency closure, the 19-library AArch64 runtime inventory and 16 KB ELF PT_LOAD alignment.

The verified Core is published as [oagin-engine-openjk-53203225980](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53203225980). Its archive is OAgin-ARM64-openjk-53203225980.tar.gz, 50,065,820 bytes, SHA-256:

a59953dc1572bec879c00340b2f2238c8a3055c9143ba1a396461342d1441b8e

All other twelve previously verified Engine Core Releases remain unchanged. The artifact manifest now selects this Core run ID, and the build matrix has switched to engine=package. The next workflow restores all thirteen verified Cores and assembles OAgin 0.5.131 / versionCode 139 without rebuilding an engine.

Physical-device validation remains separate: the new Core provides the missing native startup and fatal-signal evidence, but the menu/server-browser experience still requires a new package install and device retest. The next oagin.log should include JK2MV_NATIVE_LOG_READY, JK2MV_NATIVE console lines and OAGIN_JK2MV_STARTUP milestones; if the process faults, it should include OPENJK_NATIVE_SIGNAL and the fault address.


## Final diagnostic build and APK — OAgin 0.5.131 — 2027-01-01

The isolated OpenJK/JK2MV native Core workflow [#510](https://github.com/Lacee5210/OAgin/actions/runs/53203225980) completed successfully. It built only the OpenJK/JK2MV ARM64 Core; the JK2MV console and signal diagnostic patch was applied twice and passed idempotency checks. The native verification checked the multiplayer client SDL_main entry point, VM exports, all 19 ARM64 native libraries, dependency closure and 16 KB ELF load-segment alignment.

The combined APK workflow [#1440](https://github.com/Lacee5210/OAgin/actions/runs/53204641225) also completed successfully. It restored the thirteen independently built Core archives without rebuilding any native engine. The clean source suite passed **675 tests (2 skipped)**, and the explicit Android host/JUnit task :app:testDebugUnitTest succeeded. The fourteen runtime SHA-256 inventory, APK library/provenance checks, AArch64 dependency closure and APK ELF/ZIP 16 KB alignment checks all passed.

The new integration candidate is [oagin-apk-rc-jedi-outcast-mp-53204641225](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-53204641225).

- APK: [OAgin-v0.5.131-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53204641225/OAgin-v0.5.131-Android-ARM64-debug.apk)
- Size: **220,293,551 bytes**
- SHA-256: 06649dd734aab01de17a1d299730598a7fb4fa81682c464e9909fd20398c3456
- [SHA-256 sidecar](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53204641225/OAgin-v0.5.131-Android-ARM64-debug.apk.sha256)
- Native Core: [oagin-engine-openjk-53203225980](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53203225980)
- Native Core SHA-256: a59953dc1572bec879c00340b2f2238c8a3055c9143ba1a396461342d1441b8e

The stable/latest release was not modified. The new APK now includes native JK2MV console logging to the shared OAgin log and logcat, SDL Surface lifecycle events, and Android fatal-signal/fault-address diagnostics.

**Physical-device acceptance remains pending.** Install this APK over the existing installation/profile that reproduces the failure, launch Jedi Outcast Multiplayer, and export the new oagin.log. Check for JK2MV_NATIVE_LOG_READY, JK2MV_NATIVE console lines and OAGIN_JK2MV_STARTUP milestones. If the process faults, the log should contain OPENJK_NATIVE_SIGNAL and the fault address. This is the evidence needed to determine whether multiplayer reaches the menu and, if not, which exact native initialization stage stops.


## Device diagnosis — JK2MV SIGABRT during shader initialization — 2027-01-01

The OAgin 0.5.131 device log confirms that the multiplayer launch gate, PK3 refresh, JK2MV SDL_main, game-data scan, GL4ES context and initial OpenGL extension setup all succeed. The last native lines are:

`GL_RENDERER: GL4ES wrapper`
`OpenGL 1.4 available`
`Initializing Shaders`
`OPENJK_NATIVE_SIGNAL signal=6`

The pinned JK2MV source has a matching fatal path in `src/renderer/tr_shader.cpp`: `CreateInternalShaders()` compiles optional ARB vertex/fragment glow programs and calls `assert(iErrPos == -1)` immediately after `glProgramStringARB`. Meanwhile `GLimp_InitExtensions()` in `tr_init.cpp` already sets `g_bDynamicGlowSupported=false` and `r_DynamicGlow=0` when the required texture-rectangle/multitexture capability set is unavailable. The internal shader initializer did not honor that capability result and still attempted to compile the unused ARB glow programs. The device trace and source path therefore point to a capability-gating mismatch; a GL4ES program-compiler error trips the assert and raises SIGABRT.

The targeted source patch adds the shared dynamic-glow capability gate to the glow vertex program, NV combiner and ARB fragment program creation. When the effect is unsupported it skips the optional glow programs and records `OAGIN_JK2MV_GLOW_SHADER_SKIP`. On Android, if an ARB glow program still fails compilation, it logs the exact program/error position, deletes the failed optional program, disables dynamic glow, and continues instead of aborting the game. Desktop assertions and rendering paths remain unchanged. The ordinary material/shader parser and shader-file loading are retained. Additional `OAGIN_JK2MV_SHADER_INIT` milestones bracket internal, external and shader-file setup.

A single isolated OpenJK/JK2MV ARM64 Core build is selected. No other engine Core is to be rebuilt. App target: **OAgin 0.5.132 / versionCode 140**. The clean source suite verifies patcher idempotency and the exact native verifier markers before CMake compilation. Physical-device validation is still required after the new APK is installed; the expected next log should pass `OAGIN_JK2MV_SHADER_INIT: internal-complete` and `OAGIN_JK2MV_SHADER_INIT: complete`, then proceed to the multiplayer menu.


## OpenJK Core build — JK2MV Dynamic Glow shader SIGABRT correction — 2027-01-01

The isolated OpenJK/JK2MV ARM64 Core workflow [#514](https://github.com/Lacee5210/OAgin/actions/runs/53212182012) completed successfully. The clean source suite passed **676 tests (2 skipped)**. The JK2MV patcher applied twice and passed idempotency checks. The Android-only tr_shader.cpp patch gates optional Dynamic Glow ARB vertex/fragment program creation on g_bDynamicGlowSupported. If an optional ARB program still fails compilation, the failed program is deleted, the Dynamic Glow effect is disabled, and the renderer continues instead of triggering the upstream assert(iErrPos == -1). Desktop assertions and the regular material shader parser remain unchanged.

The native Core's SDL_main client entry point, 19-library AArch64 runtime inventory, dependency closure and 16 KB ELF PT_LOAD alignment checks passed. The verified Core Release is [oagin-engine-openjk-53212182012](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53212182012). Archive: OAgin-ARM64-openjk-53212182012.tar.gz, 50,066,736 bytes. SHA-256: 6cff3763304c531402a2b313d16ced2d579307fd724cf7a56651b22f16f7bbd6.

Only the OpenJK/JK2MV Core was rebuilt. The other twelve previously verified Engine Core Releases remain unchanged. The artifact manifest now selects run 53212182012; the build matrix has switched to engine=package for OAgin 0.5.132 / versionCode 140. The combined APK remains pending package-only assembly and verification.


## Device diagnosis — JK2MV menu module nativeLibraryDir resolution — 2027-01-02

The OAgin 0.5.132-debug device log confirms that the Android launch gate and JK2MV SDL host start, all seven requested libraries are preloaded, the native main object resolves to the extracted app-private library directory, game data is scanned, GL4ES and the GLES context initialize, the Dynamic Glow shader fallback completes, and SDL audio initializes. The final engine messages are:

`Loading library file jk2mvmenu.`
`Failed loading library file: jk2mvmenu`

The pinned JK2MV source calls `VM_Create("jk2mvmenu", qtrue, ..., VMI_NATIVE)` from `CL_InitUI()`. Its `Sys_LoadModuleLibrary()` builds `jk2mvmenu_arm64.so`, searches the game base/home paths for that module, and then tries a bare `libjk2mvmenu_arm64.so` SONAME. OAgin had already preloaded the library using SDL's `System.loadLibrary()`, but Android's linker namespace did not resolve the bare SONAME in this path. This explains why the Java preload succeeds while JK2MV's subsequent explicit menu load fails.

The targeted Android-only fix now reads `OAGIN_OPENJK_NATIVE_LIB_DIR`, tries `dlopen(<nativeLibraryDir>/libjk2mvmenu_arm64.so, RTLD_NOW | RTLD_LOCAL)` first, logs its failure reason, and retains the bare SONAME lookup as a fallback. The desktop module-loading behavior is unchanged. The native verifier now refuses to attest a JK2MV build unless the absolute-path lookup is present and ordered before the SONAME fallback; source regressions check the same contract.

The next build selects **only the OpenJK/JK2MV ARM64 Core**. All other verified Engine Core releases are immutable and reused. The OAgin 0.5.132 APK candidate remains a non-latest prerelease until the corrected APK is installed on the target device and the JK2MV menu, server browser, real server connection, controls, audio and lifecycle are verified. No stable/latest release is promoted from the failing 0.5.132 device build.


## OpenJK Core verification — Android nativeLibraryDir module lookup — 2027-01-02

The isolated OpenJK/JK2MV ARM64 Core workflow [#517](https://github.com/Lacee5210/OAgin/actions/runs/53279764846) completed successfully from commit `ac6353e`. The source regression suite passed **676 tests (2 skipped)**. The JK2MV patcher ran twice and passed idempotency checks. The native verifier confirmed that `Sys_LoadModuleLibrary()` tries `OAGIN_OPENJK_NATIVE_LIB_DIR/libjk2mvmenu_arm64.so` before the bare SONAME fallback. All 19 native libraries passed ELF64/AArch64/ET_DYN and 16 KB PT_LOAD alignment checks; the complete DT_NEEDED closure and `SDL_main`, `vmMain` and `dllEntry` exports passed.

The independently published Core Release is [oagin-engine-openjk-53279764846](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53279764846). Archive `OAgin-ARM64-openjk-53279764846.tar.gz`: 50,061,606 bytes, SHA-256 `e77b5d8df1912c1a56a400fb4c8cb4cdc823af278eef7a47e283db0335ebc74f`. Only OpenJK/JK2MV was rebuilt; all other Engine Core releases were reused unchanged. The build marker now switches to `engine=package` for the OAgin 0.5.132 / versionCode 140 package-only handoff. This Core build is CI-verified, not yet physical-device acceptance; stable/latest promotion remains gated on a successful combined APK and the separate on-device JK2MV menu/network/gameplay test.


## Package regression gate retry — OAgin 0.5.133 version and artifact request — 2027-01-02

The first package-only workflow for OAgin 0.5.133 [#1450](https://github.com/Lacee5210/OAgin/actions/runs/53280841040) completed source checkout and syntax checks, then ran 676 regression tests: **670 passed, 6 failed, 2 skipped**. The failures were stale test contracts rather than engine/runtime defects: four tests still expected app version 0.5.132 / versionCode 140, and the BFG/Quake 4 package tests required the existing Quake 4 Core run ID `52516427322` in the package request. The app is intentionally bumped to 0.5.133 / versionCode 141 for this release. The package manifest now retains both immutable Quake 4 Core `52516427322` and DOOM 3 BFG Core `50660928840` while selecting the new OpenJK Core `53279764846`. The six expectations are updated; no APK assembly or native engine compilation occurred in the failed package gate.


## Device diagnosis — JK2MV mvOverride early-return bypass — 2027-01-02

The OAgin 0.5.133 device log confirms that the updated APK reaches the dedicated JK2MV SDL client, sets \`OAGIN_OPENJK_NATIVE_LIB_DIR\` before \`SDL_main\`, loads the purchased Jedi Outcast archives, initializes the GL4ES/GLES renderer and starts SDL audio. The last engine messages remain:

\`Loading library file jk2mvmenu.\`
\`Failed loading library file: jk2mvmenu\`

A second review of the pinned JK2MV \`Sys_LoadModuleLibrary()\` and the Android patcher found a control-flow defect in the earlier nativeLibraryDir fix. The first Python string replacement matched the four-tab early return in the ordinary base/home-path branch. The following three-tab replacement then matched the last three tabs of that already-rewritten line, nesting a second Android guard around the first return instead of modifying the separate three-tab return in the \`mvOverride\` branch. That second return remained unconditional. JK2MV opens \`jk2mvmenu\` through \`VM_Create(..., mvOverride=true, ...)\`, so it returned before reaching the newly added absolute-path \`dlopen\` fallback. The previous native verifier checked that the fallback strings existed and were ordered, but did not check that both early returns could reach them.

The patcher now matches the two upstream diagnostic/return pairs as complete lines, preserves their indentation, wraps each return independently in \`#if !defined(__ANDROID__)\`, and verifies exactly two idempotency markers on every pass. The Android fallback now records the requested module, \`mvOverride\` state, nativeLibraryDir attempt, SONAME fallback, and concrete \`dlopen\` errors through the JK2MV native console. The native verifier extracts the actual \`Sys_LoadModuleLibrary()\` body and requires both original path-failure returns to be desktop-only and located before the Android fallback. A focused Python regression executes the helper against both indentation forms and runs it twice to verify idempotency.

The next native build is restricted to the OpenJK/JK2MV ARM64 Core. No other engine Core is to be rebuilt. A verified Core and a newly versioned combined APK are still required; physical-device acceptance must then confirm the JK2MV menu, server browser and a real multiplayer connection. The current device log does not yet prove that the menu or multiplayer gameplay works.



## JK2MV mvOverride module-loader correction — verified ARM64 Core — 2027-01-02

The isolated OpenJK/JK2MV build [workflow 53292263273](https://github.com/Lacee5210/OAgin/actions/runs/53292263273) completed successfully from commit `e32b0caabb4aa06d91380c3b6fba79785841940e`. The source regression gate ran **677 tests; 675 passed and 2 were skipped**. This includes the new regression that proves both upstream module-load failure returns are Android-deferred independently and that the patch is idempotent.

The build patcher now modifies the complete diagnostic/return line pairs rather than overlapping indentation substrings. The ordinary base/home-path failure and the explicit `mvOverride=true` path both defer to Android's absolute `nativeLibraryDir` lookup. The native verifier inspects the actual `Sys_LoadModuleLibrary()` function and rejects a build unless both returns are guarded before the fallback. The JK2MV fallback logs the requested module, nativeLibraryDir and SONAME load outcomes, including the `dlopen` errors.

The generated `libjk2mvmenu_arm64.so` passed the explicit module export checks: `vmMain` and `dllEntry` are GLOBAL DEFAULT. The separate multiplayer client `libjk2mvmp.so` passed its `SDL_main` export check. All **19** native libraries passed ELF64/AArch64/ET_DYN and 16 KB PT_LOAD alignment checks; the complete native DT_NEEDED dependency closure and runtime provenance inventory also passed. The verifier confirmed the absolute `OAGIN_OPENJK_NATIVE_LIB_DIR/libjk2mvmenu_arm64.so` path is attempted before the SONAME fallback.

The independently published Core Release is [oagin-engine-openjk-53292263273](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53292263273). Archive: `OAgin-ARM64-openjk-53292263273.tar.gz`, **50,061,813 bytes**. SHA-256: `5d5886b80aa1598d2eb0d66a0464c51c90b98e3a35fe7fd44ea529ca6765ad20`. Its checksum sidecar is included in the Release.

Only the OpenJK/JK2MV Core was rebuilt. The other twelve previously verified engine Cores were reused unchanged. The package manifest now points to Core run `53292263273` and retains the existing Quake 4 Core `52516427322` and DOOM 3 BFG Core `50660928840`. The package-only handoff selects **OAgin 0.5.134 / versionCode 142**. The stable/latest `v0.5.133` release is not changed. The new APK is intended as a non-latest test candidate; physical-device acceptance of the JK2MV menu, server browser and a real multiplayer connection remains pending.
