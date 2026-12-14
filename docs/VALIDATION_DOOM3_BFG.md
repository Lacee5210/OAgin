# DOOM 3 BFG Edition — OAgin Android ARM64 validation record

## Scope and current state

This record tracks the standalone RBDoom3BFG 1.4.0 runtime. It is separate from :dhewm3-runtime (original DOOM 3 / Resurrection of Evil) and from the Quake 4 / openQ4 runtime.

**Status:** the BFG native ARM64 engine has passed an isolated build and ELF verification. The combined branch now contains the BFG source importer, reproducible single-engine build path, OAgin-namespaced Q3E Java/JNI host source and app-side runtime integration classes. The latest host-source changes have not yet passed a fresh end-to-end APK/DEX check or a real Android device test. BFG is not enabled as a playable engine.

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

- Integration-branch BFG-only run [#128 / 49338246095](https://github.com/Lacee5210/OAgin/actions/runs/49338246095) completed the CMake/Ninja native build, produced `libRBDoom3BFG.so`, `libq3eloader.so` and `libc++_shared.so`, and passed AArch64/ELF64, dependency-closure, required dynamic-export and 16 KB PT_LOAD checks. The native bundle, manifest, three legal notices and SHA-256 sidecar were packed successfully. The only failure was Release creation returning HTTP 403 on the non-main integration branch.
- Main-branch BFG-only run [#129 / 49343089018](https://github.com/Lacee5210/OAgin/actions/runs/49343089018) independently repeated the native build, verification, archive packaging and checksum generation successfully. Its only failing step was the optional `actions/upload-artifact@v4` handoff, which GitHub rejected because the Actions storage quota was exhausted. The durable Release step was skipped as a result; this is not a native compiler or verifier failure.
- **Workflow correction:** the isolated per-engine workflow no longer depends on Actions artifact storage. It packs the verified native bundle and SHA-256 sidecar, then publishes the immutable engine Release only from `main`. Non-main validation runs intentionally do not create or retain a quota-backed archive. The legacy Actions-artifact restore path is retained only for old runs.
- The previous main package selector run [#441 / 49343088945](https://github.com/Lacee5210/OAgin/actions/runs/49343088945) passed its manifest-selection job but skipped `Assemble and verify combined ARM64 APK`, because `doom3bfg` remained null in `.oagin-engine-artifact-runs.json`. Therefore that green run did **not** assemble an APK. Main Python regression run [#474 / 49343088918](https://github.com/Lacee5210/OAgin/actions/runs/49343088918) passed, but does not establish APK or device validation.
- The old Release #125 is intentionally not referenced by the package map because it predates the manifest-verified Android asset copies of `LICENSE.md`, `LICENSE_EXCEPTIONS.md` and `README.md`. Keep `doom3bfg=null` until a fresh main-branch BFG-only run publishes a release containing the current complete bundle and checksum. Quake 4 remains pinned to `49219816681` (#120).
- `scripts/verify_doom3bfg_native.py` requires all three legal notices in the Android asset tree and validates their SHA-256 values before a native bundle can be attested or restored.
- The package workflow reinitializes Git metadata in the persistent self-hosted checkout, explicitly fetches `$GITHUB_SHA`, and verifies its tree object before sparse checkout. This addresses the earlier runner failure `fatal: unable to read tree`.


The previous #125 run was executed from the BFG source branch, before the combined branch received the new importer/license-asset changes. The combined branch must run its own BFG-only workflow and publish a fresh immutable asset before its new build pipeline is considered validated. The earlier #125 result remains valid evidence for the pinned native source/build design; it is not evidence that the copied pipeline has run successfully on the combined branch.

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
- [x] Keep BFG excluded from EngineRegistry and keep androidLaunchHostIntegrated / androidDeviceSmokeTested false until downstream gates pass.

## CI findings and corrections

- Previous combined package snapshot [49295336755](https://github.com/Lacee5210/OAgin/actions/runs/49295336755) passed the 13-runtime ARM64 package matrix before the latest Activity/JNI source update. It restored Quake 4 #120 and BFG #125 assets without rebuilding those native engines.
- Workflow [49337057762](https://github.com/Lacee5210/OAgin/actions/runs/49337057762) stopped in the clean-source Python regression gate. The missing executable NDK readelf helper, Gradle packaging assertion and obsolete publisher CLI expectation were corrected. A later suite [49340035489](https://github.com/Lacee5210/OAgin/actions/runs/49340035489) then caught one stale assertion that expected clone --no-checkout; the package workflow had deliberately moved to clean Git metadata plus exact-SHA fetch/tree verification. The corresponding test was updated to assert the safer approach. The latest PR regression run is required before merge.
- After merging to main, the marker triggers a BFG-only build and immutable Release. Only after that succeeds should the BFG run ID replace null in .oagin-engine-artifact-runs.json. The package-only workflow will then restore that BFG asset plus the already verified Quake 4 #120 asset and the other pinned engine artifacts; it must not invoke any native builder.

## Native verification record

- [x] Pin the exact RBDoom3BFG source commit.
- [x] Verify the Android GLES-only CMake path with Vulkan excluded.
- [x] Configure static/PIC SDL2 and link SDL2-static; force-retain the SDL_Android_GetAPI dynamic export required by Q3E.
- [x] Configure static OpenAL Soft, Oboe and Q3E backtrace helper.
- [x] Disable unrelated game families for the dedicated BFG build.
- [x] Build the BFG engine and Q3E loader for arm64-v8a in the previous isolated run.
- [x] Verify ELF64, little-endian AArch64, ET_DYN, expected SONAME inventory and dependency closure.
- [x] Verify required defined dynamic symbols and 16 KB PT_LOAD alignment in the previous isolated run.
- [x] Re-run the BFG-only native build from this combined branch and verify the current license-complete native bundle in run #129 (native build, verifier and archive packaging passed; Release publication was blocked by the optional Actions artifact quota step).
- [x] Re-verify the copied importer, preparation and native verifier in main-branch isolated CI run #129.
- [ ] Publish the refreshed main-branch BFG immutable Release after removing the quota-dependent Actions artifact step; only then set `doom3bfg` to that successful run ID in `.oagin-engine-artifact-runs.json`.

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
