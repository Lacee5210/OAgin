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
- `server.dll` — not restored or compiled by the new single-player Core target. LAN hosting is disabled for this first build, so this developer/game folder file is not required.
- d3dx9_26.dll — the local DirectX 9 runtime module; the builder verifies x86 PE32 before the pinned relocation and code-lifting step. Set OAGIN_NFSMW_PC_D3DX_DLL when it is stored outside the game folder.
- SOUND/**/*.abk — EA AEMS sound banks used to generate the guest callback module.

Optional overrides:
- OAGIN_PRIVATE_ENGINE_CACHE_ROOT
- OAGIN_NFSMW_XBOX_INPUT_DIR, OAGIN_NFSMW_XBOX_DEFAULT_XBE
- OAGIN_NFSMW_PC_INPUT_DIR, OAGIN_NFSMW_PC_SPEED_EXE, OAGIN_NFSMW_PC_SERVER_DLL, OAGIN_NFSMW_PC_D3DX_DLL
- OAGIN_BUILD_JOBS (defaults to 2)

The files must be supplied by the owner from a legally acquired copy. The build will stop before compilation if a required input is missing or does not match the selected version. Do not commit them, store them in Git LFS, include them in an OAgin source archive, or upload them to a public Actions artifact/Release.

## Build-time inputs versus final runtime requirements

The PC build inputs listed above are **development/build-time references** for Ghidra, pcrecomp and static recompilation. Their presence in the current build workflow must not be interpreted as a final runtime requirement. The requested final architecture is documented in [NFSMW_RUNTIME_INDEPENDENCE.md](NFSMW_RUNTIME_INDEPENDENCE.md): the installed Core must run without external `Speed.exe`, `d3dx9_26.dll` or `server.dll`, using only the user's game-data folders. The current upstream runtime still opens the first two files; embedding the required PE data/resource images and removing these file reads is a separate required implementation milestone. The first release may disable LAN hosting rather than require `server.dll`.

The Ghidra and private restore workflow in PR #41 prepares the developer-side inputs only. The branch now also contains a build-time PE-image generator and a source patcher that replace the external Speed/D3DX file reads with native-library embedded data and make the LAN server optional. These scripts have regression fixtures, but the upstream-source patch and resulting ARM64 binary have **not yet passed the self-hosted build or device test**; do not claim runtime independence or a playable OAgin Core until those gates pass.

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


## Owner-supplied PC input inspection — 2026-12-16

The following files were uploaded for inspection in the development conversation. They were checked locally; no commercial game binary or configuration file was committed, placed in Git LFS, or uploaded to a public Actions artifact/Release.

| Uploaded file | Inspection result | PC builder status |
|---|---|---|
| `speed.exe` | x86 PE32; SHA-256 `80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c` | Exact supported executable hash; accepted by the input identity check. |
| `server.dll` | x86 PE32; SHA-256 `c4fdd0e9e779be7f4be7728b03339eda4fd27248ceb9d2c640403b8fc90587ff` | Meets the builder's x86 PE32 architecture check. |
| `d3d9.dll` | x86 PE32; SHA-256 `ffa6ccbf0477825fb94f954a1f1669c75ccafaa9a86ded8c1ccb8531edaf56eb` | Does **not** satisfy the required `d3dx9_26.dll` input; the builder prepares this separate module for code generation. Do not rename or substitute it based only on the shared DirectX 9 naming. |
| `server.cfg` | Text configuration file; SHA-256 `b91b1c448d189db45437a165dc41a1511057a0525b8ad31780b9c5ff75b44a7c` | Not consumed by the current PC ARM64 build script. |

**Remaining PC inputs:** the correct x86 PE32 `d3dx9_26.dll` and at least one EA AEMS `.abk` sound bank under the game's `SOUND/` directory. The PC builder fails before code generation when either input is absent.

**Historical runner handoff note (2026-12-16):** at that time, conversation uploads had to be copied manually to the private runner directory. This was superseded on 2026-12-20 by the private `Reverse_enginering` repository restore step documented below. The current workflow retrieves the owner's ZIP using the `REVERSE_ENGINEERING_READ_TOKEN` Actions secret (or a suitable `OAGIN_RELEASE_TOKEN`), verifies its SHA-256 and extracts the build inputs into `$RUNNER_WORKSPACE/oagin-private-game-data/nfsmw-pc-reverse-repo/`. No manual copy into the legacy `nfsmw-pc/` folder is required for the new workflow.

**Build state:** these inspections validate inputs only. They do not mean the PC native ARM64 compilation has run or that an OAgin game-launch adapter exists. Keep the PC runtime unbuilt/unplayable until the isolated builder, ARM64 ELF verifier, OAgin host integration and real-device tests pass.

## 2026-12-20 — private Reverse_enginering upload recovery and Ghidra-assisted PC build

The owner has uploaded `need-for-speed-most-wanted-black-edition.zip` to the private repository [`Lacee5210/Reverse_enginering`](https://github.com/Lacee5210/Reverse_enginering). The repository's `RE_UPLOAD_MANIFEST.json` identifies this as a 2,440,785,637-byte upload split into 52 ordered 45 MiB Git objects; the original ZIP SHA-256 is `697afeae80e3d15ec70a541dc0f0810731476cc6e5a137b76b9f4505fd98ec87`. This is the owner-supplied game installation archive, not the recompiler source tree. The ARM64 recompiler and DXVK source revisions remain the pinned public upstream projects listed above.

The isolated `nfsmw-pc` workflow now has a private input-recovery stage. It reads the private repository using the Actions secret `REVERSE_ENGINEERING_READ_TOKEN`. A `OAGIN_RELEASE_TOKEN` fallback is used only if that token also has Contents: read access to the private repository. If neither credential has access, the restore step stops before extraction/build and asks for the read-only secret. The script validates the upload manifest and each chunk length/order/path, streams the chunks into a private ZIP on the self-hosted runner and verifies the complete ZIP length/SHA-256 before extraction. It extracts only the exact supported `Speed.exe`, x86 PE32 `d3dx9_26.dll`, and `SOUND/**/*.abk` AEMS sound banks. The `server.dll` is intentionally omitted because LAN hosting is disabled. Unsafe ZIP paths and symbolic links are rejected. The complete commercial game archive and unrelated game data are not extracted into the OAgin checkout and are never uploaded to Actions artifacts or public Releases.

Before native compilation, `scripts/analyze_nfsmw_pc_with_ghidra.sh` locates the runner's installed Ghidra `analyzeHeadless` executable and imports the three PC PE32 modules into a private project keyed by their input hashes. The Ghidra post-script exports function/address/signature/calling-convention metadata into the runner's private cache. The aggregate summary SHA-256 is included in the PC code-generation cache key and the native provenance manifest, allowing the recompiler build to be tied to the exact Ghidra-reviewed inputs. Ghidra projects, JSON summaries and logs remain under `oagin-private-engine-cache/nfsmw-pc/ghidra/`.

The existing PC builder then uses its pinned PC recompiler, pcrecomp patches, NFSU2 Android/DXVK preparation, DXVK Native sources and NDK r28c. It builds only `nfsmw-pc`; it does not select or rebuild `nfsmw-xbox`, Quake 4, GZDoom, DOOM 3 BFG, FTEQW or any other engine. The seven PC-specific ARM64 shared libraries are checked for ELF64/AArch64/ET_DYN and 16 KB PT_LOAD alignment and SHA-256. A private USTAR/GZIP bundle plus checksum is kept on the self-hosted runner under `oagin-private-engine-cache/nfsmw-pc/`; no public Core Release or Actions artifact is created.

**Important integration boundary:** the pinned upstream PC project has its own Android `GameActivity extends NativeActivity`, launcher, touch/gamepad controls and native app-glue entry point. The current OAgin builder compiles only the native library set; it does not package or register that upstream Android app. OAgin still needs a compatible NativeActivity/Core loader, lifecycle/Surface handoff, JNI host, OAgin-owned private game-data staging and its own touch/controller integration before this can become an installable/playable OAgin Core. The upstream repository has no root-level LICENSE file and directs readers to file-level licensing, so its Java launcher/host sources must not be copied wholesale into OAgin without an explicit license review. The private native bundle is not to be added to the playable catalogue or marked device-tested until that OAgin host integration and real-device launch/gameplay checks are complete. The runtime provenance must retain `androidDeviceSmokeTested=false` and `publicRedistributionAllowed=false`.

If the ZIP does not contain the exact supported `Speed.exe`, matching `server.dll`, a valid x86 `d3dx9_26.dll`, or at least one AEMS `.abk` file, the private restore stage stops before Ghidra/native compilation and reports the missing category. In particular, `d3d9.dll` is not accepted as a substitute for `d3dx9_26.dll`.
