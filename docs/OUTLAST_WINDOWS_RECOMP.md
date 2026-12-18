# Outlast Windows x86 recomp Core — compatibility and build gate

**Status: BLOCKED — no Windows recomp Core has been built or published.**

This is a separate development track from the existing Linux x86-64 Outlast Core. It must not replace, rebuild, or change the existing `outlast` Core.

## 1. Intended architecture

The requested target is the user's GOG Windows installation, whose executable is:

`Binaries/Win32/OLGame.exe`

The existing OAgin Outlast Core is a different target. It validates and launches:

`Binaries/Linux/OLGame.x86_64`

That executable is Linux ELF64 / x86-64. The GOG executable is Windows PE32 / x86. They need different loader/runtime paths and separately versioned Core artifacts.

Proposed OAgin engine ID: `outlast-win32-recomp`.

Proposed behaviour:
- keep the current Linux `outlast` Core and its release immutable;
- build and publish the Windows recomp runtime as its own ARM64 Core only after the gates below pass;
- inspect the user's game executable and data tree before staging;
- never include proprietary Outlast game data or generated game-specific recompilation output in a public Core release;
- keep Windows recomp launch fail-closed until security review and real-device validation pass.

## 2. Upstream research snapshot

Candidate implementation reviewed: [VinTeRuS/outlast-re](https://github.com/VinTeRuS/outlast-re), branch `worktree-bringup`, commit `50f5b6a8cf59f3c1d5790497462cc8063f24e163`, release `v0.2.2`.

The upstream README describes an Android ARM64 port that statically recompiles the Windows x86 `OLGame.exe` to C, runs it with a Win32 host, DXVK for Direct3D 9, and SDL2. It says the game executable is required during build. At runtime it requires the owner-supplied `Binaries/Win32`, `OLGame`, and `Engine` directories, plus a list of 32-bit support DLLs.

The source configuration is specifically labelled **Outlast GOG 1.0a**. The pinned `re/target.sha256` value is:

`fc06a9d562ea41757fa7c95abae67c89fb4f56a9c970122fdef2f15758f2bb0d`

This hash is the expected `Binaries/Win32/OLGame.exe` input for that recompiler configuration. The user's description “GOG 1.0” is not enough to prove a match; the executable hash must be checked before invoking any game-specific code generation. If it differs, the current upstream configuration must not be used as if it supported that binary.

## 3. Blocking gates

### A. Source-code licensing

The GitHub repository metadata currently reports no declared license, and the reviewed repository tree has no root `LICENSE` file. The README's legal notice is a trademark / non-affiliation statement, not an explicit grant to copy, modify, vendor, or redistribute the implementation.

Therefore OAgin must not vendor this source, publish a derivative Core, or redistribute its compiled runtime until the author supplies explicit reuse and redistribution terms. This is a hard gate, not a build failure.

### B. Exact user executable

Before any recompilation, obtain the user's own `Binaries/Win32/OLGame.exe` and calculate SHA-256 locally. Compare it with the expected hash above. Do not upload, publish, or include this proprietary executable in the repository or public Actions artifacts.

A mismatch requires a separately reviewed recompiler configuration or a different supported game build; changing the expected hash alone is not compatibility support.

### C. Private game-specific build output

The recompiler generates game-specific native code from the user's executable. Such generated output must be treated as private user-owned build material, not as a generic redistributable engine binary. A public Core release cannot contain this output unless the relevant rights are established.

### D. OAgin integration and validation

After the licensing and executable gates are cleared:
1. implement a separate `outlast-win32-recomp` adapter / Core identity and a strict PE32 + data-tree inspector;
2. isolate its process and loader from the existing Linux Outlast runtime;
3. create a per-engine builder that accepts a local, user-owned executable path and never selects any other engine;
4. verify AArch64 ELF identity, dependencies, hashes, 16 KB page alignment, W^X and memory mapping boundaries;
5. run dedicated automated tests, then target-device tests for rendering, audio, input, storage, lifecycle and gameplay;
6. publish only an artifact whose distribution rights and user-data boundary are approved.

The existing Linux Core and its successful build artifacts must remain untouched throughout.

## 4. Current result

- Existing Linux x86-64 Outlast Core: unchanged.
- Windows recomp Core: **not built**.
- OAgin APK: unchanged.
- Public Core Release: not created.
- Physical-device Windows recomp launch: not verified.

This document records the investigated route and its blockers so the Windows path is not mistaken for a completed or launchable Core.
