# Star Wars: Shadows of the Empire — Android ARM64 port plan

## Scope and input boundary

Target the PC 1.1 release recorded in the private reverse-engineering inventory. The Windows launcher, `Shadows.exe`, `SOTE.EXE` and `DATAxx.DLL` files are analysis inputs, not runtime dependencies for the final Android build. The target is a native Android ARM64 implementation that reads user-provided game data. It is not a Wine/Winlator wrapper, EXE launcher or Windows DLL loader.

The private source inventory contains the primary executable, 32 `DATA00.DLL`–`DATA31.DLL` modules, game movies and audio assets. Commercial assets, exact private addresses, Ghidra project databases, proprietary strings/field offsets and game-derived decompiled code remain outside the public OAgin repository.

## Ghidra evidence accepted so far

The private `Reverse_enginering` repository holds the hash-bound Ghidra project/report cache. The primary `Shadows.exe` analysis records 1,125 functions. Every DATA module has an independent Ghidra project and has been individually analysed; each records 77 function entries and the two expected loader exports. The latest one-module-at-a-time run completed DATA31 and validated 33 reference/nested-data report pairs (the primary executable plus all 32 DATA modules).

The aggregate, bounded reports show that the loader stubs are small data-reference stubs rather than self-contained loading routines. Their referenced data leads to a 128-byte parent structure with 20 immediate components; most modules resolve 16 scalar-valued image-base-relative pointer candidates. A further bounded scan finds 23 nested components in the common profile. A small number of modules have one unresolved pointer candidate. These are aggregate shape observations, not proof of each field's meaning, offsets, encoding or use at runtime.

Therefore this plan does not hard-code a C struct from the aggregate counts. Any subsequent field interpretation must be supported by private Ghidra evidence, independently validated file examples and clean-room synthetic fixtures. Do not copy game-derived machine code or decompilation output into the public project.

## Implemented foundation

`shadows-runtime/src/main/jni` now contains a portable C++17 PE32 metadata reader. It accepts a byte buffer, checks MZ/PE32/I386, validates optional headers/section bounds and maps RVAs with strict bounds. It enumerates named exports, rejects malformed/duplicate names and invalid ordinals, detects forwarded exports, and requires `GetTheDataStub` plus `GetLevelStub` to be executable non-forwarded exports for a DATA module.

The parser treats each Windows DLL strictly as an inert byte sequence. It never uses the operating system loader and does not execute x86 code. Synthetic tests cover valid DATA modules, all 32 module identifiers, PE32+/wrong-machine rejection, malformed headers/sections/export tables, out-of-range ordinals, duplicate or missing exports, forwarders, non-executable export targets and truncated inputs. A host-only `oagin_shadows_data_probe` executable provides bounded, read-only validation of individually supplied DATA modules; it caps input size at 512 MiB and does not print private addresses or strings. Its pointer-candidate census scans only readable, non-executable, file-backed sections, distinguishes absolute addresses from image-base-relative values, and stops at 16 MiB or 65,536 candidates. These are candidates for further Ghidra correlation, not asserted game fields.

An isolated runner script builds host tests and an Android `arm64-v8a` static archive using NDK `28.2.13676358`. Its cache is confined to `.cache/shadows-data-reader`; it has an 8 GiB free-space guard and does not clean other engines. The accompanying workflow triggers only on this feature branch and these source/doc paths. This milestone is not an installable Engine Core.

## Remaining work and acceptance gates

1. Run the independent host regression suite and ARM64 static cross-build; inspect the object ABI and verify the build has not touched any other Engine Core.
2. Correlate Ghidra metadata with the private module inventory/export/import contracts. Publish only verified format rules and tests; exact addresses, offsets, values, symbols and game strings remain private.
3. Implement format readers incrementally, each with malformed-input tests, size/overflow limits and fixtures independent of proprietary game data.
4. Reconstruct the platform-neutral game runtime, resource management, rendering, audio, input and save/config behavior. Each subsystem needs separate tests before integration.
5. Implement the OAgin Core Host ABI v1 plugin and runtime manifest only after an actual native ARM64 game runtime exists. Then build and publish this Core alone; do not rebuild other engines or the base APK merely to update this engine Core.
6. Validate the full game using user-supplied data on a physical Android device. A successful static-library build or parser test is not a playable-game acceptance result.

## Current status

- Ghidra inventory/analysis: complete for `Shadows.exe` and DATA00–DATA31, with 33 accepted per-target report sets.
- Portable PE32/DATA metadata reader: implemented; local synthetic host tests pass.
- Android ARM64 static-library build: isolated runner workflow passed (NDK 28.2.13676358 / API 29, ELF64/AArch64 verified).
- Host-only real-DATA probe: passed all 32 private modules on reverse runner workflow #7 (512-MiB per-file cap; read-only validation).
- Bounded pointer-candidate census: OAgin workflow #7 passed; private workflow #9 scanned all 32 modules without truncation (307,841 aggregate candidates). Five low-density DATA modules each retain one unresolved parent/nested Ghidra candidate. The private read-only follow-up found each value matches 17–31 other DATA images and the main executable when added to their preferred image bases, so no unique target can be inferred; no pointer or field offset is hard-coded.
- DATA semantic decoder, game runtime, renderer/audio/input/save and Core Host plugin: not yet implemented.
- Installable OAgin Core / APK: not yet produced.
