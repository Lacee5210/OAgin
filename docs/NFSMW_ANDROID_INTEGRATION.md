# Need for Speed: Most Wanted (2005) PC — OAgin Android integration plan

## Current OAgin state

**Status: catalogue candidate only; no NFS engine code or native library is integrated into OAgin yet.**

The game catalogue now recognizes a possible PC installation through `Speed.exe`. The registry deliberately maps that candidate to a metadata-only `EngineDescriptor`: it is visible for discovery and diagnostics, but has no Play action and cannot start a runtime. This is not an engine port and must not be described as a completed integration.

## Reviewed upstream implementation

- Reference: `codepdbh/nfsmwpc-recompiled`
- Target: the original **PC** version of Need for Speed: Most Wanted (2005), not the Xbox 360 version.
- Architecture: Android `arm64-v8a`; upstream also produces a separate `armeabi-v7a` build.
- Rendering bridge: Direct3D 9 guest APIs translated to Vulkan through DXVK.
- Translation: the original x86 `speed.exe` is statically lifted to generated C and compiled with the Android NDK. This is not an emulator.
- Upstream states that the end user must supply their own PC game installation. Game binaries, generated translation files and game assets must not be copied into OAgin's source tree or release artifacts.
- The upstream project documents a fixed reference executable SHA-256:
  `80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c`.
  Its binary report identifies the local reference as a PE32 x86 executable. That hash does not by itself identify a retail region or prove that every Black Edition executable is compatible.

Upstream references:
- https://github.com/codepdbh/nfsmwpc-recompiled
- https://github.com/codepdbh/nfsmwpc-recompiled/releases
- https://github.com/sp00nznet/pcrecomp

## Source and binary compatibility gate

Before enabling launch, OAgin must verify the user's local `Speed.exe` against the pinned upstream binary profile. The upstream reference is a specific executable, not an unrestricted promise that all regional releases, patches or Black Edition distributions are compatible.

Required checks:
1. Read the selected executable from the user's installation without modifying it.
2. Calculate SHA-256 locally and compare with the exact upstream reference hash.
3. Inspect PE machine type and required sections/imports before preparing a lift.
4. Report a precise mismatch when the binary does not match; do not generate code from an unverified executable.
5. Record the verified hash, size, source edition/region evidence and upstream revision in a profile-local manifest.

Black Edition remains unverified until its executable hash is compared. Do not silently substitute another game edition or another platform port.

## Runtime integration work remaining

The upstream Android module is a complete but separately structured application, not a drop-in OAgin Gradle module. Its build depends on several sibling/local projects and generated files. The OAgin integration must own and verify those dependencies rather than copying a prebuilt APK or relying on a developer's untracked workspace.

The upstream build expects:
- a complete local PC game installation including `Speed.exe`, `GLOBAL`, `TRACKS`, `CARS`, `FRONTEND`, `LANGUAGES`, `SOUND`, `MOVIES` and `NIS`;
- the matching `d3dx9_26.dll` runtime from the user's Windows installation;
- a prepared LAN server module when LAN hosting is part of the selected build;
- generated game, server, D3DX and sound-bank translations;
- the upstream `pcrecomp` checkout, its sibling `nfsu2-recompiled` infrastructure and a pinned DXVK source tree.

OAgin must pin every source revision and dependency digest. Each game-specific generated translation must stay outside Git and be derived only from user-supplied local files. The Android app host, SDL/NativeActivity lifecycle, Vulkan driver selection, private storage contract, controller/touch routing and process isolation must be reviewed before integration.

## Independent engine build policy

The NFS port must be added as its own entry to the per-engine build dispatcher and own its own ignored source/build cache. A NFS build failure must not invalidate or rebuild any other engine.

The combined APK packaging workflow must restore verified immutable engine releases. It must not invoke the NFS native builder, Quake 4 builder, BFG builder or any other engine compiler. The NFS artifact may be pinned in `.oagin-engine-artifact-runs.json` only after a dedicated ARM64 build has succeeded, passed ELF/dependency/JNI/16 KB checks and published a checksum-attested immutable Release.

## OAgin launch gates

- [ ] Exact supported `Speed.exe` hash verified, including a separate Black Edition compatibility result.
- [ ] Complete dependency/source provenance and license audit recorded.
- [ ] Generated C preparation succeeds with no lift failures on the exact local executable.
- [ ] Windows reference host compiles and passes regression checks.
- [ ] Android ARM64 native code compiles in the dedicated engine-only workflow.
- [ ] All shared libraries pass ELF64/AArch64, SONAME, dependency closure and 16 KB alignment checks.
- [ ] OAgin-owned Android host and manifest are integrated without conflicting Activity or JNI names.
- [ ] Game folder is copied to an app-private profile directory with safe path and size limits.
- [ ] Touch controls, hardware keyboard, controller, audio, pause/resume, saves and clean shutdown pass on a real ARM64 device.
- [ ] The user verifies a complete race and sustained gameplay.

Until all required gates pass, the `nfsmw` engine remains catalogue-only and cannot launch.

## Legal and asset boundary

Need for Speed and its game data are commercial EA properties. OAgin must not bundle the original PC executable, game content, sound banks, videos, server files, generated translations or other user-owned game assets. A release must include the applicable upstream and dependency license notices, and must not imply EA endorsement.

## 2026-12-15 catalogue candidate package

The OAgin 0.5.52 test candidate [oagin-apk-rc-0.5.52-49518021504](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.52-49518021504) was published after the regression and combined APK packaging workflow passed. Its Game Library contains the `nfsmw2005` detection signature for `Speed.exe` and routes it to a metadata-only descriptor. This only confirms visibility/discovery; there is still no NFS source integration, native artifact or Play action in OAgin.
