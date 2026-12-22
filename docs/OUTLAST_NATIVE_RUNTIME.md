# Outlast Native executable-free runtime

**Date:** 2026-12-22  
**Engine ID reserved:** outlast-native  
**Status:** UE3 868/3 and 860/2 package-table parsers plus Android ARM64 static foundation build verified; real private package validation is still queued; not launchable

## Purpose and separation

The existing OAgin outlast Core uses the Linux GOG port and requires
Binaries/Linux/OLGame.x86_64. It remains unchanged.

The new project targets a different contract: run the user's legally owned cooked
Outlast game data without launching OLGame.exe, OLGame_R.exe or OLGame.x86_64.
It therefore needs a UE3 compatibility runtime and an Outlast-specific game layer,
not a wrapper around the original executable or an unrelated engine.

The public implementation lives in outlast-native-runtime/. Private game files,
Ghidra projects, decompiler results and per-file metadata stay in the private
Reverse_enginering repository and its self-hosted runner cache.

## Current native milestone

The current C++ library implements:

1. UE3 package-summary parsing for the two measured Outlast dialects: 868/3 and 860/2.
2. Compressed chunk and block-map validation with strict bounds.
3. Logical reads from uncompressed summary bytes and chunk blocks.
4. zlib and LZO1X block decoding.
5. FString/FName name-table parsing.
6. 28-byte import-table parsing and signed UObject package-reference validation.
7. Version-gated variable-length FObjectExport parsing for measured 868/3 and 860/2 packages through the exact DependsOffset boundary, including the two 32-bit halves of object flags, serial ranges, export flags, NetObjectCount array, GUID and U3unk6C.
8. Per-export DependsMap arrays from DependsOffset through HeaderSize, including count/reference bounds validation and exact byte accounting.
9. Per-package object-reference graph construction. Signed UE3 package indices are resolved to zero-based import/export nodes, recording import outer, export class/super/outer/archetype and DependsMap edges.
10. A package catalog built from read-only package snapshots. Standard import outer/name chains can resolve to a unique export in another registered package; package roots, missing packages/objects, ambiguous paths and invalid cycles are reported separately. Two cases remain explicitly unsupported rather than guessed: source imports whose outer is a positive local export, and target exports whose outer is a negative reference into that package's import table.
11. Bounded decompressed-block caching for repeated name/import/export/dependency reads.
12. Explicit full compressed-block verification, which forces each block through the zlib/LZO decoder and reports the verified block count and uncompressed byte total.
13. Bounded UE3 tagged-property framing for the measured 868/3 and 860/2 dialects. The reader handles the standard FName/type/DataSize/ArrayIndex header, StructProperty FName, version-gated BoolProperty value, ByteProperty enum FName, raw value bytes and the None terminator; bytes after the terminator remain an opaque native tail.
14. Host-side synthetic package tests cover malformed references, multi-block LZO, signed package graph edges, nested cross-package imports, missing/ambiguous/cyclic import paths, tagged-property framing on both dialects and a metadata-only Core.upk fixture.
15. Host-only `outlast_catalog_inspect` loads multiple package snapshots and emits aggregate package/import counts and resolution-status totals; full per-import paths remain in private runner output.

The supplied Core.upk metadata used to create the regression fixture is:

| Field | Observed value |
|---|---:|
| UE3 file / licensee version | 868 / 3 |
| Compression | LZO1X (flag 2) |
| Compressed chunks | 1 |
| Virtual chunk range | offset 129, size 219,916 |
| Physical chunk range | offset 145, size 59,106 |
| LZO block size | 131,072 |
| LZO block count | 2 |
| Compressed payload bytes | 59,074 |
| Name / import / export entries | 821 / 18 / 1,530 |

A second owner-supplied package, `AdminBlock_Persistent.upk`, has also been
header-inspected privately. It uses UE3 860/licensee 2 and LZO1X (flag 2), with
one compressed chunk containing five blocks. Its summary reports 442 names,
68 imports, 499 exports, `ImportOffset=13814`, `ExportOffset=15718`,
`DependsOffset=49674` and `HeaderSize=51670`. The table arithmetic is
consistent: 68 fixed 28-byte imports end exactly at ExportOffset. The
1,996-byte DependsMap region matches 499 32-bit count fields if all per-export
dependency lists are empty; that remains a header-derived hypothesis until the
public C++ reader confirms the actual references and trailing-byte count. The
five real LZO blocks and tables have not yet been decoded.

The header/table metadata fixture reproduces these structural values but uses
placeholder compressed bytes. It proves summary/chunk-map recognition only, not
successful decoding of the private game's LZO stream. A separate synthetic LZO
package test creates its own compressed data with the MIT decoder and verifies
a complete round-trip read. Synthetic export/dependency fixtures also verify
the version-868/3 record and per-export DependsMap layouts.

## Real private Core.upk validation gate

The private Reverse_enginering workflow
.github/workflows/outlast-native-package-validation.yml restores the owner-supplied
game files locally and builds the public outlast_ue3_inspect tool against the
actual OLGame/CookedPCConsole/Core.upk. It keeps the detailed JSON output and
all game-derived data in the private runner cache.

The public inspector now has an explicit --verify-all-blocks mode. The
private workflow invokes that mode for both packages before table parsing, so
all two Core.upk blocks and all five AdminBlock_Persistent.upk blocks must
successfully decode.

The private workflow also invokes outlast_catalog_inspect on both real package
files in one process after their individual table/graph receipts. It accounts
for all 86 import entries by resolution status and keeps the detailed object
paths and complete JSON report in the private runner cache. Only aggregate
status counts are written to the Actions summary.

At the latest status check on 2026-12-22, the newest private validation
run was still pending, and GitHub had not assigned it a runner job. Therefore
the actual Core.upk and AdminBlock_Persistent.upk LZO blocks, FName/import/export/
DependsMap records and cross-package import links have **not** yet been
confirmed by the public C++ reader. The metadata-only fixture and synthetic
tests are not substitutes for this gate.

For Core.upk the expected metadata is version 868/licensee 3, compression flag
2, one chunk with two blocks, 219,916 uncompressed bytes, 821 names, 18 imports,
1,530 exports and 1,530 per-export dependency entries. It also checks 6,120
DependsMap bytes, zero references and zero trailing header bytes.

For AdminBlock_Persistent.upk the expected metadata is version 860/licensee 2,
compression flag 2, one chunk with five blocks, 553,526 uncompressed bytes,
442 names, 68 imports, 499 exports and 499 per-export dependency entries.
It also checks 1,996 DependsMap bytes, zero references and zero trailing
header bytes. Full private reports stay in the runner cache; only non-sensitive
counts and validation outcomes are written to the Actions summary.

## Tagged-property format reference

The UE3 property-tag framing and version thresholds are cross-checked against
the public UEViewer format reference at
https://github.com/gildor2/UEViewer/blob/master/Unreal/UnObject.cpp#L3063-L3155.
That reference is used only to verify the serialized field order and threshold
concepts; the OAgin parser is independently authored, bounds every read by the
export serial range and leaves unknown value payloads opaque.

## Third-party LZO license decision

The upstream liblzo2 reference implementation is GPL-licensed. It is not
vendored into the MIT OAgin runtime. Instead, the project pins and vendors the
MIT-licensed C++ decoder from AxioDL/lzokay, commit
3827d2139dae9c962fec388ba6bb64fc3d263169. The original MIT notice
is preserved at outlast-native-runtime/third_party/lzokay/LICENSE. This source
is isolated as its own CMake library; no source files from the proprietary game
or from Ghidra output are involved.

## Isolated build and current verification

- The OAgin self-hosted Linux runner completed the host CMake/CTest regression suite.
- The same workflow compiled the static UE3 parser and pinned LZO1X decoder for NDK 27.3.13750724 / ABI arm64-v8a.
- Build script: scripts/build_outlast_native_android_arm64.sh.
- CI: .github/workflows/outlast-native-foundation.yml.
- The produced output is two static archives (UE3 parser and LZO decoder). They are not a Core Release and are not registered in the existing all-engine build matrix.
- The build does not create an APK, Core archive or playable engine, and does not invoke another engine's build.

A failure of this target cannot run or rebuild another engine. It does not
invoke the Android Gradle project or produce an APK.

## First-game-launch path

The first actual Outlast launch is a separate acceptance milestone, not a
consequence of successfully parsing Core.upk. Its dependency order is:

1. Pass real private LZO/table validation for Core.upk and
   AdminBlock_Persistent.upk, including full-block decode and package-local graph.
2. Pass the real two-package catalog import receipt and investigate any
   unsupported/ambiguous outer paths using private metadata and Ghidra.
3. Validate tagged-property framing against private export serial payloads
   from both package dialects; then add class-specific property-value decoding
   and UObject/class metadata with private fixtures.
4. Resolve cross-package imports and load the first cooked map's world/level
   and essential objects, including names, references, transforms and asset links.
5. Implement a minimal visible renderer and input path sufficient to enter a
   representative game scene; then add the required material, texture, mesh,
   animation and streaming support.
6. Add Outlast-specific player/camera, interaction, audio, game-state and
   checkpoint behavior, then integrate the runtime with OAgin Core Host API v1.

The first-launch target is a real interactive scene loaded from user-provided
Outlast data, without launching or depending on any original game executable.
A diagnostic CLI run, package-inspector success, static-library build or splash
screen alone does not count as a game launch.

## Not yet implemented

- Actual Outlast package imports have not yet been checked against the package catalog; standard import roots and nested import paths are covered only by synthetic fixtures. Both import-to-local-export outer paths and export-to-import outer paths remain explicitly unsupported. The private 86-import catalog receipt is still queued.
- Real private tagged-property parsing has not yet been confirmed against actual Outlast serial payloads; class-specific property-value decoding is not implemented.
- UObject/class metadata, reflection and object lifecycle.
- TFC/cache lookup and bulk-data streaming.
- Textures, meshes, skeletal animation, materials and shader translation.
- UnrealScript bytecode decoding and a bounded VM.
- UE3 resource systems, rendering, audio, physics, input and save/checkpoints.
- Outlast player/camera, night vision/battery, enemies/AI, scripted sequences,
  menus and game-specific behavior.
- OAgin Core Host API v1 plugin entrypoint and declarative manifest.
- Runtime/Core packaging, ARM64 16 KB ELF validation and physical-device tests.

## Acceptance rule

No outlast-native Core Release or launchable catalogue entry may be produced
until the engine can at minimum open the private Outlast packages, build a
consistent object graph and render/execute a representative playable level with
audio, input, save and lifecycle support. Parser success or an Android static
library build is not sufficient.
