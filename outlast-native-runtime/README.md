# Outlast Native — clean-room UE3 runtime foundation

**Status:** UE3 868/3 and 860/2 package parsing, three-package import/ObjectProperty/Archetype metadata validation, bounded Vector/Rotator codecs, ClassProperty, ByteProperty enum metadata and NameProperty FName decoding are verified. The bounded UEnum `Next + TArray<FName>` decoder passes synthetic tests and the Outlast-only ARM64 build, but private validation has not accepted the actual Core.upk Enum-class serial tails; the Core-specific native-only prefix remains unresolved. UClass field decoding, UObject instantiation and a playable runtime remain in progress; not launchable.

This directory is a separate, platform-independent C++ runtime project for the future
outlast-native Android ARM64 Core. It is intentionally separate from OAgin's existing
outlast Linux Lazy-JIT Core, which executes the user's Linux x86-64 game executable.

## Current implementation

- Strict UE3 package signature, version and FPackageFileSummary parsing for the
  two measured Outlast dialects: UE3 868/licensee 3 and UE3 860/licensee 2.
- Compressed-chunk metadata validation, including physical/virtual ranges,
  per-block sizes, overlap, truncation and aggregate compressed/decompressed sizes.
- Logical package reads across the raw package summary and decompressed chunks.
- zlib and LZO1X decompression. LZO uses the pinned MIT-licensed AxioDL/lzokay
  implementation; the GPL-licensed liblzo2 is deliberately not included.
- FString/FName name-table parsing and the 28-byte UE3 import table, including
  signed package references and FName bounds validation.
- Version-gated variable-length FObjectExport parsing for the measured 868/3 and
  860/2 dialects, bounded by DependsOffset, including serial-data ranges, object
  references, split 64-bit object flags, export flags, NetObjectCount, GUID and
  U3unk6C.
- Per-export DependsMap arrays from DependsOffset to HeaderSize, with bounded
  counts, signed package-reference checks and consumed/trailing-byte accounting.
- Bounded UE3 tagged-property framing for export serial payloads on both
  measured dialects. It reads property/type FNames, DataSize and ArrayIndex,
  StructProperty names, version-gated BoolProperty values and ByteProperty enum
  names, then preserves opaque value bytes and any post-None native-data tail.
- Exact logical-package byte provenance for tagged properties: each property
  reports its absolute tag offset, header size and value offset; each block
  reports the serial payload range, None-terminator offset and native-tail
  offset. These are offsets in the decompressed UE3 virtual address space,
  not physical file offsets. Inline BoolProperty metadata is included in the
  header size; its DataSize/value payload may still be empty.
- Strict typed decoding for common primitives (Int/Float/Int64/QWord/Double,
  Byte, named ByteProperty enum values, resolved NameProperty FNames, Object/Class and FString
  properties), plus two exact-size UE3 structs:
  Vector (three IEEE-754 binary32 components) and Rotator (three signed
  32-bit angle units). Original serialized bytes are always preserved.
  Other struct names, wrong-sized values, arrays, maps, delegates and
  class-specific properties remain opaque; the decoder never guesses.
- Synthetic tests cover tagged-property records and package catalog resolution
  across nested imports, including malformed, missing and cyclic references.
- A package-local object-reference graph that resolves signed UE3 package indices
  into zero-based import/export nodes and records import outers, export class,
  super, outer, archetype and DependsMap edges.
- A package-catalog class-hierarchy resolver that follows each export's
  ClassIndex and the referenced class export's SuperIndex chain through local
  exports and registered cross-package imports. It distinguishes complete,
  null, missing, ambiguous, unsupported and cyclic chains without instantiating
  UObject or guessing unresolved imports.
- A metadata-only reflection-object census classifies resolved export
  hierarchies as Class, Enum, ScriptStruct, Function, Struct, Property or
  other-resolved; incomplete class chains remain unresolved. It emits only
  per-package/top-level numeric counts and does not decode UEnum/UClass payloads.
- A serialization-aware graph extension that appends separately labelled
  edges for decoded ObjectProperty and ClassProperty references from export
  serial data. It preserves the source export, property name and array index,
  counts null references without adding null edges, validates signed
  import/export indices, and commits the appended edge set only after every
  candidate reference passes bounds checks. Opaque structs, arrays and native
  tails remain excluded.
- A bounded Archetype/template-chain resolver that follows each export's Archetype reference through local exports and registered cross-package imports. It preserves chain order, detects cycles by package/export identity, and reports null, missing, ambiguous, unsupported and invalid outcomes without instantiating UObject.
- A typed `ClassProperty` decoder that preserves the signed four-byte
  `FPackageIndex` as a separate value from `ObjectProperty`. Class references
  receive a distinct graph relation and resolve through the registered
  cross-package catalog. The package inspector and private validation gate
  account for class-reference null/non-null/status/owner totals separately.
  `InterfaceProperty`, `WeakObjectProperty` and unverified nested layouts
  remain opaque until their exact Outlast encodings are measured.
- A catalog resolver that joins those labelled property edges to the registered
  package catalog, resolving local export targets and cross-package imports to
  concrete package/export indices while preserving explicit missing, ambiguous,
  cyclic or unsupported import statuses.
- A package catalog that builds snapshots from read-only UPK metadata and resolves
  external import outer/name paths across registered packages. Source-side outer
  chains may alternate between imports and local exports when they terminate at
  an imported package root. It distinguishes package roots, unique exports,
  missing package/object, ambiguous paths, invalid cycles and unsupported outer
  paths. A target export nested under an import in that target package remains
  unresolved until recursive cross-package outer resolution is implemented.
- A small decompressed-block cache so name/import/export/dependency scans do not
  repeatedly decompress the same LZO/zlib block.
- Host-side synthetic package tests, including malformed references, export
  boundaries, dependency arrays, multi-block LZO round-trip/cross-block reads,
  package-local graph construction and the Outlast 860/2 export/DependsMap
  dialect. Graph fixtures cover positive export and negative import indices,
  out-of-range references and INT32_MIN. The Core.upk metadata fixture contains
  no real compressed game bytes.
- outlast_ue3_inspect, a host-side summary/table inspector for a locally
  restored package. Its optional --verify-all-blocks mode forces decompression
  of every compressed block and reports verified block/byte totals without
  printing game payloads or asset names.
- outlast_catalog_inspect, a host-only multi-package tool that builds a shared
  read-only package catalog and reports package/import counts and cross-package
  resolution statuses. Its full JSON output remains in the private runner cache.
- outlast_payload_inspect, a host-only export-serial scanner that attempts
  bounded tagged-property framing and records parse outcomes, class/property
  histograms, typed-versus-opaque values, StructProperty name histograms and
  post-None native tails. Its full report is intended for the private runner
  cache; the separate public-safe profile emits only allowlisted generic UE3
  type-family totals, never raw struct names, object names or serialized values.

## Real package validation status

The metadata fixture intentionally contains placeholder compressed bytes. It
recognizes the observed Core.upk summary/chunk map but does not prove that the
private game's LZO stream can be decoded. Separate synthetic LZO tests prove
only the decoder's round-trip behavior on generated data.

The private Reverse_enginering workflow restores two owner-supplied packages
on its private self-hosted runner and invokes outlast_ue3_inspect with
--verify-all-blocks from this branch:

- Core.upk: UE3 868/licensee 3, 821 names, 18 imports, 1,530 exports and two
  LZO blocks (219,916 uncompressed bytes).
- AdminBlock_Persistent.upk: UE3 860/licensee 2, 442 names, 68 imports,
  499 exports and five LZO blocks (553,526 uncompressed bytes).

The workflow checks each package's summary/table counts, full block decode,
DependsMap byte accounting and package-local graph node counts. The second
package's 1,996-byte DependsMap region matches 499 32-bit per-export count
fields if every list is empty; this is a header-derived hypothesis. The private
C++ workflow checks whether the real table confirms zero references and zero
trailing bytes. It then loads both snapshots into one package catalog and
accounts for all 86 import entries by resolution status. Detailed import paths
and the complete catalog JSON remain in the private runner cache.

Private workflow [#27](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51175706721)
completed on 2026-12-22. The public C++ reader decoded all seven real LZO blocks
across Core.upk and AdminBlock_Persistent.upk, validated both packages' name,
import, export and DependsMap tables, and built both package-local object graphs.
The shared catalog accounted for all 86 imports across the two packages by
explicit resolution status; this is not a claim that every import resolves to
a concrete export. Detailed reports and all game data remain private.

## Important limits

- The parser has been validated against the real private Core.upk and
  AdminBlock_Persistent.upk streams, including all seven LZO blocks and both
  package-local object graphs.
- The two-package catalog accounts for 86 real import records by resolution
  status. It is not yet a full catalog of all Outlast packages and does not
  claim that all external imports resolve.
- Tagged-property framing and primitive plus known-struct decoding have
  synthetic coverage for both dialects. The exact-name/exact-width Vector and
  Rotator codecs passed the real-package StructProperty accounting gate in
  private Reverse validation #40 (2026-12-24). Other compound values remain
  byte-preserving and opaque. Detailed class/error histograms remain only in
  the private runner cache.
- UObject/class reflection and lifecycle, TFC bulk data, texture/mesh/animation/material decoding and UnrealScript are not implemented.
- Rendering, audio, physics, input, menus, save/checkpoint and Outlast gameplay
  are not implemented.
- There is no OAgin ABI v1 plugin entrypoint, runtime manifest, Core archive or
  device-playable build yet. We will not publish a dummy Core or expose it as
  launchable until the actual runtime implements the required behavior.

## First-game-launch path

1. **Completed:** pass real private Core.upk and AdminBlock_Persistent.upk LZO,
   table and package-local graph validation.
2. **Completed for the first two packages:** account for all 86 import records
   in a shared catalog; the full Outlast package set remains to be cataloged.
3. **Completed:** run `outlast_payload_inspect` against the real export serial
   data in the private Reverse runner and pass the package/counter accounting
   checks. **In progress:** add only evidence-backed property codecs with
   exact-size tests; the first bounded StructProperty codecs are Vector and
   Rotator, while other struct/class-specific values remain opaque. Next, use
   the private metadata to establish UObject/class metadata and lifecycle.
4. Load a representative cooked map and its essential world/level objects.
5. Render a visible interactive scene with input, then implement the specific
   assets and Outlast gameplay systems needed for a real first launch.
6. Integrate the runtime with OAgin Core Host API v1 and verify on a physical
   Android ARM64 device without launching an original game executable.

A package-inspector success or static-library build is not a game launch.

## Build and test

Host parser regression tests:

    cmake -S outlast-native-runtime -B build/outlast-native-host -DOUTLAST_BUILD_TESTS=ON
    cmake --build build/outlast-native-host --parallel
    ctest --test-dir build/outlast-native-host --output-on-failure

ARM64 ELF-header verifier regression tests:

    python3 -m unittest discover -s tests -p 'test_outlast_elf_arch.py' -v

The isolated Android ARM64 source build is:

    bash scripts/build_outlast_native_android_arm64.sh

It requires Android NDK 27.3.13750724, CMake 3.22+, Ninja and an installed
Android SDK. It builds only the static outlast_ue3 and outlast_lzokay libraries. It does not build
the APK, create a Core package or modify the existing Linux Outlast Core.

## Serialization reference

The UE3 version-gated export record order and field thresholds were checked against
public UEViewer format documentation, then implemented independently with bounded
reads and synthetic fixtures:

- https://github.com/gildor2/UEViewer/blob/master/Unreal/UnrealPackage/UnPackage3.cpp
- https://github.com/gildor2/UEViewer/blob/master/Unreal/UnrealPackage/UnPackage.h

The public reference is used to establish the binary field order only; its source
implementation is not copied into this project.

## Compression dependency provenance

- Project: https://github.com/AxioDL/lzokay
- Pinned commit: 3827d2139dae9c962fec388ba6bb64fc3d263169
- License: MIT; exact upstream license is kept in third_party/lzokay/LICENSE.
- Vendored source blob IDs:
  - lzokay.hpp: 8d9a861ffcdc7cfa0dff7accebdc81192ac311d9
  - lzokay.cpp: 0922aee2f03c0ee9e8c1c90403260ca4469d10c7
  - LICENSE: e5fdd74a9e66028701834278195dcfba597fbf3a
- The vendored source is built as its own static library and has no external
  runtime dependency.

The original game data and Ghidra-derived data remain private. No commercial
package, executable, asset or generated game code is included here.


## 2026-12-23 — real payload scan and mixed outer-chain resolution

The private Reverse_enginering workflow #30 completed the bounded
`outlast_payload_inspect` scan for the owner-supplied Core.upk and
AdminBlock_Persistent.upk serial exports. Its non-sensitive package identity,
version/export-count and parser-accounting checks passed. The full class/error
histograms and per-export diagnostics remain in the private runner cache; no
game-derived report is copied into this repository.

The package catalog now follows a source import's positive outer reference into
the source package's export table, and it can continue through further export
outers and back into import outers. A mixed chain resolves only when it reaches
an imported package root. Separate visited sets reject cycles across both
object namespaces, and snapshot registration now validates export outer indices
as well as import outer indices.

Host regression fixtures cover successful import → export → export → import
resolution, mixed import/export cycles and invalid export outer indices. These
are synthetic metadata tests; they do not claim that every real Outlast import
is resolved. Target exports whose outer is imported from another package remain
explicitly unsupported. The isolated ARM64 build and the host regression suite
must pass before this change is considered verified.

## 2026-12-23 — tagged-property byte provenance

The parser now exposes stable logical-package offsets for every successfully
framed tagged property and for the enclosing serial block. The fields are
metadata only: they do not infer class-specific layouts or reinterpret opaque
property bytes. The byte offsets make future UObject/class decoders able to
reference and independently test exact source ranges, including version-gated
header fields and the post-None native-data boundary.

The host regression suite checks exact offsets for IntProperty, BoolProperty
(with its inline header value), StructProperty (with its struct-name FName),
and ByteProperty (with its enum FName), plus serial/terminator/native-tail
ranges under both measured 868/3 and 860/2 Outlast dialect fixtures. The real
private payload scan #30 remains the format evidence baseline; its detailed
class/error histograms are private and were not copied into this repository.

This change does not add UObject reflection, class-specific compound-value
decoding, UnrealScript, assets, rendering, audio, physics, gameplay, an Android
Core Host entrypoint, or a playable Core.


## 2026-12-23 — serialized ObjectProperty reference graph

The clean-room package graph now includes a second, serialization-derived edge
source in addition to import/export/class/outer/archetype/DependsMap table
references. For each successfully framed tagged-property block, decoded direct
ObjectProperty values are appended as labelled edges containing the source
export, property name, array index and signed target package index resolved to
a zero-based import/export node.

Null ObjectProperty values are counted but do not produce graph edges. Opaque
StructProperty/ArrayProperty values and post-None native tails are deliberately
excluded; their internal references are not inferred. Candidate edges are
validated before the graph is mutated, so an invalid package index cannot
leave a partially appended property-edge set.

Synthetic regression tests cover imported and exported targets, null and opaque
values, array-index/property-name preservation, invalid source/target indices
and atomic failure behavior. The updated source passed both isolated Outlast
workflows on commit
`0d3b624deb3aa66493bf8a38a4d370e0315d7b79`:

- Host CTest: 2/2 tests passed.
- Android `arm64-v8a` static-library build: passed with NDK 27.3.13750724.
- The previous missing-field-initializer warning in the new graph edge path
  was fixed; only existing unused-constant warnings in vendored MIT lzokay
  remain.
- No APK, Engine Core archive, proprietary game data or other engine was built.

This validates the new graph feature against synthetic fixtures and the Android
compiler. The next acceptance gate is to run the updated private payload
inspector on the real owner-supplied packages. All class/property histograms
and object paths must remain in the private runner cache.


### Private serialized-reference inspection

The host-only `outlast_catalog_inspect` utility accepts an optional
`--property-refs` switch:

```sh
outlast_catalog_inspect Core.upk AdminBlock_Persistent.upk
outlast_catalog_inspect --property-refs Core.upk AdminBlock_Persistent.upk
```

The default invocation reports package import resolution only. The optional
switch additionally walks every export with serial data in the measured
868/3 and 860/2 dialects, frames tagged properties, appends supported direct
ObjectProperty references to the graph, and resolves import targets against
the complete in-memory package catalog.

The extended JSON contains aggregate counters only: serial exports, parsed and
rejected property blocks, total/null/non-null ObjectProperty references,
import-vs-local-export targets, and the seven package-catalog resolution
statuses. It does not print property names, object paths, property values or
per-export identifiers. Keep the full output in the private runner cache when
processing owner-supplied game data. This switch is a diagnostic/validation
path, not a game runtime or asset loader.


## 2026-12-24 — bounded Vector and Rotator StructProperty codecs

The tagged-property reader recognizes exactly two 12-byte UE3 struct layouts:

- `Vector`: three IEEE-754 binary32 values in X/Y/Z order.
- `Rotator`: three signed 32-bit angle-unit values in Pitch/Yaw/Roll order.

The codec checks both the exact serialized struct name and the exact 12-byte
payload size. The original `value_bytes` are retained in every case. A different
struct name, an unexpected byte count, or any other compound type continues
to produce an opaque `std::monostate` value instead of a guessed interpretation.

Synthetic tests exercise both layouts in UE3 868/3 and 860/2 packages, and
explicitly verify that an unknown struct and a wrong-sized Vector remain
byte-preserving and opaque. The private payload inspector also reports generic
decoded/opaque StructProperty totals so real-package acceptance can measure the
bounded codec without publishing class/property names, offsets or data bytes.

The public Outlast-only CI must pass host CTest and the isolated Android
`arm64-v8a` static-library build before this change is accepted. The next private
Reverse validation re-runs both actual packages and checks the new aggregate
StructProperty accounting. This does not implement arbitrary StructProperty
serialization, UObject reflection/lifecycle, UnrealScript, rendering or gameplay,
and it does not produce an APK/Core.


## 2026-12-24 — real StructProperty acceptance and ARM64 ELF verifier

Private Reverse validation [#40](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51563661430)
passed against the current Outlast-native source commit
`71279e27682a9a412605973885f111c32b71b268`. The real Core.upk and
AdminBlock_Persistent.upk passed the host C++ reader, all seven LZO block
decodes, package-table/object-graph and cross-package import/ObjectProperty
checks, serial-payload scan, and the decoded/opaque StructProperty accounting
invariant. The private Actions summary contains only aggregate codec counts;
game-derived names, offsets and serialized bytes remain private.

The first public Outlast ARM64 run after the Vector/Rotator change
([#90](https://github.com/Lacee5210/OAgin/actions/runs/51563475040))
passed host CTest and compiled/linked both Android static archives, but failed
in the post-link architecture verifier while checking
`object_graph.cpp.o`. The previous shell pipeline searched textual
`llvm-readelf` output for the string `AArch64`; the run did not record the
object's numeric ELF machine value, so the exact reason for the rejection was
not established.

The verifier is now changed to parse the ELF header directly and check
ELF64 class, little-endian data encoding, ELF header version/size, and
`e_machine == EM_AARCH64 (183)`. On failure it reports the actual machine
value. Synthetic unit tests cover valid AArch64, x86-64, 32-bit, big-endian,
invalid magic, truncated headers and invalid header metadata. The next
Outlast-only CI run must pass these tests and revalidate every extracted
object in both archives before the ARM64 foundation is marked successful.

This remains an isolated static-library build, not an APK or playable Core.


## 2026-12-24 — private StructProperty type census

The payload inspector now counts the struct FName of every successfully
framed StructProperty, not only the bounded sample list. Its complete
`structNameCounts` map is written only into the private runner JSON report.
The private validation checks that the histogram sums exactly to the
StructProperty type count.

The aggregate formatter maps only a fixed allowlist of generic UE3 structures
to broad layout families (2D/4D geometry, quaternion, color, bounds, matrix,
paired vectors and bone atom). All other names collapse into
`other_struct_types`. The output never emits raw struct names or class/property
metadata. This inventory is a selection aid for the next codec increment; it
does not decode any additional structure or infer a layout from a name alone.


## Latest build and private validation — 2026-12-24

Outlast-native workflow #92 passed host CTest 2/2, the ELF-header verifier
regressions, Android `arm64-v8a` archive compilation/linking and direct
ELF64 `e_machine=183` checks for every extracted object. This is a static
library foundation, not a playable Core or APK.

Private native validation #41 passed both supplied package streams and the
StructProperty-name histogram accounting gate. Ghidra baseline #79 completed
the hash-pinned Win32 analysis and normalized private metadata exports.
Detailed game-derived names, offsets, reports and Ghidra project files remain
on the private runner.


## 2026-12-24 — package-catalog class hierarchy resolution

The package catalog now resolves every export's ClassIndex into a class export
and follows that class export's SuperIndex until a null terminator or an
explicit status. Positive indices remain local exports; negative indices are
resolved through the owning package's import table and the registered package
catalog. A per-package import-resolution cache avoids repeating the same
outer-path lookup for every class in the same package.

The result is a metadata-only class chain containing package ID, export index
and object name for each resolved class export. Explicit statuses distinguish
complete chains, null ClassIndex, missing package/export, invalid references,
unsupported imported outer paths, ambiguous exports and inheritance cycles.
Package registration now also validates ClassIndex, SuperIndex and Archetype
signed indices before the snapshot is accepted.

Synthetic coverage includes a four-level class chain crossing an imported
package, a local class chain, a missing package, null ClassIndex, an inheritance
cycle, and out-of-range ClassIndex/SuperIndex rejection. The resolver does not
deserialize UClass fields, allocate UObject instances, run constructors, or
claim that the object lifecycle is implemented.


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


## 2026-12-24 — cross-package imported Outer paths

The package catalog now constructs complete object paths through imported
export outers and searches the registered package set for the physical export
owner. A resolved import therefore keeps both its namespace root and its
actual package/export target. Host tests cover a single imported outer,
multi-package nested outers, duplicate global paths and ClassIndex/SuperIndex
resolution through the physical owner. See
`docs/OUTLAST_NATIVE_RUNTIME.md` for the acceptance boundary.


The package-catalog inspector also reports only aggregate counts for
resolved imports/ObjectProperty edges whose physical export owner differs
from the namespace root; it does not emit the package identifiers or paths.


### Private three-package acceptance — validation #54

The cross-package imported-Outer catalog and its privacy-safe namespace-root /
physical-owner counters passed private validation #54 using public source
commit `313be90c0dffb2ccdcbe55a6939ed6dc52b4cf65`. The real three-package
reader, ObjectProperty, ClassIndex/SuperIndex and aggregate-accounting gates
passed. Full package/object metadata and game data remain private. This
milestone is reference/parser validation, not a playable runtime.


## 2026-12-24 — export Archetype reference catalog

The metadata catalog now resolves each export's signed Archetype reference
through local and cross-package imports, keeping namespace root and physical
export owner distinct. The inspector emits aggregate-only Archetype status
and cross-package owner counts. Synthetic tests cover null, local, imported,
missing and malformed references. This is a direct reference resolver, not
UObject instantiation or archetype-chain execution.


The out-of-range Archetype registration fixture uses a one-based export
index beyond the package export count; the first CI run caught and corrected
an initially valid `+1` value in the negative test.


### Private Archetype acceptance — validation #55

The one-hop export Archetype resolver passed private validation #55 using
exact public source commit
`c406a61a42f3b69334c9c309eb22aa935e994947`. All three UE3 packages passed
the native package/catalog checks; every export had one explicit Archetype
status and the aggregate status/owner accounting invariants passed. Private
object names, targets, paths and serialized bytes remain on the Reverse
runner. This is metadata/reference support, not UObject construction or a
playable Engine Core.


## 2026-12-24 — ClassProperty references

The bounded tagged-property reader now recognizes UE3 `ClassProperty` as a
four-byte signed `FPackageIndex`, validates it against package import/export
counts, and stores it in a dedicated `PropertyClassReference` value. Class
references have their own graph-edge relation and are resolved by the package
catalog across registered package owners. ObjectProperty and ClassProperty
counts are reported and privately validated independently.

Synthetic regression tests include valid imported class targets, null and
invalid references, width rejection, a distinct graph relation and
cross-package resolution. The new implementation has not yet completed its
refreshed Android ARM64 build or the real three-package private acceptance
gate. It does not yet instantiate UObject or implement a playable game runtime.



### Private ClassProperty acceptance — validation #62

The ClassProperty-aware parser at public OAgin source commit
`445bed76f96d08e54947ebf30f0a96961bb0b766` passed isolated workflow
[#121](https://github.com/Lacee5210/OAgin/actions/runs/51638842287)
and private three-package validation
[#62](https://github.com/Lacee5210/Reverse_enginering/actions/runs/51639011056).
All three owner-supplied UE3 packages were parsed by the native C++ reader.
The private gate reconciled per-package and top-level ObjectProperty and
ClassProperty null/non-null counts, import/local targets, cross-package
physical-owner counts and separate status maps. Archetype-chain aggregates,
payload-profile, per-package receipts and the checkout privacy gate also
passed. Only non-sensitive aggregate counts were emitted; private names,
paths, payloads and Ghidra-derived data stayed on the Reverse runner.

This remains a parser/metadata milestone. UObject instantiation, arbitrary
class-field deserialization, UnrealScript execution, map loading, rendering
and gameplay are not yet implemented.


### Typed ByteProperty enum values

Named ByteProperty values now retain their enum FName and one-byte numeric
value together in `PropertyByteEnumValue`. A `None` enum retains the
plain-byte representation. The numeric value is not converted into a
symbolic enumerator until the matching enum declaration is available from
class metadata.


### NameProperty FName resolution

`PropertyNameValue` retains the validated package name-table index, the
serialized numeric FName suffix and the resolved base string. The raw eight
bytes remain on the tagged property. The suffix is not flattened into the
base string; UEnum symbolic-value resolution remains a separate reflection
task.


### UEnum native-tail decoder — synthetic acceptance only; real Core.upk layout pending

The native decoder implements the bounded UE3 `UField::Next` plus
`TArray<FName>` tail for the measured 860/2 and 868/3 dialects. It validates
the signed package reference, bounded array count, every name-table index and
FName suffix, and exact end-of-buffer consumption. Synthetic valid/invalid
fixtures pass, and the Outlast-only Android ARM64 static-library build passes.

The private real-package acceptance gate has **not** accepted the 11 direct
Enum-class serial exports in Core.upk (868/3). The property-list reader rejects
them before a valid None terminator can be established, and the strict native
tail decoder reports a truncated Names array when the raw serial is tested
as the standard `Next + count + FName[]` shape. A separate bounded probe
found a candidate array-count offset of 16 bytes for all 11 exports, but the
four-word prefix has not been semantically identified. Later offsets 48 and
64 only matched subsets and are not accepted. The two other packages in the
three-package validation set contain no direct Enum-class serial candidates.

Private runs #70/#71 are **not** UEnum acceptance evidence: their validator
heredoc was connected to `tee` rather than Python, so the strict payload
validation body did not execute. The corrected validator in #72–#78 ran and
exposed the real failure. No private UEnum tail has yet been accepted from
Core.upk, and no symbolic ByteProperty-to-UEnum resolution is claimed.

The next step is to identify the Core-specific prefix using the private
Ghidra analysis and additional bounded, aggregate-only checks. The runtime
decoder must continue rejecting unknown prefix layouts until their fields
and exact byte accounting are evidenced.
