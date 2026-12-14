# OAgin 0.5.49 — Quake 4 validation record

## Scope

This release candidate adds the openQ4 v0.15.0 Android ARM64 runtime. Its source, Java/JNI package relocation, game-data staging and build pipeline are pinned and documented in docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md.

## Validation checklist

- [x] Dedicated openQ4 source checkout matches commit 0fc858e6e7ea771859c122249a255a402f9c6363.
- [x] NDK 30.0.16248370 native build succeeds for arm64-v8a (workflow 49219816681).
- [x] The seven expected native libraries pass ELF64/AArch64, SONAME, DT_NEEDED closure and 16 KB PT_LOAD checks (workflow 49219816681).
- [x] The SDL3 Java package and JNI prefix are relocated and source provenance verification passed in workflow 49219816681.
- [x] The openQ4 redistributable overlay, package manifest, license notices and runtime asset hashes were staged and included in the independent engine Release asset.
- [ ] All 22 upstream-required Quake 4 base packages are discovered and validated; optional direct q4base media archives (later pak files, q4cmp and zpak language packs) are retained; obsolete game-code PK4s are ignored. No commercial retail data is included in the APK.
- [x] Quake 4 adapter/profile source regression coverage passed in the 336-test suite (2 skipped).
- [ ] All 12 runtime modules pass the ARM64 readiness matrix.
- [ ] Final APK contains the exact native-library and asset inventories with matching SHA-256 values.
- [ ] DEX superclass and duplicate-class checks pass for Quake4Activity and the relocated SDL3 Activity.
- [ ] APK ZIP/native alignment and Gradle app unit tests/assembly pass.
- [ ] Downloaded Release asset and SHA-256 sidecar are independently checked.
- [ ] Target-device startup, GLES3, audio, SP menu/gameplay, native touch controls and MP connection are tested and logged.

## CI attempt #121 — Quake 4 APK candidate packaging queued

- Native Quake 4 build and seven-library verification remain PASS in isolated engine workflow [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681).
- All eleven independently built engine run IDs in `.oagin-engine-artifact-runs.json` were checked for successful matching `Build <engine> (ARM64)` jobs, including Quake 4 run 49219816681.
- The package workflow has been extended to run on the integration branch and publish a non-latest prerelease candidate instead of creating the stable `v0.5.49` release. The stable release remains restricted to `main`.
- Publisher regression coverage now exercises `prerelease=true` and `make_latest=false`.
- Package workflow [49229968985](https://github.com/Lacee5210/OAgin/actions/runs/49229968985) is queued for the self-hosted runner. At the latest check, an earlier PR regression job [49229883293](https://github.com/Lacee5210/OAgin/actions/runs/49229883293) was still marked in progress on `Ghostware-laptop` without any published steps/logs. The package selector and APK assembly have not run yet.
- **APK not built yet.** Keep all package, DEX, 12-runtime and APK alignment gates unchecked until this workflow completes. No stable APK release has been created.

## CI attempt #120 — 2026-12-14 — native ARM64 build PASS

- Isolated workflow [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681) completed successfully from source commit `77ff1d3057cde397b3b79aa1f7daba263c2161c2`.
- Engine selection included only Quake 4. No other OAgin engine was rebuilt or modified.
- Upstream openQ4 v0.15.0 commit `0fc858e6e7ea771859c122249a255a402f9c6363`; full history verified at 2,636 commits. Android NDK `30.0.16248370`, target `arm64-v8a`.
- Python regression suite: 336 passed, 2 skipped. Shell syntax gate passed.
- Native build completed through Meson/Ninja (1,295 build actions). The independent verifier passed the exact seven-library ELF64/AArch64 inventory, SONAME checks, DT_NEEDED dependency closure, SDL_main and 16 KB PT_LOAD alignment.
- Engine Release asset published: [oagin-engine-quake4-49219816681](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681). Archive: `OAgin-ARM64-quake4-49219816681.tar.gz` (769,058,152 bytes), with SHA-256 sidecar.
- The combined APK package job was skipped for this one-engine request. The 12-engine APK matrix, APK ZIP alignment, final APK publication and physical-device startup/gameplay remain pending.

## CI attempt #119 — 2026-12-14

- PR workflow [49219503081](https://github.com/Lacee5210/OAgin/actions/runs/49219503081) failed one assertion in the 336-test Python suite: the MainActivity comment no longer contained the exact required `pak023..pak025/q4cmp/zpak files are optional` phrase.
- Push workflow [49219497419](https://github.com/Lacee5210/OAgin/actions/runs/49219497419) selected only the Quake 4 ARM64 job but uses the same pre-correction commit. It proceeded to Git LFS materialization and is not a valid test of the correction.
- Fixed both required phrases in commit `215a432ce73d5befcbd676f8377c6189e44231bb`; only a source comment changed, not package discovery or staging logic.
- Corrected isolated retry [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681) and PR regression [49219818965](https://github.com/Lacee5210/OAgin/actions/runs/49219818965) use commit `77ff1d3057cde397b3b79aa1f7daba263c2161c2`. At the latest check both were waiting for the self-hosted runner / prior run.
- **Pending:** regression suite, native NDK/Meson build, seven-library verification, engine artifact publication, APK assembly and physical-device tests. Attempt #119 is not a PASS.

## CI attempt #117 — 2026-12-13

- Workflow [49166633204](https://github.com/Lacee5210/OAgin/actions/runs/49166633204): engine selection and pre-build checks passed; the isolated Quake 4 job failed in Meson setup before compiling native engine sources.
- Root cause: openQ4 stable version generation rejected the shallow upstream Git history created by the builder's depth-one fetch.
- Fix: fetch complete upstream refs/history and assert a non-shallow pinned checkout before stable version generation. The native verifier's OpenAL conflict path and the corresponding regression tests were hardened in the same repair.
- Status after correction: a new isolated Quake 4 build is pending; no previous engine artifacts were modified or rebuilt.

## Results

**Pending.** No result is marked PASS until it is reported by the corresponding CI job or physical-device log. OAgin 0.5.48 remains the latest published APK while any required build/package gate is incomplete.
