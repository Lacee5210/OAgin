# DOOM 3 BFG Edition — OAgin Android ARM64 validation record

## Scope

This record tracks the proposed standalone RBDoom3BFG 1.4.0 Android runtime. It is separate from the existing `:dhewm3-runtime` for original DOOM 3 / Resurrection of Evil and separate from the openQ4 / Quake 4 integration.

## Source baseline

- Android reference repository: `glKarin/com.n0n3m4.diii4a`
- Reviewed source commit: `413a7b318078286ce5c4f2c4c1923491586999c1`
- BFG source root: `Q3E/src/main/jni/doom3bfg`
- Android native bridge: `Q3E/src/main/jni/q3e`
- Android platform root: `Q3E/src/main/jni/doom3bfg/neo/sys/android`
- Upstream BFG engine line: RBDoom3BFG 1.4.0
- First renderer target: OpenGL ES 3.0 / Android EGL
- Verified NDK: `28.2.13676358` (isolated native build #125 passed)

## Results

**Native ARM64 build verified; combined APK packaging pending.** Isolated build #125 ([49277208672](https://github.com/Lacee5210/OAgin/actions/runs/49277208672)) produced and verified `libRBDoom3BFG.so`, `libq3eloader.so` and `libc++_shared.so` for arm64-v8a. The engine bundle was independently published at [oagin-engine-doom3bfg-49277208672](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49277208672). The 0.5.51 package restores this artifact alongside Quake 4 #120; it does not rebuild either engine. The BFG Android Activity/JNI host and device launch remain unimplemented.

## Required gates

## Combined-branch status

- The BFG parser and design records were carried forward from the original BFG-only branch onto `integrate/doom3bfg-rbdoom-arm64-q4`, which is based on the Quake 4 development branch and therefore preserves the verified Quake 4 integration.
- The user-provided `base/` screenshot contains BFG-format `.resources` files and matching CRCs; it is a candidate signature, not a completeness or launch-readiness result.
- `:doom3bfg-runtime`, the isolated ARM64 native bundle and its independent Release asset are complete. Activity/JNI host integration remains pending; the 0.5.51 APK will package BFG as native-only and not expose a Play action.

## Resource parser groundwork

- [x] Pin and inspect the BFG resource-container binary layout in the source reader.
- [x] Add a read-only developer validator that checks the BFG resource header and resource table without extracting proprietary payloads.
- [x] Add synthetic metadata-only tests for valid containers, endian layout, corrupt/truncated headers and tables, path traversal, duplicate paths, invalid payload ranges and symlink input.
- [ ] Re-run the 13 BFG resource-parser cases on `integrate/doom3bfg-rbdoom-arm64-q4` and record the combined-branch Python CI result.
- [ ] Confirm the mandatory BFG retail archive set against a legitimately owned installation and the engine startup path.

- [ ] Source subtree is fetched at the reviewed immutable commit and its actual Git tree SHA is recorded.
- [ ] Required CMake sources and dependencies are inventoried; unrelated engine families and external submodules are excluded.
- [ ] `LICENSE.md`, `LICENSE_EXCEPTIONS.md`, id Software additional terms and all third-party notices are retained and reviewed.
- [ ] The BFG Android OpenGL path configures without enabling the Vulkan target.
- [ ] The BFG-only CMake configuration disables all unrelated game families and build tools.
- [x] NDK `28.2.13676358` passes configuration and the full `arm64-v8a` compile.
- [x] The complete native DSO inventory is recorded: `libRBDoom3BFG.so`, `libq3eloader.so`, `libc++_shared.so`.
- [x] Every DSO passes ELF64/AArch64/ET_DYN, SONAME, dependency-closure and 16 KB PT_LOAD checks.
- [ ] Q3E JNI and Java host classes are minimized, relocated to OAgin namespaces and checked for duplicate/stale class names and JNI symbols.
- [ ] `:doom3bfg-runtime` and the OAgin-owned Activity compile with the app.
- [ ] BFG resource archive format and the exact mandatory retail package set are established from the pinned engine parser and an appropriately licensed test fixture.
- [ ] BFG `.resources` header parser verifies big-endian magic `0xD000000D`, table offset/length and every resource-entry offset/length without extracting retail data.
- [ ] Resource path string serialization is confirmed against the pinned engine's `idFile::ReadString`; parser tests cover truncated headers/tables, count/size caps, invalid paths, duplicates and out-of-bounds entries.
- [ ] The four names in the upstream `extract_resources.cfg` (`_common.resources`, `_ordered.resources`, `_sound_pc.resources`, `_sound_pc_en.resources`) are treated as candidates only until the actual required retail package set is confirmed.

- [ ] Game discovery validates a BFG `base/` tree regardless of its parent directory name and rejects original DOOM 3 data as BFG.
- [ ] Commercial BFG retail assets are absent from all source/native/APK release artefacts.
- [ ] Runtime manifest includes source, dependency, Java/JNI and native SHA-256 provenance.
- [x] BFG isolated engine Release asset downloads and validates independently.
- [ ] Full OAgin native-runtime matrix, Gradle tests, DEX checks, APK inventory and ZIP/ELF alignment pass.
- [ ] Target-device startup, GLES3, audio, touch, input, pause/resume, campaign load and save/load pass on a named ARM64 device.

## Release rule

The BFG catalogue entry must remain fail-closed until all mandatory source, native, package and device gates pass. The original DOOM 3 / RoE runtime remains unchanged and is not rebuilt as part of BFG-only work.
