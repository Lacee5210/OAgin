# Outlast without OLGame.exe — open-source native engine feasibility

**Status: no compatible drop-in UE3 engine identified; a separate clean-room Outlast-native source foundation has now been started, but no playable Core exists.** This report records the original source/compatibility investigation and the implementation route chosen from it. It deliberately does not publish an empty/dummy Core or relabel an unrelated engine as Outlast-compatible.

## User requirement

Build a native Android ARM64 Outlast engine from an open-source engine project, with the user's legally owned GOG game data, but without requiring the original `OLGame.exe`.

The required distinction is between:
- an engine that can parse some Unreal package assets;
- a UE3-compatible runtime that understands the game's cooked packages, object/class serialization, UnrealScript bytecode, gameplay systems, physics, audio and rendering;
- the game-specific Outlast code that implements the actual game.

Only the third combination can run the original Outlast game rather than an unrelated demo or a visual asset viewer.

## Game technology boundary

Outlast (2013) is identified as an Unreal Engine 3 game (UE3 version 12046 in the Unreal Engine game list). The Windows release uses Direct3D 9 / Shader Model 3; Linux/macOS ports use OpenGL. The cooked game content includes UE3 `.upk` packages and related resources, but the game logic is not fully represented by those asset files: the title's native game module and UnrealScript classes/runtime participate in executing the game.

A generic engine build is not sufficient. Godot, Open 3D Engine, id Tech-derived engines, OpenJK, dhewm3 and similar unrelated engines do not natively load UE3 cooked packages or execute Outlast's UnrealScript/game-specific classes. A port to one of them would be a major game-engine and game-logic reimplementation, not a Core build or a drop-in compatibility layer.

## Candidate projects reviewed

### 1. Epic UDK / Unreal Engine 3

Epic's legacy UDK documentation says UDK does not include the underlying UE3 C++ engine source code; it includes UnrealScript and editor integrations. Epic also states UDK projects are governed by its EULA and cannot be re-licensed under GPL/LGPL/open-source terms. Epic no longer ships or updates UE3/UDK.

This is therefore not a public open-source native UE3 runtime that OAgin can fork and redistribute as a GPL/MIT Core. Access to a separately licensed full UE3 source tree would be a different, license-gated route.

References:
- https://www.unrealengine.com/previous-versions/udk-licensing-resources
- https://www.unrealengine.com/previous-versions

### 2. OpenOL (ShyKiss/OpenOL)

Repository: https://github.com/ShyKiss/OpenOL

The README describes OpenOL as a modified Outlast client for modding convenience and explicitly says users still need the original Outlast source files and a licensed copy of the game. The build guide says:
- Outlast source is required and is not provided.
- The developer will not provide links to the Outlast source.
- The expected source tree includes `Development/Src/` (~8.6 GB), `Development/External/` (~30 GB), `Development/Tools/`, `Engine/`, `OLGame/` and binaries.
- Build order includes UnrealBuildTool, relay/ImGui dependencies, `OLGame.exe`, UnrealScript compilation and package cooking.
- The documented Windows toolchain is Visual Studio 2012 and DirectX SDK June 2010; its Linux workflow runs MSVC through Wine.
- The repository's `.gitignore` says the root is a full game install plus UE3 source tree and that only files differing from the original engine are tracked.
- The inspected repository has no root LICENSE/COPYING/NOTICE file and no documented Android ARM64 native build target.

This project is not a self-contained, permissively licensed UE3 engine source release. It cannot be used to create a redistributable OAgin Core from only the GOG installed game data. It requires the very proprietary UE3/Outlast source tree that is not shipped with the user's GOG game installation. It also produces an `OLGame.exe` on its documented Windows build path, rather than a portable UE3-compatible Android runtime.

References:
- https://github.com/ShyKiss/OpenOL
- https://github.com/ShyKiss/OpenOL/blob/main/docs/BUILD.md
- https://github.com/ShyKiss/OpenOL/blob/main/.gitignore

### 3. VinTeRuS/outlast-re

Repository: https://github.com/VinTeRuS/outlast-re

This Android project statically recompiles the specific 32-bit Windows x86 `Binaries/Win32/OLGame.exe` into C and executes the result on ARM64 with a Win32 host and DXVK. It is not a general UE3 replacement engine and it explicitly depends on the original PE32 executable plus per-game recompiler metadata. Its public source snapshot does not contain the Ghidra function export/generated recompilation inputs needed for a reproducible build. The reviewed repository has no root source license. It therefore fails the user's no-`OLGame.exe` requirement and is not an eligible source to vendor/repackage without permission.

The user's uploaded executable was independently verified against this project's pinned target, but that does not make the executable-free route possible.

Reference:
- https://github.com/VinTeRuS/outlast-re

### 4. Linux Outlast Android port

The existing OAgin Linux Outlast Core uses an Android ARM64 Lazy-JIT port to execute the user's Linux x86-64 GOG `Binaries/Linux/OLGame.x86_64`. It still requires a native game executable (ELF) and cannot consume the Windows cooked game folder alone. This is not a solution to the no-executable requirement.

Reference:
- https://github.com/zwaetschge/outlast-android

## Why a generic Godot/O3DE build would be misleading

UE3 cooked packages are not ordinary loose textures/models that can be copied into an arbitrary engine. A compatible runtime needs the correct package reader, object and class system, serialization versions, texture/material/shader pipeline, skeletal animation, physics integration, audio integration, UI/Scaleform behavior, streaming and UnrealScript execution. It also needs Outlast's specific classes and game-state logic.

Building a generic open-source engine for Android would prove only that the engine compiles. It would not prove it can open Outlast's packages, instantiate its world, run its scripts, render the expected materials or implement its gameplay. We will not mark such a binary as an Outlast Core.

## Valid routes that remain

1. **Obtain an explicitly licensed UE3/Outlast source tree and Android port permission.** Then build a game-specific UE3 ARM64 runtime. The public UDK package is not sufficient because it lacks the underlying C++ engine source.
2. **Obtain a truly open-source UE3-compatible runtime** with a documented license and Outlast package/UnrealScript compatibility. No such drop-in project was identified in this review.
3. **Fund a clean-room reimplementation.** This is a substantial independent engine/gameplay project: implement the required UE3 package/runtime subset, load legally owned game assets and reimplement Outlast's game classes. It is not achievable by compiling an unrelated engine and remains a long-term project.

## OAgin integration constraints

- Keep the existing Linux `outlast` Core and its strict `Binaries/Linux/OLGame.x86_64` validator unchanged.
- Do not accept Windows PE files as Linux ELF and do not rename executables to bypass validation.
- Any future executable-free runtime must have its own engine ID (for example `outlast-native`), its own manifest and an OAgin Core Host ABI v1 plugin entrypoint.
- A per-engine build must only build that engine; package-only builds must reuse all prior verified engine artefacts.
- Never commit the user's commercial game files, generated game code, keys or proprietary source tree to the public repository.
- Do not publish native binaries derived from unlicensed third-party code or game source.

## Implementation update — 2026-12-22

The clean-room route has now been started in a separate branch, without changing the existing Linux `outlast` Core:

- Branch: `feature/outlast-native-ue3-foundation`.
- Source: `outlast-native-runtime/`, independent C++17/CMake project.
- Current parser layers: UE3 868/3 package summary, compressed chunk/block maps, zlib and LZO1X reads, FString/FName name table, 28-byte import table, variable-length FObjectExport metadata bounded by DependsOffset, and the per-export dependency arrays starting at DependsOffset.
- LZO dependency: MIT-licensed AxioDL/lzokay pinned to commit `3827d2139dae9c962fec388ba6bb64fc3d263169`; the GPL-licensed liblzo2 implementation is not vendored.
- Host-side synthetic regression tests and an isolated Android `arm64-v8a` static-library build have passed on the OAgin self-hosted runner using NDK `27.3.13750724`.
- The build output is only a static parser/runtime foundation. It is not an Android plugin, Engine Core archive, APK or playable game.

The current validation evidence does not yet include a successful read of the actual private `Core.upk` using the new C++ library. The private validation workflow is queued for the Reverse_enginering self-hosted runner; commercial data and detailed parse output will remain there.

## Result of this review

No compatible, independently licensed drop-in UE3 engine source and reproducible Outlast-specific build input were found. A clean-room implementation has begun, but **no playable native Outlast Core has been built or released**. The existing Linux Outlast Core and all other engines remain unchanged. The implementation status and outstanding acceptance gates are tracked in [OUTLAST_NATIVE_RUNTIME.md](OUTLAST_NATIVE_RUNTIME.md).
