# Need for Speed: Most Wanted — private Android ARM64 builds

This document covers two independent native build targets for the 2005 game. These are separate game editions and are not interchangeable.

## Targets and exact inputs

| OAgin build ID | Edition / upstream | Required local input | Build ABI |
|---|---|---|---|
| nfsmw-xbox | Original Xbox Black Edition, NTSC-U, title ID 0x4541007B; https://github.com/aribrilliantsyah/NFSMW-Recompiled-Mobile | default.xbe, SHA-1 f636a16af04171089f879a4bed646e185c734233 | arm64-v8a, NDK 28.2.13676358 |
| nfsmw-pc | PC release using https://github.com/codepdbh/nfsmwpc-recompiled | Speed.exe, SHA-256 80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c, plus supporting modules below | arm64-v8a, NDK 28.2.13676358 |

The Xbox target is the **original Xbox** version, not an Xbox 360/XEX port. The PC builder accepts only the exact Speed.exe hash listed above. Do not assume that a Black Edition executable or another regional/repacked executable is compatible unless its hash is independently verified.

## Private runner input folders

By default, the self-hosted Linux runner reads inputs outside the OAgin checkout:

- Xbox: $RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-xbox/default.xbe
- PC: $RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-pc/

PC build-time inputs:
- Speed.exe — the exact SHA-256 above (case-insensitive filename discovery).
- server.dll — the game build expected by the pinned runtime; the builder verifies x86 PE32 before the pinned relocation and code-lifting step.
- d3dx9_26.dll — the local DirectX 9 runtime module; the builder verifies x86 PE32 before the pinned relocation and code-lifting step. Set OAGIN_NFSMW_PC_D3DX_DLL when it is stored outside the game folder.
- SOUND/**/*.abk — EA AEMS sound banks used to generate the guest callback module.

Optional overrides:
- OAGIN_PRIVATE_ENGINE_CACHE_ROOT
- OAGIN_NFSMW_XBOX_INPUT_DIR, OAGIN_NFSMW_XBOX_DEFAULT_XBE
- OAGIN_NFSMW_PC_INPUT_DIR, OAGIN_NFSMW_PC_SPEED_EXE, OAGIN_NFSMW_PC_SERVER_DLL, OAGIN_NFSMW_PC_D3DX_DLL
- OAGIN_BUILD_JOBS (defaults to 2)

The files must be supplied by the owner from a legally acquired copy. The build will stop before compilation if a required input is missing or does not match the selected version. Do not commit them, store them in Git LFS, include them in an OAgin source archive, or upload them to a public Actions artifact/Release.

## Pinned source and dependency revisions

| Component | Revision |
|---|---|
| Xbox recompilation app | 783bedc1347ccf1f78525d5dba17644ad4ab123c |
| Xbox XBE SDK | 15a0c2b06ee0493737f2604bafb0c1b152c5aa92 |
| PC recompilation project | df00a1abce60b791db8209984b44007905cd6d2a |
| NFS Underground 2 shared Android/DXVK infrastructure | 71d6c7f8ce08b7797ad09ab1071a3b6073756bc6 |
| patched pcrecomp base | 35548b8d0fd8aa853da67edcf7cd6134f6b9cdc7 |
| DXVK native | c8dc91fabd00cac11d697ccf07426e798393cd40 |
| libadrenotools git submodule | 8fae8ce254dfc1344527e05301e43f37dea2df80 |

The pinned PC recompilation commit is exactly upstream release tag `v0.1.19` (`df00a1abce60b791db8209984b44007905cd6d2a`). On 2026-12-18 it also matched the upstream `main` HEAD, so the build pin is current and reproducible; do not silently advance it between builds.

The PC build applies the 14 pcrecomp patches shipped by the pinned NFSU2 infrastructure repository. It prepares the pinned DXVK native source and generates/validates its Vulkan 1.1 built-in shaders. The Xbox build uses the pinned XBE SDK and SDL 3.4.16.

## Build and verification

Run the existing per-engine workflow manually with exactly one selection:
- nfsmw-xbox
- nfsmw-pc

The selection is intentionally excluded from all-pending; a normal OAgin package build must not unexpectedly require personal game files. Each script builds only its named engine and keeps its working tree, generated code, CMake/Ninja state and native output under its own cache:

- oagin-private-engine-cache/nfsmw-xbox/
- oagin-private-engine-cache/nfsmw-pc/

The shared verifier requires the expected .so inventory, ELF64, little-endian AArch64, ET_DYN, and 16 KB-compatible alignment for every PT_LOAD segment. It streams SHA-256 hashing (so large generated libraries do not need to be read fully into RAM) and records native output checksums plus input hashes and source pins in a manifest next to the private bundle. Build caches are preserved so a repeated run of one engine can reuse its generated code and incremental native objects; the other engine is never invoked as a side effect.

Game-derived native code and its provenance manifest remain on the self-hosted runner. They are intentionally excluded from the generic engine Release archive/publisher jobs. A successful native build is not equivalent to OAgin launch integration or gameplay validation.

## Integration boundary and validation status

These scripts build and verify the isolated ARM64 native targets. The OAgin host-integration state differs by edition:
- The Xbox target still needs an OAgin-owned Activity/JNI, game-data staging and input adapter.
- The PC target now has a dedicated OAgin Core Host ABI v1 adapter on development branch feature/nfsmw-pc-core-abi-v1. Its CMake target bypasses the upstream NativeActivity bootstrap and uses the OAgin Surface/lifecycle/input callbacks. The native target has not yet been compiled or validated on a device.

Keep either edition out of the playable game library until its host integration, exact native inventory, renderer/audio/input lifecycle and real-device gameplay checks have passed. CI ELF validation must not set androidDeviceSmokeTested=true or mark either edition playable.


## Owner-supplied PC input inspection — 2026-12-16

The following files were uploaded for inspection in the development conversation. They were checked locally; no commercial game binary or configuration file was committed, placed in Git LFS, or uploaded to a public Actions artifact/Release.

| Uploaded file | Inspection result | PC builder status |
|---|---|---|
| `speed.exe` | x86 PE32; SHA-256 `80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c` | Exact supported executable hash; accepted by the input identity check. |
| `server.dll` | x86 PE32; SHA-256 `c4fdd0e9e779be7f4be7728b03339eda4fd27248ceb9d2c640403b8fc90587ff` | Meets the builder's x86 PE32 architecture check. |
| `d3d9.dll` | x86 PE32; SHA-256 `ffa6ccbf0477825fb94f954a1f1669c75ccafaa9a86ded8c1ccb8531edaf56eb` | Does **not** satisfy the required `d3dx9_26.dll` input; the builder prepares this separate module for code generation. Do not rename or substitute it based only on the shared DirectX 9 naming. |
| `server.cfg` | Text configuration file; SHA-256 `b91b1c448d189db45437a165dc41a1511057a0525b8ad31780b9c5ff75b44a7c` | Not consumed by the current PC ARM64 build script. |

**Remaining PC inputs:** the correct x86 PE32 `d3dx9_26.dll` and at least one EA AEMS `.abk` sound bank under the game's `SOUND/` directory. The PC builder fails before code generation when either input is absent. server.dll is a mandatory private build-time input for the lifted LAN-server module, but remains optional in a normal single-player runtime installation.

**Runner handoff boundary:** conversation uploads are not automatically present on the self-hosted GitHub Actions runner. Before running `nfsmw-pc`, place the owner-supplied files in the documented private runner directory `$RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-pc/` (or use the documented environment overrides). Keep these files outside the repository and public CI artifacts.

**Build state:** these inspections validate inputs only. The ABI v1 host adapter is now committed to feature/nfsmw-pc-core-abi-v1, but the PC native ARM64 compilation, Core packaging/install and device launch have not run. Keep the PC runtime unbuilt/unplayable until the isolated builder, ARM64 ELF verifier and real-device tests pass.


## OAgin Core Host v1 integration for the PC edition — 2026-12-18

The PC edition now has a dedicated OAgin ABI v1 adapter on development branch feature/nfsmw-pc-core-abi-v1. This is a separate target from the upstream nfsmw_android NativeActivity launcher and from the original-Xbox nfsmw-xbox engine.

- Adapter source: core-host-sdk/engines/nfsmw_pc/nfsmw_pc_oagin_plugin.cpp.
- Upstream build patch: scripts/patch_nfsmw_pc_oagin_core.py. It is idempotent and adds nfsmw_pc_oagin_plugin without replacing or relabelling the upstream NativeActivity target.
- PC builder: scripts/build_nfsmw_pc_android_arm64.sh now patches the pinned CMake file and builds only nfsmw_pc_oagin_plugin, diagnostics and the existing PC hook targets. It copies an explicit library allow-list and cannot accidentally pick up a stale libnfsmw_android.so.
- Runtime manifest: oagin-nfsmw-pc-runtime.json now carries the OAgin-required ARM64 ABI, native library checksum inventory, commercialGameDataBundled=false and the oaginCorePlugin descriptor. The declared plugin entrypoint is libnfsmw_pc_oagin_plugin.so.
- Native dependency inventory includes `libdxvk_android.so`: the pinned DXVK Android CMake target defaults to a shared library unless explicitly configured static, so it must be packaged alongside the Core plugin and loaded before it.
- 16 KB ELF layout: `scripts/patch_nfsmw_pc_oagin_core.py` now applies `-Wl,-z,max-page-size=16384` and `-Wl,-z,common-page-size=16384` to the separate `dxvk_android` target as well as the OAgin plugin. This is required because the Core installer verifies every packaged `.so`, not only the entrypoint. Existing cached upstream CMake files containing the previous OAgin plugin block are migrated by adding a separate idempotent `OAGIN_NFSMW_DXVK_16K_LAYOUT` block.
- Private install flow: the PC builder writes `OAgin-ARM64-nfsmw-pc-private.tar.gz` under `$OAGIN_PRIVATE_ENGINE_CACHE_ROOT/nfsmw-pc/` (default: `$RUNNER_WORKSPACE/oagin-private-engine-cache/nfsmw-pc/`) and a `.sha256` sidecar. Copy that archive to the Android device, open OAgin → CORES → **IMPORT PRIVATE CORE ARCHIVE**, and select it. OAgin uses `EngineCoreInstaller.installLocalArchive`; it does not create or upload a public GitHub Release. The app copies the archive into private storage, extracts it safely, validates the runtime manifest, every declared library SHA-256, AArch64 ELF identity, 16 KB `PT_LOAD` alignment and dependencies, then atomically activates the local Core.
- APK host: CorePluginActivity displays a PC-only landscape touch-control guide. It draws controls without consuming the pointer stream; the normal ABI input callback continues to receive the gestures. The PC Core is discovered through the existing dynamic CorePluginRegistry and contributes the nfsmw-pc game entry from its verified runtime manifest.
- Runtime data folder: OAgin/Games/Need for Speed Most Wanted/, with Speed.exe, d3dx9_26.dll and the CARS/, FRONTEND/, GLOBAL/, LANGUAGES/, MOVIES/, NIS/, SOUND/ and TRACKS/ directories. server.dll and server.cfg remain optional staged files for LAN hosting; server.dll is still a private build-time input because the PC port generates its lifted LAN-server module from it.
- Runtime validation checks case-insensitive Speed.exe and d3dx9_26.dll names; the supported executable size and x86 PE32 signature; all required game-data directories and at least one .abk bank under SOUND/. server.dll and server.cfg are optional staged files for LAN hosting. The isolated builder separately verifies the exact supported Speed.exe SHA-256 and x86 PE32 server.dll/d3dx9_26.dll build inputs.
- Game staging preserves original path casing and resolves the declared primary/base files through the actual staged `FileEntry.relativePath`, while matching the manifest allow-list case-insensitively. This avoids failing on Android's case-sensitive private filesystem when a Windows installation contains `speed.exe`/`d3dx9_26.dll` with different capitalization.
- Input support includes the on-screen PC control guide, keyboard scan-code forwarding, controller sticks, D-pad, buttons and digital L2/R2 events. In menus, physical gamepad buttons/sticks are emulated as PC keyboard scan codes; when the game acquires DirectInput the adapter switches to the raw joystick state and releases its emulated keys. ABI v1 does not currently forward analog trigger axes, so L2/R2 are digital. Controller hot-unplug detection and rumble are not provided by the current host contract.
- Network identity: the PC port exposes a NetBIOS adapter identity to the game. The OAgin adapter now receives a 64-bit random value represented as 16 lowercase hexadecimal characters in launch JSON; OAgin persists it in app-private SharedPreferences with backup disabled, and the native plugin applies it before guest startup. This avoids duplicate NetBIOS identities between installations that use the same staged profile path. It is not an Android ID, hardware MAC or other platform device identifier.
- Persistent profile data: the generic launch JSON `saveDirectory` points to the profile's `user_files/` folder, a sibling of the replaceable `game/` staging directory. The PC build patch redirects Windows `AppData/Local`, `AppData/Roaming`, `Documents` and the emulated game registry file into this persistent root. The adapter verifies the directory exists, is writable and does not overlap the staged game folder. This prevents the launcher's normal game-data restaging from deleting Windows profile saves and video options.

The engine remains a **private user build**. Lifted code is generated from the owner's commercial PC executable and support modules; no game-derived native library, game file or private manifest may be committed or sent to a public Actions artifact/Release. The Core Store's public Release flow is intentionally not used for this target.

**Validation boundary:** source and manifest integration have been committed to the development branch, but the native ARM64 target has not been compiled, packaged or launched on a device. The previously inspected input set still lacks the correct d3dx9_26.dll and at least one SOUND/**/*.abk file in the self-hosted runner's private input directory. The supplied d3d9.dll is not a valid replacement for d3dx9_26.dll. No workflow build or gameplay success is claimed. Continue only after the missing owner-supplied inputs are available; run the isolated nfsmw-pc builder only, then verify the plugin ELF, manifest/install path, renderer, audio, controls, pause/resume and repeated launch on the target device.


## Private workflow output and regression verification — 2026-12-18

The PC builder emits its private runtime manifest as oagin-nfsmw-pc-runtime.json. The per-engine workflow now points its private-output verification step at that exact filename and at the same nfsmw-pc cache directory. It does not publish the private game-derived output as a public Core Release.

The complete PR validation run 50293736522 (commit ab71719e025702af1fa4e40bd48f49de8c205ef8) passed:
- 467 Python regression tests passed (2 skipped).
- Android application JVM tests and Java/Kotlin compilation passed.
- Shell syntax checks passed.

These checks validate repository integration and source contracts only. They do not compile the private PC native engine or verify the DXVK renderer, sound, gamepad, touch controls or gameplay on an Android device. Native compilation remains blocked until the private runner has the matching d3dx9_26.dll and at least one .abk sound bank under SOUND/. It also needs the owner-supplied server.dll in its private build-input directory for the optional LAN-server code-generation target. Run only the nfsmw-pc engine selection after those inputs are copied; do not select nfsmw-xbox or all-pending.
