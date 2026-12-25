# Star Wars: Shadows of the Empire (PC) — OAgin native engine status

**Branch:** `feature/sote-native-arm64-core`  
**Game target:** PC 1.1 / Windows PE32 input; not the N64 release.  
**Delivery target:** OAgin Core Host API v1 / Android ARM64.  
**Status:** native source foundation and isolated ABI build in progress; not playable.

## Verified private input evidence

The Reverse_enginering repository records the PC input as 338 directly tracked files / 353,156,753 bytes plus one verified chunked SAN movie reconstructed from two manifest chunks / 61,788,960 bytes. The main gameplay executable is `Sdata/Shadows.exe`, PE32/I386, 3,655,168 bytes. `SOTE.EXE` is tracked separately as a setup/launcher target and is not the gameplay target.

The existing read-only inventory reports 32/32 `DATA00.DLL`–`DATA31.DLL` files as PE32 and recognizes the 17 inspected SAN files as SMUSH `ANIM/AHDR` streams. These signatures are evidence for structural checks only; they do not establish the DATAxx resource table, compression, record or level formats. The full executable and game data remain in the private Reverse repository and runner cache.

## Current clean-room source

The new `sote-runtime` source tree is independently written and contains:

- a bounded PE32/I386 header inspector for DATA00–DATA31 (metadata inspection only; it never loads or executes Windows code);
- read-only top-level asset-header checks for SMUSH SAN, BMP, RIFF/WAVE and OggS;
- a small bounded JSON string-member reader for the OAgin ABI v1 launch request;
- an OAgin ABI v1 plugin entrypoint with the exact `star-wars-shadows` engine ID;
- host-side synthetic fixtures for valid and malformed file layouts;
- a dedicated self-hosted Android ARM64 build and 16 KiB ELF verification workflow.

The source does not contain proprietary assets, executable bytes, generated game code, Ghidra exports or decompiler output. It does not import the N64 recompilation project or the generated C from any PC static-recompilation project.

## Fail-closed readiness boundary

The ABI plugin deliberately refuses to create a game instance even when the expected data inventory is present. The data containers have not yet been decoded, and no title/menu, game loop, graphics renderer, audio mixer, physics, input mapping, save/load or level streaming exists. This prevents a blank Android window from being represented as a playable port.

The file `oagin-sote-runtime.template.json` is a development template only: `nativeBuildCompleted` and `native16kAligned` remain false, no native library hash is recorded, and it must not be packaged or released as a verified Core.

## Next technical gates

1. Complete the private Ghidra PE32 baseline for the hash-pinned PC 1.1 `Sdata/Shadows.exe`.
2. Inspect DATAxx PE exports and code paths in separate, individually bounded Ghidra projects; establish how the game selects and reads resource modules.
3. Build a clean-room DATAxx directory/table reader from measured file structures with synthetic fixtures and private real-file validation.
4. Implement exact readers for the observed bitmap, audio and SMUSH video variants; do not treat a recognized header as a decoded asset.
5. Establish the level/geometry/material formats and a first renderable scene.
6. Implement one verified gameplay path, then port the input, audio, pause/resume and save systems.
7. Only then change the plugin create callback from fail-closed to launchable and produce a distributable Core archive.

## Build isolation

The dedicated workflow `.github/workflows/sote-native-foundation.yml` builds only `star_wars_shadows_oagin_plugin` using NDK 28.2.13676358. It uses its own temporary build directories, host tests, Android ABI target and ELF verifier. It does not invoke the multi-engine matrix, the APK workflow, any other engine build, or the Reverse runner. No other engine output or cache is deleted or rewritten.

A successful compilation proves only the ABI/source foundation. It does not prove that the game starts, renders or is playable.


## ELF verifier regression coverage — 2026-12-25

The isolated SOTE build now tests its ELF verifier against synthetic
program-header output before the Android NDK build. The test suite checks
ELF64 little-endian AArch64 identity, a minimum 16 KiB alignment for every
PT_LOAD segment, and the exported `oagin_core_query_v1` symbol; negative
fixtures verify that an x86 ELF, a 4 KiB segment and a missing ABI symbol are
rejected. The verifier parses whitespace through regular expressions rather
than relying on fixed readelf column spacing.


## ABI-v1 launch identity validation — 2026-12-25

The SOTE plugin now validates all three launch identity/path strings provided
by the documented OAgin Core Host API v1 request: `engineId`, `gameId` and
`gameDirectory`. It accepts only `star-wars-shadows` /
`shadows-of-the-empire-pc`, then performs the existing read-only Sdata
inventory check. A valid inventory still fails closed with `-ENOTSUP` until
the asset decoders and gameplay runtime exist. Host-side tests cover the
engine/game identity strings and escaped game-directory path.


## PE32 fixture integrity and duplicate module rejection — 2026-12-25

The synthetic PE32 test image now reserves 512 bytes so its 224-byte Optional
Header fits entirely after the DOS stub, PE signature and COFF header. The
previous 256-byte image was too short for the declared optional-header size
and would have made the positive fixture invalid. The real inspector now
rejects duplicate case-insensitive DATA00–DATA31 module slots rather than
counting two filenames for one required module. Host regression coverage
checks both the corrected 32-module positive inventory and the duplicate
module negative case.


## ELF PT_LOAD alignment parser correction — 2026-12-25

The first isolated OAgin SOTE run passed all host-side game-data tests, then
failed the ELF-verifier regression. The verifier had parsed NDK
`llvm-readelf -l` narrow output as if every PT_LOAD header were on one line;
in the real two-line format, the last field of the first row is an address,
not `p_align`. The verifier now invokes `llvm-readelf -lW` so each program
header is emitted on one row, and it validates the final field as the
alignment. Synthetic ELF fixtures now use the wide format and retain negative
coverage for a 4 KiB segment. The Android plugin build had not started in the
failed run; no SOTE or other engine binary was produced.


## Clean ARM64 foundation build warning removal — 2026-12-25

The first successful isolated SOTE ARM64 build emitted one compiler warning:
the early `is_regular_non_link` helper was no longer used after the inspector
consolidated file checks through `symlink_status` during recursive traversal.
The dead helper has been removed. The prior build #6 had already passed host
tests, produced the ARM64 shared plugin, and passed ELF64/AArch64, 16 KiB
PT_LOAD alignment and ABI-query symbol checks; this cleanup removes the
warning without changing inspected-file behavior.
