# Outlast Native executable-free runtime

**Date:** 2026-12-22  
**Engine ID reserved:** outlast-native  
**Status:** UE3 868/3 and 860/2 package parsing, three-package import/ObjectProperty/Archetype metadata validation, bounded property codecs and reflection metadata census are verified. The bounded UEnum `Next + TArray<FName>` decoder passes synthetic tests and the Outlast-only ARM64 build, but private validation has not accepted the actual Core.upk Enum-class serial tails; the 868/3-specific native prefix remains unidentified. UClass field decoding and the playable runtime remain in progress; not launchable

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
10. A package catalog built from read-only package snapshots. Standard import outer/name chains can resolve to a unique export in another registered package; source-side chains may alternate between import and local-export nodes when they terminate at an imported package root. Package roots, missing packages/objects, ambiguous paths and invalid cycles are reported separately. Target exports whose outer is a negative reference into that target package's import table remain explicitly unsupported rather than guessed.
11. Bounded decompressed-block caching for repeated name/import/export/dependency reads.
12. Explicit full compressed-block verification, which forces each block through the zlib/LZO decoder and reports the verified block count and uncompressed byte total.
13. Bounded UE3 tagged-property framing for the measured 868/3 and 860/2 dialects. The reader handles the standard FName/type/DataSize/ArrayIndex header, StructProperty FName, version-gated BoolProperty value, ByteProperty enum FName, raw value bytes and the None terminator; bytes after the terminator remain an opaque native tail.
14. Typed primitive values plus two exact-size StructProperty layouts: 12-byte Vector (three IEEE-754 binary32 X/Y/Z components) and 12-byte Rotator (three signed 32-bit Pitch/Yaw/Roll angle units). Both retain their original serialized bytes. Unknown struct names and mismatched sizes stay opaque; no general struct/array/map/delegate serializer is inferred.
15. Host-side synthetic package tests cover malformed references, multi-block LZO, signed package graph edges, nested cross-package imports, missing/ambiguous/cyclic import paths, tagged-property framing and both struct codecs on both dialects, wrong-width/unknown-struct preservation, and a metadata-only Core.upk fixture.
16. Host-only `outlast_catalog_inspect` loads multiple package snapshots and emits aggregate package/import counts and resolution-status totals; full per-import paths remain in private runner output.
17. Host-only `outlast_payload_inspect` attempts bounded tagged-property framing for every export with serial data. It reports private aggregate success/failure counters, property-type and class histograms, decoded versus opaque value totals, decoded versus opaque StructProperty totals, a complete per-StructProperty-name histogram and native-tail byte counts. Full class/error/struct-name histograms are written only to the private runner cache; one unsupported export does not abort the rest of the package scan.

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

A second owner-supplied package, `AdminBlock_Persistent.upk`, was also
validated by the public C++ reader in private workflow #27. It uses UE3
860/licensee 2 and LZO1X (flag 2); all five real LZO blocks (553,526
uncompressed bytes), 442 names, 68 imports, 499 exports and 499 DependsMap
entries were decoded. The 1,996-byte DependsMap region was confirmed to contain
499 count fields, with zero dependency references and zero trailing header
bytes. Its package-local object-reference graph also passed validation.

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

The real-package gate completed successfully in private workflow
[run #27](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51175706721)
on 2026-12-22. The public C++ reader decoded both real package streams and
verified all seven LZO blocks: two in Core.upk and five in
AdminBlock_Persistent.upk. It parsed the measured FName/import/export/
DependsMap tables and built both package-local object-reference graphs.
Core.upk's graph contains 3,071 edges. The shared two-package catalog
accounted for all 86 import records by explicit resolution status; this does
not claim that every reference resolved to a concrete export. The complete
reports and detailed object paths remain private on the Reverse runner.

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

1. **Completed:** pass real private LZO/table validation for Core.upk and
   AdminBlock_Persistent.upk, including full-block decode and package-local graphs.
2. **Completed with explicit statuses:** load both real packages in the shared
   catalog and account for all 86 import records. The full game package set and
   every external reference are not yet resolved.
3. **Completed:** run `outlast_payload_inspect` against both real packages in
   the private Reverse runner and pass package identity, version/export-count
   and parser-accounting checks. The full per-class/per-error output remains
   private. **Next:** add verified class-specific property decoding and
   UObject/class metadata using the private findings and validated code evidence.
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

- The real Core.upk and AdminBlock_Persistent.upk imports were loaded into one catalog and all 86 records were accounted for by resolution status. This is not a full catalog of every Outlast package and does not claim that every external import resolves.
- The bounded tagged-property scanner completed against the actual Core.upk and AdminBlock_Persistent.upk serial exports in private workflow [run #39](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51419244887); its non-sensitive accounting checks passed. The new exact-size Vector/Rotator codecs are synthetic-tested and pending a fresh real-package StructProperty count check. Other compound/class-specific values remain opaque; failures are counted independently and detailed parser/class histograms remain private.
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



## 2026-12-23 — export-serial payload inspection tool

Added the host-only `outlast_payload_inspect` executable to the Outlast-native CMake project. It reads the validated package tables, iterates every export with serial data, and attempts the existing bounded tagged-property parser independently for each export. A failure on one export is counted and recorded rather than aborting the rest of the scan. The report accounts for serial exports, parsed/empty/non-empty property blocks, parser failures, total properties, typed versus opaque values, and post-None native-tail bytes. It also contains class/property-type and parser-error histograms for private diagnosis.

The full JSON report contains game-derived class identifiers, export indices and parser diagnostics. It must therefore be redirected to the private Reverse runner cache; only aggregate counters may appear in an Actions summary. The tool does not write game-derived data into the source checkout.

Isolated OAgin workflow [run 51334011630](https://github.com/Lacee5210/OAgin/actions/runs/51334011630) passed on 2026-12-23:
- host CMake build succeeded, including the new inspector;
- CTest passed 2/2 tests (the existing parser suite and inspector usage contract);
- the independent Android `arm64-v8a` static UE3 library build passed with NDK 27.3.13750724;
- the source checkout scan confirmed no commercial game data was added.

At the time of this initial tool-build milestone, real-game property framing had not yet been checked. The subsequent private Reverse validation is recorded in the later section below: it invoked the scanner for both owner-supplied packages and retained the detailed JSON reports outside the public checkout.



### Follow-up compile correction — failure sample class scope

The first extended payload-inspector CI run, [51334455136](https://github.com/Lacee5210/OAgin/actions/runs/51334455136), caught a compile-time error before any game data was opened: the indexed failure-sample path referenced `class_name` without retaining the class-name value outside the per-export parse `try/catch`. The scanner now resolves that name once before parsing and reuses the same value for both the class histogram and the private failure sample/error histogram. This change only fixes the local scope and does not alter parsing behavior. The host tests and isolated ARM64 build must pass again before the private payload scan is considered ready.


## 2026-12-23 — indexed payload-failure diagnostics compile verified

The follow-up build after the missing `class_name` scope correction passed in
isolated OAgin workflow
[51334792942](https://github.com/Lacee5210/OAgin/actions/runs/51334792942):

- Host CMake compilation succeeded, including `outlast_payload_inspect`.
- CTest passed 2/2 tests.
- The script contract check passed.
- The dedicated Android `arm64-v8a` static UE3 build passed with NDK
  27.3.13750724.
- The public checkout scan found no commercial game data.

The preceding failed compile (run
[51334455136](https://github.com/Lacee5210/OAgin/actions/runs/51334455136))
was isolated to an undeclared local class-name variable in the failure-report
path. The corrected scanner resolves that class name once before parsing and
reuses it for the class histogram and indexed private failure samples. No
private game package was opened by the failed run.

The scanner source is now ready for the separate private Reverse workflow.
Actual tagged-property parsing success/failure on real Outlast serial payloads
must still be measured by that private scan. The successful Android output is
still a static parser/runtime foundation, not a Core archive or playable
engine.


## 2026-12-23 — private payload scan and mixed import/export outer paths

The private Reverse_enginering workflow
[run #30](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51334607153)
completed `outlast_payload_inspect` for the real Core.upk and
AdminBlock_Persistent.upk serial exports. The private workflow verified the
package identities, measured UE3 versions/export counts and parser accounting
invariants. Detailed object identifiers, class/error histograms and per-export
failure samples remain only in the private runner cache. A successful scan job
does not imply that every property payload was decoded.

The public package catalog now follows a source import outer through positive
references into local exports and can continue through export outers until it
reaches an imported package root. The path builder uses separate visited sets
for import and export nodes, so cycles that cross the two tables are rejected.
Package snapshot registration now validates export outer references before
the catalog accepts the snapshot. Regression tests cover a complete mixed
import/export path, a mixed cycle and an out-of-range export outer.

The new outer-path capability is validated by synthetic host fixtures only.
It does not yet prove that every real Outlast cross-package reference resolves.
Exports in the target package whose outer points into that package's import
table remain explicitly unsupported; a recursive multi-package outer resolver
is still required. The native runtime is not playable and no Core package or
APK is produced by this milestone.


## 2026-12-23 — mixed outer-chain change verified on Android ARM64

Commit `9d7c2109913fac14eb64f6cbafea5ac80e5d65a6` adds source-side
outer traversal through local exports, bounded mixed import/export cycle
detection, and export-outer index validation. The change was verified by the
isolated Outlast-only workflow
[run #74](https://github.com/Lacee5210/OAgin/actions/runs/51337313924):

- Host parser/catalog compilation succeeded.
- CTest passed 2/2 tests, including the expanded catalog regression executable.
- The standalone UE3 parser test executable passed.
- The dedicated Android `arm64-v8a` static build succeeded with NDK
  27.3.13750724.
- The source checkout check confirmed no commercial game data was present.

This remains a static parser/runtime foundation only. It does not create an
APK or Engine Core and does not establish a playable first launch.


## 2026-12-23 — Private real-package verification baseline (#35 / Ghidra #75)

The private Reverse_enginering repository has now completed two separate Outlast validation gates:

- [Ghidra baseline #75](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51400898369) completed its 40-test preflight, restored and verified the pinned private input set, inventoried the UE3/Wwise package headers, passed the Python Core.upk table/compression checks and completed the normalized headless-analysis export receipt. Detailed Ghidra metadata and the project remain in the private runner cache.
- [Native package validation #35](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51397863604) built the host C++ inspectors, passed CTest 2/2, decoded all seven real LZO blocks across Core.upk and AdminBlock_Persistent.upk, parsed the measured 868/3 and 860/2 tables and package-local graphs, accounted for all 86 import references by explicit resolution status, and passed the bounded serial-payload accounting/profile gate.
- The native validation used public source commit `42b570921dc960b3c762db1bf18792fc52465c6c`. The real payload scan is a framing/accounting result only: class-specific compound values, UObject reflection, UnrealScript, map loading and gameplay remain unimplemented.
- Full game data, Ghidra exports, class/property identifiers, export indices, source offsets, parser-failure samples and serialized bytes remain private. No game-derived reports or binaries are part of the public branch.

The next code increment should implement one evidence-backed property-value family at a time in `outlast-native-runtime`, with strict bounds and synthetic tests, then run the isolated Outlast-only host/ARM64 validation and the private package scan again. Do not start the renderer, create an Engine Core archive or mark the engine playable until UObject metadata, import resolution and first-map requirements have been validated.


## 2026-12-24 — bounded Vector and Rotator StructProperty codecs

The C++ reader adds two narrowly scoped StructProperty value decoders after
the successful private native validation #39 and Ghidra baseline #78:

- `Vector` is decoded only when its struct FName is exactly `Vector` and its
  DataSize is exactly 12 bytes; the payload is three IEEE-754 binary32 values
  ordered X, Y, Z.
- `Rotator` is decoded only when its struct FName is exactly `Rotator` and its
  DataSize is exactly 12 bytes; the payload is three signed 32-bit integer angle
  units ordered Pitch, Yaw, Roll.

No unit conversion, axis remapping or normalization is applied at this package
serialization layer. The original raw value bytes remain attached to each
property. Unknown struct types and wrong-sized known structs remain opaque.
Synthetic regression fixtures cover both measured dialects (868/3 and 860/2),
and negative cases assert that unrecognized layouts are preserved verbatim.

The private payload inspector adds aggregate-only decoded/opaque StructProperty
counters. The Reverse validation workflow checks that their sum equals the
StructProperty histogram count and prints only those two generic totals. It
must not publish class/property names, export identifiers, offsets, or serialized
values.

The source is still not a playable engine: class-specific object layouts,
UObject reflection/construction/lifecycle, package-wide resource resolution,
UnrealScript, world/asset decoding, renderer, audio, physics, input, saves,
Core Host API integration and device acceptance remain unfinished. The
automatic Android build is consolidated into the single Outlast foundation
workflow; the duplicate ARM64 workflow remains available only through manual
dispatch. No other engine, APK or distributable Core is built by this change.


## 2026-12-24 — real StructProperty acceptance and ARM64 ELF verification

Private Reverse validation [#40](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51563661430)
completed successfully using public Outlast-native source commit
`71279e27682a9a412605973885f111c32b71b268`. The owner-supplied input cache
was revalidated by direct-tree and chunked-file SHA-256 checks before use.
The host C++ inspector passed CTest 2/2, decoded the actual two Core.upk LZO
blocks and five AdminBlock_Persistent.upk LZO blocks, validated both measured
package dialects, and completed package-local graph, cross-package import/
ObjectProperty, payload framing and StructProperty decoded/opaque accounting
gates. The workflow completed its privacy checks; detailed reports remain in
the private runner cache.

The public Outlast-only ARM64 workflow [#90](https://github.com/Lacee5210/OAgin/actions/runs/51563475040)
passed host CTest, configured NDK 27.3.13750724, compiled all UE3 source objects
and linked both static archives. It then failed in the shell's textual
`llvm-readelf | grep AArch64` post-link check for `object_graph.cpp.o`.
That run did not print the object's ELF header or numeric machine code, so it
does not establish whether the extracted object was for the wrong target or
the textual check was inconclusive.

The architecture gate is being replaced with a small Python ELF-header reader
that explicitly checks ELF64, little-endian encoding, header version/size and
`e_machine == 183` (AArch64), and reports the actual machine value on failure.
Dedicated synthetic tests cover accepted AArch64 and rejected x86-64, 32-bit,
big-endian, invalid/truncated and malformed headers. The next isolated
Outlast-only CI run is the acceptance gate for this correction.

No other engine, APK, commercial game file or distributable Outlast Core was
built by this change. The existing Linux Lazy-JIT Outlast Core remains
unchanged.


## 2026-12-24 — private StructProperty type census

The real-package scan #40 passed the known Vector/Rotator accounting gate.
The next diagnostic increment adds a complete StructProperty struct-name
histogram to the private JSON report. It is counted for every successfully
framed property, independently from the bounded diagnostic sample list, and
must sum exactly to the aggregate StructProperty type count.

The Reverse workflow's privacy-safe formatter exposes only family totals for
a fixed allowlist of generic UE3 structures. Unknown and game-specific
struct names are collapsed into one `other_struct_types` count. The raw name
map and all class/property/object metadata remain in the private runner cache.
The census is used only to select the next evidence-backed decoder; no new
runtime struct layout is inferred or decoded by this change.


## 2026-12-24 — ARM64 build #92, private payload census #41 and Ghidra #79

The isolated Outlast-native build [#91](https://github.com/Lacee5210/OAgin/actions/runs/51565362396)
passed after replacing the ambiguous textual `readelf | grep` architecture
check with a bounded ELF64 header parser. The next payload-inspector update
was built and verified in [#92](https://github.com/Lacee5210/OAgin/actions/runs/51565841688):

- Host CMake/CTest passed 2/2.
- The Outlast ELF-header verifier tests passed.
- The `outlast_ue3` and pinned MIT `outlast_lzokay` static archives compiled
  and linked with Android NDK 27.3.13750724.
- Every extracted object was verified as ELF64, little-endian AArch64
  (`e_machine=183`).
- The public checkout was checked to contain no commercial Outlast game data.

The updated public source commit used by the private scan is
`4b573773b699d922034a4c2bc8ef4743dfd2748a`. Private Reverse validation
[#41](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51565871170)
passed the real Core.upk and AdminBlock_Persistent.upk processing, package
tables, LZO blocks, object graph, cross-package imports, ObjectProperty edges,
payload parser accounting and the full StructProperty-name histogram
accounting invariant. Its detailed raw histogram remains on the private runner.

The PE32 Ghidra baseline [#79](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51565871308)
also completed successfully against the unchanged hash-pinned Win32 target.
It passed the analysis preflight and produced the complete normalized private
metadata exports. The run reported 98,156 internal functions and zero external
functions. The Ghidra project, detailed function/type metadata and reports
remain private. No repeat Ghidra pass is needed unless the executable input or
analysis/exporter changes.

The private #41 run's allowlisted structure-family profile was written only to
the Actions step summary, which is not included in the downloadable job logs.
A follow-up private validation emits the exact same sanitized family totals to
the job log as well, without printing raw structure names. No new runtime
decoder is selected until that aggregate inventory is visible and reviewed.


## 2026-12-24 — package-catalog class hierarchy resolver

The clean-room C++ package catalog now resolves an export's signed ClassIndex
to a local or imported class export, then follows that class export's
SuperIndex chain. Imported class references are resolved through the existing
outer-path catalog; unresolved package paths remain explicit statuses rather
than being treated as missing or being guessed. Import resolutions are cached
per package during a hierarchy scan.

Each source export receives a `ExportClassHierarchy` record with a bounded
chain of `(package_id, export_index, object_name)` class-export references and
one status: complete, null ClassIndex, missing package/export, invalid
reference, unsupported outer reference, ambiguous export or inheritance
cycle. Package registration now rejects out-of-range ClassIndex, SuperIndex
and Archetype values as well as invalid outer indices.

The API is metadata-only. It does not read arbitrary UClass serialized fields,
decode class property layouts, allocate UObject instances, execute native
constructors or UnrealScript, or establish a playable object lifecycle.
Synthetic host tests cover a four-level imported class chain, a local chain,
a missing package, null ClassIndex, a two-class inheritance cycle and malformed
class/super references. The isolated Outlast-only ARM64 build must pass before
the resolver is accepted; the next private package catalog scan will report
only aggregate class-hierarchy status/depth counters.


## 2026-12-24 — class-hierarchy test compile correction

The first CI run for the class-hierarchy resolver (#94) compiled and linked the
UE3 library and catalog inspector, then stopped while compiling the synthetic
test file. Two negative-test fixtures used the `ExportEntry` type without its
`outlast::ue3` namespace qualification. The production resolver compiled
successfully; the failure was limited to those test declarations.

Both fixtures now use the fully qualified type. The next Outlast-only run must
pass the complete host CTest suite and the isolated Android ARM64 static
archive/object-header checks before the class-hierarchy change is accepted.


## 2026-12-24 — class hierarchy resolver build #95 and real-package evidence

The metadata-only ClassIndex/SuperIndex resolver passed the isolated
Outlast-native workflow [#95](https://github.com/Lacee5210/OAgin/actions/runs/51569218834):

- Host CTest passed 2/2, including the new cross-package class-chain,
  local inheritance, null class, missing package, cycle and invalid-index
  regression cases.
- The package catalog and diagnostic inspector compiled successfully.
- The Android `arm64-v8a` UE3 and LZO static archives compiled and linked.
- All extracted objects passed ELF64 little-endian AArch64
  (`e_machine=183`) verification.
- No APK, distributable Engine Core or unrelated engine was built.

Private payload census #42 found 25 framed property tags across the two
measured package reports: eight in the known primitive-scalar family and
seventeen still unclassified. The measured StructProperty, ArrayProperty,
MapProperty and DelegateProperty family totals were all zero. The bounded
scanner rejected most export serial streams; these counts do not claim that
every export payload was decoded. No extra compound-property codec is
justified by this evidence, so unclassified tags remain opaque.

The next private validation must run the same class-hierarchy resolver over
both real package snapshots and verify one explicit ClassIndex/SuperIndex
status per export. Until that acceptance receipt passes, real package
inheritance coverage is not considered verified. The API remains
metadata-only and does not instantiate UObject objects or deserialize UClass
field layouts.


## 2026-12-24 — three-package private format-validation milestone

The independent private validation now exercises the public C++ reader against
three owner-supplied UE3 package snapshots rather than only the two measured
reference dialects. The additional package is selected on the private runner
from a verified inventory and remains identified only by a generic label in
public/Actions summaries. Its full LZO block stream, UE3 name/import/export/
DependsMap tables, package-local graph, cross-package import resolution,
serialized ObjectProperty accounting and ClassIndex/SuperIndex hierarchy
checks passed in private validation #49.

The exact package path, filename, SHA-256, class/property/object names,
Ghidra exports and serialized payload bytes remain on the private runner.
The public runtime contains only the clean-room C++ implementation and
synthetic fixtures; no commercial Outlast data was added to the repository.

This milestone expands real package-format compatibility evidence. It does
not add general UClass field deserialization, instantiate UObject objects,
execute UnrealScript, load a map, or make the native Engine Core playable.


## 2026-12-24 — cross-package imported Outer path resolution

The package catalog previously resolved a source import only by scanning the
exports physically stored in the namespace-root package. It also rejected an
export whose own `Outer` was a negative package index into that same
package's import table. That left a valid UE3 layout unresolved when an
extension package stores an export nested below an object imported from a
different package.

The resolver now constructs the full namespace path for an export through
both forms of outer reference:

- positive package indices follow a local export outer;
- negative package indices follow the owning package's import outer, using
  the existing bounded mixed import/export chain parser;
- zero terminates at the owning package root.

It then searches all registered package snapshots for an exact match of the
namespace root and complete object path. The result separately records
`root_package_id` and the physical `target_package_id`/export index. This
distinction is required for subsequent ClassIndex/SuperIndex and
ObjectProperty resolution: the import namespace may begin at Core while the
actual export is stored in an extension package.

The new host fixtures cover an export nested beneath a package-root import,
multiple package layers of imported outers, duplicate global paths and
preservation of the actual export owner. A further regression verifies that a
ClassIndex reaching an imported class continues its SuperIndex chain in the
physical owner package. Existing missing-root, malformed chain, source-side
mixed-cycle and local export-outer tests remain in place. Unresolved malformed
candidates continue to prevent a false unique match.

This is still metadata/catalog work. It does not deserialize UClass fields,
instantiate UObject objects, execute UnrealScript, load a map or create a
playable Core. Real private package validation is required after the host and
ARM64 build pass; the private profile remains aggregate-only and game-derived
names/paths/offsets/bytes stay on the owner-controlled runner.

### Real-package evidence basis — private validation #52

The latest private Reverse validation [#52](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51580904476)
passed the native C++ reader against three independently verified UE3 package
snapshots, including their LZO blocks, table/DependsMap records, package-local
graphs, cross-package imports and ClassIndex/SuperIndex accounting. Its
aggregate-only serial-payload profile reported 33 framed property tags across
the three packages: eight primitive-scalar-family tags and 25 still
unclassified; the allowlisted StructProperty, ArrayProperty, MapProperty and
DelegateProperty counts were zero. This evidence supports improving package
outer-path resolution rather than guessing another compound-property codec.
All private object/property names, package paths, offsets and serialized bytes
remain on the owner-controlled Reverse runner.


### Privacy-safe root/owner accounting

The package catalog inspector now adds aggregate-only counters for imports
whose resolved export is physically owned by a package different from the
import namespace root, and for serialized ObjectProperty import edges with
the same property. The JSON contains only counts; it does not emit
`root_package_id`, `target_package_id`, object names or outer paths. This
lets the private validation gate verify the new behavior without disclosing
owner-supplied package identities or object metadata.


## Private three-package acceptance — validation #54 (2026-12-24)

The public package-catalog inspector's namespace-root/physical-owner counters
were accepted by the independent private Reverse runner
[validation #54](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51593011582)
using this branch at commit
`313be90c0dffb2ccdcbe55a6939ed6dc52b4cf65`.

The private workflow restored and revalidated the existing owner-supplied
three-package input cache, compiled and ran the host C++ inspector, parsed all
three UE3 package snapshots, passed import/ObjectProperty and
ClassIndex/SuperIndex checks, and reconciled the per-package and top-level
cross-package owner counters. The new ObjectProperty owner count remained
bounded by the import-target and resolved-edge totals. All three non-sensitive
receipts, the aggregate-only payload profile and the checkout privacy gate
passed.

Only aggregate counters were emitted. Package IDs, object/class/property
names, serialized bytes, paths, offsets and private Ghidra metadata remain on
the Reverse runner. No game-derived data was added to this public branch.

This confirms the package metadata and cross-package reference layer. It does
not prove general UClass field deserialization, UObject lifecycle, UnrealScript
execution, asset loading, map loading, audio, renderer, input, gameplay or a
playable Engine Core.


## 2026-12-24 — cross-package export Archetype resolution

The package catalog now resolves every export's signed Archetype reference
against local exports and the registered package catalog. A local positive
FPackageIndex resolves to a source-package export; a negative index resolves
through the source import table and the full cross-package Outer resolver.
The result preserves both the namespace root and the physical package/export
owner. Null references, package roots, missing packages/exports, invalid
references, unsupported paths and ambiguous targets retain explicit statuses.

The package-catalog inspector reports only aggregate per-package and
top-level Archetype status counts, plus the number of resolved Archetype
targets whose physical owner differs from the namespace root. It never emits
the private package/object names or target paths.

Synthetic tests cover null, local, imported-through-an-extension, missing
package, missing export and package-root references, and reject malformed
out-of-range Archetype indices at package registration. This resolves a
single reference only; it does not follow archetype chains, instantiate
UObject instances, deserialize class fields, execute constructors or
UnrealScript, or make the runtime playable. The isolated host/ARM64 build and
three-package private validation are required before the new resolver is
accepted.


### Regression-fixture correction — Outlast-native build #100

The first host run of the Archetype change compiled all targets but correctly
rejected the new negative-test expectation: with exactly one export,
FPackageIndex `+1` is a valid one-based reference to export zero. The test
fixture now uses `+2` to represent an out-of-range Archetype index. No
production resolver change was needed; the test was asserting an invalid
condition for a valid reference.


## Private three-package Archetype acceptance — validation #55 (2026-12-24)

The public cross-package Archetype resolver at OAgin source commit
`c406a61a42f3b69334c9c309eb22aa935e994947` passed isolated OAgin workflow
[#101](https://github.com/Lacee5210/OAgin/actions/runs/51598869851) and private
Reverse validation
[#55](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51599125213).

The private workflow compiled the exact pinned host source, parsed all three
owner-supplied UE3 packages, and validated one Archetype status per export.
Per-package and top-level Archetype status totals matched; cross-package
physical-owner counts stayed within the resolved-reference totals. Existing
import, ObjectProperty, ClassIndex/SuperIndex, payload-profile and receipt
checks also passed, as did the checkout privacy gate.

Only numeric aggregate Archetype status/owner counts were intended for the
public Actions summary. Package IDs, object names, Archetype targets, paths,
serialized bytes and private parser reports remain on the owner-controlled
Reverse runner.

This confirms one-hop Archetype reference resolution only. It does not follow
template chains, deserialize class fields, instantiate UObject objects, run
constructors or UnrealScript, load maps/assets, render frames or implement
playable gameplay. The native runtime is not yet a playable Core or APK.


## 2026-12-24 — Archetype/template chain traversal

The package catalog now exposes `resolve_export_archetype_chains()`. Starting
from each export's signed Archetype reference, it resolves local exports or
imports through the registered cross-package catalog, then follows the target
export's own Archetype reference. Each chain entry records only the owning
package ID, zero-based export index and object name in the in-memory result.
The traversal is bounded by the total number of registered exports and tracks
(package ID, export index) identities to detect cycles.

Null source Archetypes remain a distinct empty-chain status. A chain ending at
a target with a null Archetype is complete. Missing package/export, invalid
reference, unsupported outer path, ambiguous import and cycle outcomes remain
explicit; unresolved references are never guessed. This is metadata traversal
only: it does not construct UObject instances, deserialize class-specific
fields or execute UnrealScript.

Synthetic regression coverage includes null, one-hop, multi-hop ordering and
a two-export cycle. The isolated host/Android ARM64 workflow is running for
the final source commit; private three-package validation of chain-depth/status
aggregates is not yet complete. Ghidra baseline #84 remains valid because the
hash-pinned PE32 input and Ghidra scripts were not changed. No other engine,
APK or distributable Core is built by this change.


## 2026-12-24 — Archetype/template-chain aggregate validation

The native package catalog exposes a bounded chain resolver that follows
signed Archetype references through local exports and registered imported
package owners. The traversal tracks package/export identity, preserves chain
order, stops at null, and reports missing, invalid, ambiguous, unsupported
and cyclic outcomes explicitly.

The host regression fixture now includes an imported template whose parent
resides in the physical owner package. It verifies the two-entry cross-package
chain order as well as local one-hop/multi-hop chains and a cyclic template
pair. The package-catalog inspector emits per-package and top-level aggregate
chain entry counts, maximum depth and all eight status counters. It does not
emit object names or target paths in the aggregate receipt.

OAgin isolated workflow [#110](https://github.com/Lacee5210/OAgin/actions/runs/51637567626)
passed for source commit
`b6f7f18769d07ffeb8fbd3f7941374255c16c716`: host CMake/CTest and parser
regressions passed, the ARM64 `liboutlast_ue3.a` / LZO static-library build
passed with the pinned NDK, and the ELF verifier passed. No APK, Core archive,
commercial game data or other engine was built.

Private Reverse workflow #60
([51637698835](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51637698835))
passed against the three actual owner-supplied packages using that exact
source commit. Its gate checked per-package/top-level export totals,
aggregate status reconciliation, total chain entries and maximum depth.
Only numeric counts were allowed into the public Actions summary; Ghidra
projects, executable-derived metadata and package/object identities remained
private.

Ghidra baseline #84 remains the correct analysis baseline because neither
the hash-pinned PE32 input nor the Ghidra analysis scripts changed. This
increment does not instantiate UObject, deserialize arbitrary class fields,
execute UnrealScript, load a map or create a playable Engine Core.


## 2026-12-24 — typed ClassProperty references

The tagged-property reader now decodes `ClassProperty` as a separate
`PropertyClassReference` value containing its signed four-byte UE3
`FPackageIndex`. This remains distinct from `ObjectProperty`; both are
validated against the package import/export table bounds, but the object graph
stores them under different edge relations.

The package catalog resolves non-null ClassProperty edges through the same
registered local/cross-package namespace and physical-owner logic used by
ObjectProperty references. The aggregate inspector reports separate
ClassProperty totals, null/non-null counts, import/local target counts,
cross-package owner counts and resolution-status maps. The private validation
gate checks each package and the three-package totals independently, while
preserving the pre-existing ObjectProperty counters and their meaning.

Synthetic regression tests cover a valid imported class reference, its
four-byte width and signed package-index validation, null ClassProperty
references, invalid indices, a distinct graph-edge relation, and
cross-package resolution to a concrete class export. Other property types
such as InterfaceProperty, WeakObjectProperty and arbitrary nested
Class/Script structs remain unsupported until their exact Outlast layouts
are verified; their raw bytes stay opaque.

Private validation [#60](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51637698835)
passed the previous Archetype-chain source across three real owner-supplied
packages. The ClassProperty-aware source revision
`445bed76f96d08e54947ebf30f0a96961bb0b766` passed isolated OAgin workflow
[#121](https://github.com/Lacee5210/OAgin/actions/runs/51638842287): host
CMake/CTest and parser regressions, Android ARM64 static-library compilation,
ELF verification and the no-game-data checkout gate all passed. Private
Reverse validation [#62](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51639011056)
also passed against the same source revision and all three real packages.
Its ObjectProperty and ClassProperty totals/statuses/owner counts reconciled
per package and at the top level; the Archetype-chain, payload-profile,
per-package receipt and checkout privacy gates also passed. Only non-sensitive
aggregate counts were emitted. Private names, paths, function metadata and
serialized bytes remained on the Reverse runner. No executable-derived or
game-derived content entered the public checkout.


## 2026-12-24 — typed ByteProperty enum values

For the measured Outlast UE3 dialects, `ByteProperty` tag metadata already
provides an enum FName and the serialized value is exactly one byte. When the
enum FName is neither empty nor `None`, the parser now returns a
`PropertyByteEnumValue` containing the enum name, FName number and numeric
byte value together. The original enum metadata and `value_bytes` remain
preserved on the enclosing tagged property. A `None` enum continues to
produce a plain `std::uint8_t`; older supported tag layouts without enum-name
metadata also keep the plain-byte path.

Synthetic regression tests cover a named enum value and a no-enum byte value.
The decoder does not infer a symbolic enum label from the numeric byte: that
requires the corresponding enum declaration/UObject metadata, which remains a
later reflection milestone. The ByteProperty enum change passed isolated OAgin workflow [#128](https://github.com/Lacee5210/OAgin/actions/runs/51639652353), including host parser regressions, Android ARM64 static-library compilation, ELF verification and the no-game-data checkout gate. Private three-package validation [#63](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51639669508) also passed against the exact ByteProperty source revision.


## 2026-12-24 — NameProperty FName text resolution

A decoded UE3 `NameProperty` now carries its validated name-table index,
serialized FName number and resolved base string in one
`PropertyNameValue`. The lookup uses the package's already-validated
FName table; the original eight-byte serialized value remains preserved.
The numeric FName suffix is retained as a separate field and is not flattened
into the base string or guessed from naming conventions.

Synthetic regression coverage checks a non-zero FName number, the resolved
string and the original eight-byte payload. This is name-table resolution,
not UEnum declaration parsing or symbolic enum-value resolution.

The FName-aware source commit
`862770a5b1b1e231a3c8c0571f1f637010563b24` passed isolated OAgin workflow
[#136](https://github.com/Lacee5210/OAgin/actions/runs/51640256097): host CMake/CTest and parser regressions, Android ARM64 static-library compilation, ELF verification and the no-game-data checkout gate all passed. Private Reverse validation [#65](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51640280482) also passed against the same source revision and all three real packages. Existing ObjectProperty/ClassProperty graphs, Archetype-chain aggregates, payload-profile checks, package receipts and checkout privacy validation remained successful.


## 2026-12-24 — UE3 reflection-object census

The package catalog now classifies every export from its already-resolved
ClassIndex/SuperIndex chain into a deliberately small metadata-only kind set:
Class, Enum, ScriptStruct, Function, Struct, Property, other-resolved and
unresolved. Derived classes are classified by the presence of the exact
known base-class name in their resolved inheritance chain; more-derived
categories take precedence over generic Struct. Partial/cyclic or unresolved
class chains remain `unresolved` and are never guessed.

The package inspector emits only numeric per-package and top-level totals.
The private validation gate reconciles the kind totals with each package's
export count and checks that resolved kinds equal complete class hierarchies,
while unresolved kinds equal non-complete hierarchies. No private class names,
package paths, serialized payloads or Ghidra-derived identifiers are emitted.

At the time of this census commit, UEnum/UClass payloads were still opaque.
The subsequent UEnum native-tail milestone below adds a bounded decoder for
the measured Outlast dialects; UClass member fields and UProperty offsets
remain unsupported.
Isolated OAgin workflow [#142](https://github.com/Lacee5210/OAgin/actions/runs/51641939999)
passed host CMake/CTest, the package-catalog inspector build, ARM64 static
library compilation, ELF verification and the no-game-data checkout gate.
Private three-package validation [#67](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51641960248) passed against the exact source
`3484adc9c0b1ae833d55b3f7bb93a66d08cc181e`. The private validator reconciled per-package and top-level reflection-kind totals with export counts and ClassIndex/SuperIndex completion statuses; previous package, ObjectProperty, ClassProperty, Archetype-chain, payload-profile, receipt and checkout privacy gates also passed.


## 2026-12-24 — Bounded UEnum native-tail decoder (synthetic acceptance only)

The UEnum serialized layout was checked against public UE3 reference source.
For the standard measured layout, `UEnum::Serialize` calls
`UField::Serialize` and then serializes `TArray<FName> Names`. The
decoder implements only that explicit shape:

1. Signed 32-bit `UField::Next` FPackageIndex, range-checked against the
   package import/export tables.
2. Signed 32-bit `TArray<FName>::ArrayNum`, limited to 65,536.
3. Exactly that many pairs of signed 32-bit name-table index and numeric
   FName suffix, resolved through the complete package name table.

Synthetic valid/invalid tests pass. Public OAgin isolated workflows
[#145](https://github.com/Lacee5210/OAgin/actions/runs/51645634285),
[#146](https://github.com/Lacee5210/OAgin/actions/runs/51645733244) and
[#147](https://github.com/Lacee5210/OAgin/actions/runs/51646196769) passed
host regression tests, the dedicated Outlast Android ARM64 static-library
build and the checkout privacy gate.

**Correction to the earlier validation record:** private Reverse runs #70
and #71 are not evidence that real UEnum payloads passed. Their validator
heredoc was connected to `tee` rather than Python, so the strict payload
validation body did not execute. The corrected heredoc in #72 then exposed a
separate `NameError`; #73 and #74 ran the actual payload gate and failed on
the 11 direct Enum-class serial exports in Core.upk. The earlier #70/#71
entries below are superseded by this correction.

Private #75 confirmed that the normal tagged-property parser cannot frame
those 11 Core.upk serial streams and the standard native-only `Next +
TArray<FName>` decoder rejected all 11 as truncated. The bounded, aggregate-
only layout probe then measured candidate array-count offsets in #77 and #78.
It requires every preceding 32-bit word to be a valid package index, exact
array byte accounting and valid name-table FNames. The #78 three-package
result was:

- Core.upk (868/3): 11 Enum-class candidates; candidate array-count offset
  16 for all 11, plus partial matches at offsets 48 (5) and 64 (4).
- AdminBlock_Persistent.upk (860/2): no direct Enum-class serial candidates.
- Independently selected third package (860/2): no direct Enum-class serial
  candidates.

Offset 16 is a strong Core-specific layout lead, not a decoded or accepted
field layout. The extra 48/64 matches may be accidental interpretations of
FName bytes. The leading 16-byte prefix has not been semantically identified
and has not been added to the runtime decoder. The native-only fallback and
the diagnostic probe emit only counters; private names, paths and serial
bytes remain in the private runner cache.

The next step is to use the existing private Ghidra baseline to identify the
four-word prefix and compare it with the Core 868/3 serialization path. Until
that is established, the runtime decoder must continue rejecting these
exports. UClass member fields, UObject instantiation, UnrealScript execution,
map loading, rendering, gameplay, APK and distributable Core remain
unimplemented.


## 2026-12-24 — Native-only UEnum export serial streams

Private validation #72–#74 showed that the direct `Enum`-class exports
in Core.upk cannot be framed by the current tagged-property parser. The
parser reports invalid first FName indices, truncated tag fields and
property-value ranges that exceed the serial bounds. The exact raw serial
prefix was not established by those errors; in particular, they do not prove
that the first word is `UField::Next`.

The payload inspector now has a narrow fallback for those exports:

1. It first attempts the normal tagged-property parser.
2. Only when that parser rejects a direct `Enum`-class export does it read
the complete export serial range as a native-only UEnum payload.
3. The fallback is accepted only when the existing dialect-gated UEnum
decoder validates `UField::Next`, the full `TArray<FName>`, every
package/name reference, array bounds and exact end-of-buffer consumption.
4. A successful native-only export is counted separately and contributes
exactly one decoded UEnum declaration. Malformed/truncated data remains a
hard failure. Other object classes never use this fallback.

The private report adds an aggregate `nativeOnlyPayloadCount`; it emits no
export names, enum names, raw bytes or payload offsets. The private workflow first tested public OAgin source commit
`9cccf19032990385c0424b209543141881ca5ccf`. Host CTest and the isolated
Android ARM64 build passed, but private #75 still rejected all 11 Core
candidates as a truncated Names array when the raw serial range was offered
to the standard native-tail decoder. The fallback is an attempted, fail-closed
path, not an accepted native-only format. No existing Linux Outlast Core,
other engine, APK or distributable Core is modified by this parser change.


## 2026-12-24 — Native-only UEnum layout diagnostics (not yet accepted)

The native-only fallback did not decode the 11 direct Enum-class exports in
Core.upk: the strict decoder still reported a truncated Names array when it
assumed the `UField::Next` word was immediately followed by the array count.
A private, aggregate-only layout probe was added. It checks candidate count
positions in 4-byte increments up to 64 bytes, requires every preceding
32-bit word to be a valid package-index value, requires the count to fit the
entire remaining byte range exactly, and validates every FName index and
numeric suffix. It emits offsets/counts only; no payload bytes or names are
logged.

Private runs #77 and #78 reported candidate array-count offsets
`16:11`, `48:5`, and `64:4` for the 11 Core.upk Enum-class candidates.
The #78 run found no Enum-class serial candidates in either
AdminBlock_Persistent.upk or the independently selected third package
(860/2). Offset 16 is the only position matching all Core candidates, but
this is diagnostic evidence, not proof of the four-word prefix's field
semantics. The extra candidate positions may be coincidental matches inside
the FName array and are not accepted by the runtime decoder.

The private workflow was adjusted to continue collecting per-package
aggregate diagnostics before its final strict gate, so the next run can
compare Core.upk, AdminBlock_Persistent.upk and the independently selected
third package. No generic prefix skip or speculative UField/CppType field
interpretation has been introduced. The 16-byte variant remains rejected
until its exact fields and version applicability are established by measured
package evidence and/or the existing private Ghidra analysis. The current
C++ source still only accepts the previously tested exact UField::Next plus
TArray<FName> layout. No APK, distributable Core or playable engine is claimed.

## 2026-12-25 — private Ghidra UEnum reflection probe (#90)

Private Ghidra run [#90](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51667983554) successfully completed the existing Outlast PE32 analysis and its first aggregate-only reflection probe. The cached receipt [#1](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51781029140) reports 28 string-referenced candidate functions, 28 decompilation attempts, 25 successful decompilations and 3 failures. The probe found no literal UEnum or TArray indicator in the selected decompiled code; this does not prove that the serializer implementation is absent, only that the first string/xref selection did not identify it.

The probe's `FunctionManager.getFunctionCount()` value (98,795) differs from the normal exporter iterator total (98,156). That discrepancy is explicitly being measured rather than silently reconciled. The next private probe expands its term census to UE3 reflection serialization fields such as CppType, CppForm, SuperField, Names, ArrayNum, FArchive, ScriptText, Children and SerializeItem. Only aggregate numeric counts are allowed into CI output; all function names, addresses, strings and decompiler text stay private.

The 16-byte Core.upk prefix remains unidentified. The runtime decoder is not relaxed and no real UEnum native tail is accepted on this evidence. The next source change will follow only after the expanded Ghidra result and independently measured package-side prefix counters are reconciled.
## 2026-12-25 — four-word UEnum prefix profile (diagnostic only)

The native-only UEnum layout probe now exposes a privacy-safe diagnostic profile for the candidate 16-byte prefix. A candidate is counted only if all four leading words resolve as valid package indices, the proposed TArray count is bounded, the remaining payload length equals `count * sizeof(FName)`, and every FName index/number matches the complete package name table. For each of the four words, the inspector reports only null/import/export totals and independent equality counts against that export's existing ClassIndex, SuperIndex, PackageIndex and Archetype metadata. It emits no word values, package indices, object names, payload bytes or guessed field names.

The probe runs only for measured 860/2 or 868/3 packages and is covered by a synthetic C++ regression fixture that exercises null/import/export words, metadata equality checks, invalid FName rejection and dialect gating. It is not part of `decode_uenum_native_tail()` and does not change the native decoder's strict `UField::Next + TArray<FName>` rule. A 16-byte prefix remains an unclassified layout candidate until private package measurements and Ghidra evidence establish its semantics.

## 2026-12-25 — bounded tagged-property prefix census (diagnostic only)

Private three-package validation #81 established that the current default
tagged-property parser accepted only 9 of 3,587 serial exports. Most rejections
occur before a valid property block can be framed. The new native diagnostic
probe checks 4-byte-aligned starting offsets from 4 through 64 bytes for
exports rejected at offset zero.

A candidate is counted only if its first tag has two valid package FNames,
a non-None property name, a generic *Property type, non-negative bounded
DataSize/ArrayIndex, and the complete existing strict parser then consumes a
non-empty tagged-property sequence through a valid None terminator. The
probe records only candidate offsets, candidate/property counts, ambiguity
and trailing-native-byte totals. It does not change read_tagged_properties,
does not skip bytes automatically, and does not treat a candidate as an
accepted layout.

The probe is bounded to 16 aligned offsets per rejected export and is covered
by a synthetic prefixed-export regression: the strict default parser must
reject the unknown prefix while the diagnostic probe finds the complete
12-byte-prefixed stream. The purpose of the next private three-package scan
is to measure whether a repeatable prefix pattern explains any material share
of the existing 3,578 parser rejections. An ambiguous/multiple-match result
remains diagnostic only.

No game-derived data, offsets, names or payload bytes are committed. The
standard UEnum decoder and its unresolved Core.upk four-word prefix remain
unchanged.


## 2026-12-26 — split tagged-property prefix candidates by direct Enum class

The first real three-package prefix census (#83 in the private Reverse
repository) found 25 candidate exports in Core.upk at 4-byte and 52-byte
prefix positions, while the separate native-only UEnum layout probe continued
to find the 11 direct Enum-class streams at a 16-byte array-count position.
The first census did not distinguish whether any tagged-property candidate
was itself a direct Enum-class export.

The private payload inspector now splits only aggregate candidate-export and
offset counters into two fixed categories:
- direct `Enum` class exports;
- all other direct export classes.

No class names, object identities, export indices or payload content are
emitted. The per-category offset histograms must add back to the complete
candidate-match histogram, and the two candidate-export totals must equal the
overall candidate-export count. This is diagnostic accounting only. The
tagged-property parser still does not skip prefixes automatically, and the
native-only UEnum decoder remains strict and unchanged.

The next private three-package validation will compare the direct Enum-class
candidate totals/offsets with the non-Enum candidates. A match at an offset is
not sufficient to accept a format; any actual decoder extension requires
independent Ghidra field semantics, exact byte consumption, synthetic
valid/invalid fixtures and a successful private validation against the real
packages.


## 2026-12-26 — direct Enum / non-Enum prefix telemetry and ARM64 build

Source commit `4af691bd45cee3965e0b21140da8bb0624055412` adds a fixed,
privacy-safe split of tagged-property prefix candidate counters:
- direct `Enum` class exports;
- all other direct export classes.

Candidate export totals and offset-match histograms are reconciled by
category before the payload inspector emits its JSON report. The output
contains only numeric counts and 4-byte-aligned offsets; it does not expose
class/object names, export indices or payload content.

The Outlast-only Android ARM64 workflow [#161](https://github.com/Lacee5210/OAgin/actions/runs/51946726287)
passed host CMake/CTest, the ELF verifier and the isolated static-library
build with NDK 27.3.13750724. The generated objects were verified as
ELF64 little-endian AArch64. This is the Outlast-native UE3 parser/runtime
foundation only: no APK, playable Core, game data or other motor was built.
