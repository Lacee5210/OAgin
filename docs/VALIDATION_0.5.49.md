# OAgin 0.5.49 — Quake 4 validation record

## Scope

This release candidate adds the openQ4 v0.15.0 Android ARM64 runtime. Its source, Java/JNI package relocation, game-data staging and build pipeline are pinned and documented in docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md.

## Validation checklist

- [ ] Dedicated openQ4 source checkout matches commit 0fc858e6e7ea771859c122249a255a402f9c6363.
- [ ] NDK 30.0.16248370 native build succeeds for arm64-v8a.
- [ ] The seven expected native libraries pass ELF64/AArch64, SONAME, DT_NEEDED closure and 16 KB PT_LOAD checks.
- [ ] The SDL3 Java package and JNI prefix are relocated and source hashes match the manifest.
- [ ] The openQ4 redistributable overlay, package manifest, license notices and all runtime asset hashes are present.
- [ ] All 22 upstream-required Quake 4 base packages are discovered and validated; optional direct q4base media archives (later pak files, q4cmp and zpak language packs) are retained; obsolete game-code PK4s are ignored. No commercial retail data is included in the APK.
- [ ] Quake 4 adapter and profile UI tests pass.
- [ ] All 12 runtime modules pass the ARM64 readiness matrix.
- [ ] Final APK contains the exact native-library and asset inventories with matching SHA-256 values.
- [ ] DEX superclass and duplicate-class checks pass for Quake4Activity and the relocated SDL3 Activity.
- [ ] APK ZIP/native alignment and Gradle app unit tests/assembly pass.
- [ ] Downloaded Release asset and SHA-256 sidecar are independently checked.
- [ ] Target-device startup, GLES3, audio, SP menu/gameplay, native touch controls and MP connection are tested and logged.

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
