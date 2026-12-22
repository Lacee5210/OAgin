# Outlast Native executable-free runtime

**Date:** 2026-12-22  
**Engine ID reserved:** outlast-native  
**Status:** UE3 package metadata/tables parser and Android ARM64 static foundation build verified; real private Core.upk validation is still queued; not launchable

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

1. UE3 868 / licensee 3 package-summary parsing.
2. Compressed chunk and block-map validation with strict bounds.
3. Logical reads from uncompressed summary bytes and chunk blocks.
4. zlib and LZO1X block decoding.
5. FString/FName name-table parsing.
6. 28-byte import-table parsing and signed UObject package-reference validation.
7. Variable-length UE3 868/3 FObjectExport parsing through the exact DependsOffset boundary, including the two 32-bit halves of object flags, serial ranges, export flags, NetObjectCount array, GUID and U3unk6C.
8. Per-export DependsMap arrays from DependsOffset through HeaderSize, including count/reference bounds validation and exact byte accounting.
9. Per-package object-reference graph construction. Signed UE3 package indices are resolved to zero-based import/export nodes, recording import outer, export class/super/outer/archetype and DependsMap edges. Cross-package import resolution remains future work.
10. Bounded decompressed-block caching for repeated name/import/export/dependency reads.
11. Explicit full compressed-block verification, which forces each block through the zlib/LZO decoder and reports the verified block count and uncompressed byte total.
12. Host-side synthetic package tests, including malformed references, multi-block LZO round trips, signed import/export graph edges and a metadata-only fixture matching the supplied Outlast Core.upk chunk map.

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
private workflow invokes that mode before parsing package tables, so it must
successfully decode both physical LZO blocks rather than infer success from
table reads that may touch only the first block.

At the latest status check on 2026-12-22, validation run 50998285831 was
still pending, and GitHub returned no runner-assigned job for it. Therefore
the actual Core.upk LZO blocks, FName/import/export records and DependsMap have
**not** yet been confirmed by the public C++ reader. The metadata-only fixture
and synthetic LZO tests are not substitutes for this gate.

The private workflow additionally invokes the package-local object graph
builder and verifies its 18 import nodes and 1,530 export nodes. It validates
the graph edge count against the safe maximum implied by the measured table
counts, but does not publish any package names or object payload metadata.

The expected package metadata is version 868/licensee 3, compression flag 2,
one chunk with two blocks, 219,916 uncompressed bytes, 821 names, 18 imports,
1,530 exports and 1,530 per-export dependency entries. The workflow also checks
the observed DependsMap accounting: 6,120 consumed bytes, zero references and
zero trailing header bytes. The full private report stays private; only
non-sensitive counts and validation outcomes are written to the Actions summary.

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

1. Pass the real private Core.upk LZO/table validation gate above.
2. Validate the same reader against at least one additional cooked Outlast
   package, then resolve the measured import/export/dependency references into
   a package graph.
3. Implement bounded UE3 tagged-property and UObject/class deserialization,
   with synthetic fixtures and private package validation.
4. Load the first cooked map's world/level and essential objects, including
   names, references, transforms and asset links.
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

- Cross-package import resolution and complete package dependency graph construction.
- FObjectExport serial payload and UObject/property deserialization.
- Tagged properties, class metadata and reflection/object lifecycle.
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
