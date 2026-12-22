# Outlast Native — clean-room UE3 runtime foundation

**Status: source foundation in progress. This is not a playable Outlast Engine Core.**

This directory is a separate, platform-independent C++ runtime project for the future
outlast-native Android ARM64 Core. It is intentionally separate from OAgin's existing
outlast Linux Lazy-JIT Core, which executes the user's Linux x86-64 game executable.

## Current implementation

- Strict UE3 package signature, version and FPackageFileSummary parsing for the
  measured Outlast UE3 868 / licensee 3 package dialect.
- Compressed-chunk metadata validation, including physical/virtual ranges,
  per-block sizes, overlap, truncation and aggregate compressed/decompressed sizes.
- Logical package reads across the raw package summary and decompressed chunks.
- zlib and LZO1X decompression. LZO uses the pinned MIT-licensed AxioDL/lzokay
  implementation; the GPL-licensed liblzo2 is deliberately not included.
- FString/FName name-table parsing and the 28-byte UE3 import table, including
  signed package references and FName bounds validation.
- Version-868/3 variable-length FObjectExport parsing, bounded by DependsOffset,
  including serial-data ranges, object references, the split 64-bit object flags,
  export flags, NetObjectCount, GUID and U3unk6C.
- A small decompressed-block cache so name/import/export scans do not repeatedly
  decompress the same LZO/zlib block.
- Host-side synthetic package tests, including malformed references, export
  boundaries and a metadata fixture matching the supplied Outlast Core.upk chunk map.
- outlast_ue3_inspect, a host-side metadata-only validation tool for a locally
  restored package. It prints counts and codec/version information, not game assets.

## Important limits

- The depends table and package-level object reference graph are not yet parsed.
- Export serial payloads are not yet deserialized into UObject/class/property data.
- Tagged properties, UObject/class deserialization, package dependency resolution,
  TFC bulk data, texture/mesh/animation/material decoding and UnrealScript are not
  implemented.
- Rendering, audio, physics, input, menus, save/checkpoint and Outlast gameplay
  are not implemented.
- There is no OAgin ABI v1 plugin entrypoint, runtime manifest, Core archive or
  device-playable build yet. We will not publish a dummy Core or expose it as
  launchable until the actual runtime implements the required behavior.

## Build and test

Host parser regression tests:

    cmake -S outlast-native-runtime -B build/outlast-native-host -DOUTLAST_BUILD_TESTS=ON
    cmake --build build/outlast-native-host --parallel
    ctest --test-dir build/outlast-native-host --output-on-failure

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
