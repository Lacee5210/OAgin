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

These scripts create and verify ARM64 native libraries; they do **not** yet register a working NFS launcher in OAgin. In particular:
- The Xbox upstream builds an SDL3-backed libmain.so; OAgin still needs its own Activity/JNI and data-staging adapter.
- The PC upstream builds libnfsmw_android.so, diagnostics and driver-hook libraries; OAgin still needs its own NativeActivity/Surface lifecycle, JNI bridge, game-data staging and input/control adapter.

Keep both runtimes out of the playable game library until those host adapters, package inventories, renderer/audio/input lifecycle and real-device gameplay checks have passed. CI ELF validation must not set androidDeviceSmokeTested=true or mark either edition playable.
