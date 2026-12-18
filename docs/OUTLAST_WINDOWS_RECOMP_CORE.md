# Outlast Windows x86 recompiler route — OAgin Core feasibility

**Status: researched; not integrated or built.** This document records the Windows-data route discovered after the Linux Core correctly rejected the user's Windows-only GOG installation. It is not a claim that the Windows Core is ready.

## Candidate runtime

The relevant project is [VinTeRuS/outlast-re](https://github.com/VinTeRuS/outlast-re), which describes an Android port that statically recompiles Outlast's 32-bit Windows x86 code to C and runs it natively on Android ARM64, with a Win32 compatibility host and Direct3D 9 through DXVK. Its README says it needs the user's own PC/GOG files and supports Android 10+, arm64 and Vulkan 1.1; it recommends 6 GB RAM minimum and 8 GB. The project's latest published APK at the time of this review is v0.2.2 (2026-12-15).

Reviewed source reference:
- Repository: https://github.com/VinTeRuS/outlast-re
- Branch: `worktree-bringup`
- Commit: `50f5b6a8cf59f3c1d5790497462cc8063f24e163`
- Latest published upstream APK: https://github.com/VinTeRuS/outlast-re/releases/download/v0.2.2/outlast-0.2.2.apk
- Upstream README: https://github.com/VinTeRuS/outlast-re/blob/worktree-bringup/README.md

This is not a Windows emulator Core, and it does not run the Win64 executable. It is a static recompilation target specifically for **Binaries/Win32/OLGame.exe (PE32 x86)**. The separate `Binaries/Win64/OLGame.exe` is not compatible with this x86 recompiler.

## Exact game build requirement

The reviewed upstream source's `re/target.sha256` records this expected GOG Win32 executable:

```text
fc06a9d562ea41757fa7c95abae67c89fb4f56a9c970122fdef2f15758f2bb0d  Binaries/Win32/OLGame.exe
```

### User-supplied executable verified

On 2026-12-18, the user supplied `OLGame.exe` for preflight. The file was read locally and its result is:

- Size: `26,000,896` bytes.
- DOS signature: `MZ`; valid PE signature at `e_lfanew=0x148`.
- Machine: `0x014c` (`IMAGE_FILE_MACHINE_I386`).
- Optional-header magic: `0x010b` (PE32).
- Image base: `0x00400000`.
- Sections: `.text`, `.rdata`, `.data`, `.rsrc`, `.reloc`.
- SHA-256: `fc06a9d562ea41757fa7c95abae67c89fb4f56a9c970122fdef2f15758f2bb0d`.

**The supplied file's SHA-256 exactly matches the upstream `re/target.sha256` GOG Win32 target.** The executable-version/architecture preflight gate is therefore passed. The file itself remains only in the user's upload; it has not been added to the OAgin repository or any public Core.

A different GOG/Steam build must not be silently accepted; it requires its own recompiler function map and rebuilt native Core.

The upstream README's required runtime layout is:
- `Binaries/Win32/`
- `Engine/`
- `OLGame/`
- `extra/` with the Win32 support DLLs copied from the user's own installation: `PhysXCore.dll`, `PhysXCooking.dll`, `PhysXExtensions.dll`, `PhysXLoader.dll`, `NxCharacter.dll`, `APEX_Clothing_x86.dll`, `APEX_Destructible_x86.dll`, `ApexFramework_x86.dll`, `libogg.dll`, `libvorbis.dll`, `libvorbisfile.dll`, plus `msvcr100.dll` and `msvcp100.dll` from the user's installed 32-bit Visual C++ 2010 runtime.

These files remain user-provided. Neither the repository nor any public OAgin Core release may contain the commercial game installation or its extracted assets.

## Why an OAgin Core has not been produced yet

There are three independent gates:

1. **Upstream reuse permission.** The reviewed `VinTeRuS/outlast-re` repository has no root `LICENSE` file or explicit source-code license. Public visibility alone does not grant permission to copy, modify, create derivative works from, or redistribute its source. We therefore cannot vendor the project into OAgin or publish a re-packaged native binary as an OAgin Core without explicit permission or a suitable upstream license. See GitHub's licensing guidance: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository.
2. **Per-game recompilation inputs are absent from the upstream public source tree.** The native build expects the generated C files under ignored `build/recomp/` and the Ghidra function export at `re/functions.csv` (also ignored/not tracked), plus the matching extra-image function maps. The source checkout alone is not a reproducible build input. The public README explicitly says the game executable is needed; the Makefile also expects compiled SDL2, DXVK and FAudio dependency trees. The reviewed branch does not contain its referenced `android/build-deps.sh` / dependency bootstrap files.
3. **OAgin needs a distinct Windows-recomp adapter.** The existing `outlast` adapter intentionally loads the Linux x86-64 Lazy-JIT Core and validates `Binaries/Linux/OLGame.x86_64`. It must not be weakened to accept PE files. The Windows recomp route needs its own engine ID, PE32/i386 data inspector, isolated Android SDL Activity/manifest entry, native-library inventory and launch adapter. Its app-side Activity/host is not part of the current Linux Core.

The upstream latest release is a complete standalone APK, not a Core Store archive. It cannot simply be renamed to a Core or loaded by OAgin's existing legacy adapter.

## Intended OAgin architecture, once permission and build inputs are available

Keep the existing Linux Core unchanged. Add an independent `outlast-windows` engine path:
- A separate Android Activity and adapter in the OAgin APK, isolated from the Linux Outlast process.
- A separate native Core containing only the verified ARM64 port runtime libraries (expected core components from the upstream build are its `libmain.so`, SDL2, DXVK D3D9 and FAudio; the exact list must be obtained from the selected build and checked, not assumed).
- A strict manifest with exact native-library hashes, ARM64 ELF identity, 16 KB PT_LOAD alignment and dependency order.
- A Windows-data inspector that accepts only the approved PE32/i386 executable hash and the complete `Engine/`, `OLGame/` and `extra/` trees.
- A **local/private Core import/build path** for the game-derived native output. Do not publish a `libmain.so` generated from a user's proprietary executable as a public Core asset unless the relevant rights explicitly permit it.
- A separate per-engine build selector for `outlast-windows`; the normal app/package-only build must reuse the Linux Outlast Core and every other verified engine without rebuilding them.

The upstream Makefile's default ARM64 target uses ARMv8.2+RCpc and its Android library build links SDL2, DXVK and FAudio. A device-compatible OAgin build must explicitly choose a suitable ARM target (or supply a validated fallback), API level, and the 16 KB ELF linker flags, then run the same SHA/ELF/dependency checks used by OAgin Core installation.

## Next prerequisites

Before native integration can be completed:
1. Obtain explicit upstream permission or a source/binary license covering the needed integration and private Core packaging.
2. ~~Verify the user's `Binaries/Win32/OLGame.exe` SHA-256 against the pinned target above.~~ **Passed 2026-12-18:** the supplied file is PE32/I386 and its SHA-256 exactly matches the pinned GOG target. The Win64 executable is not a substitute.
3. Obtain the matching Ghidra function export (`re/functions.csv`) and extra-image recompilation metadata, or another upstream-approved reproducible build input. This is still missing.
4. Provide a licensed/reproducible source route and an Android NDK/Ghidra build host. The current execution environment has no Android SDK/NDK, Ghidra or adb, so no native build can be run here. Then build and validate only the Outlast Windows-recomp ARM64 runtime; integrate and package the OAgin Android host separately.

Until those gates pass, OAgin must continue to label the existing Linux Core as incompatible with the Windows-only installation. The external upstream APK may be used separately from its official Releases, but that does not make it an OAgin Core or establish OAgin device-playability.
