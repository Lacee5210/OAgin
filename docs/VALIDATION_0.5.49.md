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

- Workflow [49219497419](https://github.com/Lacee5210/OAgin/actions/runs/49219497419) completed the engine selector successfully and selected only `Build quake4 (ARM64)`. The motor job was still queued; no Quake 4 native compilation or validation result was produced.
- Follow-up source inspection found the test requires both the exact optional-package comment contract and the localization-zpak wording. The comment-only fix is committed in the current branch; a fresh isolated Quake 4 run is required.
- Attempt #119 is not a PASS and must not be used as evidence of a native build.

## CI attempt #117 — 2026-12-13

- Workflow [49166633204](https://github.com/Lacee5210/OAgin/actions/runs/49166633204): engine selection and pre-build checks passed; the isolated Quake 4 job failed in Meson setup before compiling native engine sources.
- Root cause: openQ4 stable version generation rejected the shallow upstream Git history created by the builder's depth-one fetch.
- Fix: fetch complete upstream refs/history and assert a non-shallow pinned checkout before stable version generation. The native verifier's OpenAL conflict path and the corresponding regression tests were hardened in the same repair.
- Status after correction: a new isolated Quake 4 build is pending; no previous engine artifacts were modified or rebuilt.

## Results

**Pending.** No result is marked PASS until it is reported by the corresponding CI job or physical-device log. OAgin 0.5.48 remains the latest published APK while any required build/package gate is incomplete.
