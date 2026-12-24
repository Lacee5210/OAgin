# Star Wars: Shadows of the Empire (PC) — Android port plan

## Target identity

- Game: 1997 Windows PC release, patch/build 1.1.
- Primary gameplay executable used for private analysis: Sdata/Shadows.exe (PE32/I386).
- SOTE.EXE is a separate setup/launcher and is not the primary game target.
- Sdata/DATA00.DLL through DATA31.DLL are level-data modules, not assumed to be ordinary system dependencies.
- .SAN files use the outer SMUSH ANIM signature and first AHDR chunk tag; this source foundation recognizes the signature only.

The PC 1.0 CD executable has a different link/layout and is not supported by the 1.1 address map. Do not mix the builds.

## Port architecture

The first OAgin source layer uses Core Host ABI v1 and an engine-specific ID star-wars-shadows. It is kept in star-wars-shadows-runtime/, separate from OpenJK and every other game engine. No Java Activity, Gradle module, APK rebuild or modification of another engine is required for a later ABI-compatible Core.

The technical research route is static recompilation of the user's own PC 1.1 executable into local-only guest C, paired with a POSIX/SDL2 Win32 host. The public sp00nznet/shadows-recomp project has an MIT-licensed Windows native32 host; sp00nznet/pcrecomp contains a separate win32hle host intended for POSIX/SDL2 and 64-bit hosts including ARM64. These are candidate technical references, not yet integrated dependencies. The Shadows-specific Windows host uses a Steam ddraw.dll Direct3D 9 wrapper; the POSIX win32hle implementation's DirectDraw and Direct3D support must be measured against the actual game imports before it can replace that wrapper.

Source references pinned during this review:

- sp00nznet/shadows-recomp main: 3111a95fbbd41ebbd69f52f80e181c75872d8339 (MIT).
- sp00nznet/pcrecomp main: e76ed5982eed1b3a5188fb6ca888ff52256a8ad4 (MIT).

Generated C from the original PC game is derived from proprietary game code. It must remain on the owner's private build machine; it is not included in this repository, Actions artifacts or public Core Releases.

## Current source foundation

- sote_game_data: bounded header-only probe for SMUSH SAN and PE32/I386 export metadata.
- star_wars_shadows_oagin_plugin: ABI v1 native entrypoint with the exact engine ID and required callbacks.
- The plugin intentionally rejects create() with a not-ready status. It is a build/ABI foundation, not a launchable engine.
- Host CTest covers synthetic SAN/PE32 fixtures and plugin ABI behavior.
- An isolated Android NDK workflow builds only this engine's AArch64 shared library and checks its exported symbol and 16 KB PT_LOAD alignment.

The workflow does not restore any game files, build the APK, create a Core archive or rebuild any other engine.

## Ghidra investigation milestones

1. Hash-pin the user-owned PC 1.1 Sdata/Shadows.exe input and finish the private Ghidra metadata export.
2. Map import usage and native callback edges for DirectDraw/Direct3D, DirectInput, DirectSound/winmm, registry, file I/O, timers and thread lifecycle.
3. Inspect the 32 DATAxx modules' PE exports, call sites and per-level resource contracts; distinguish payload bytes from their small PE loader stubs.
4. Map SAN/SMUSH chunk handling without exporting game media or proprietary decoded assets.
5. Compare the observed call surface to pcrecomp/runtime/win32hle; implement only the missing APIs needed by this title.
6. Use synthetic fixtures and private user-owned files to validate the loader, then test a representative level on Android.

## Acceptance policy

Passing CMake, CTest, an ARM64 ELF check or Ghidra import alone is not a playable-game claim. Core packaging is blocked until the runtime no longer depends on the original executable during launch, the plugin implements the game loop and rendering/audio/input/lifecycle requirements, and a real device smoke test succeeds.

## Initial isolated ARM64 foundation build — 2026-12-24

Private OAgin workflow [#51670327276](https://github.com/Lacee5210/OAgin/actions/runs/51670327276) completed successfully from source commit `7aebb494128b8156aaffeb77fbe6ce7833fc5a0b` using Android NDK `28.2.13676358`.

- Host CTest: 2/2 tests passed (synthetic SMUSH/SAN and DATAxx PE32 export-probe fixtures; ABI v1 fail-closed plugin contract).
- Android target: `arm64-v8a`; `libstar_wars_shadows_oagin_plugin.so` built as AArch64 `ET_DYN`.
- Dynamic symbol `oagin_core_query_v1` verified as a globally visible function.
- Every `PT_LOAD` segment verified at 16 KB or greater alignment.
- Development plugin size: 12,704 bytes; SHA-256: `f20a0f7283fb53a1660cd80cc1e956cc8e2e987be8eae0db7df7db0c70a7808e`.
- The workflow confirmed that no commercial game data, executable, DATAxx payload or generated lift was present in the public source checkout.

This result proves only the isolated source/ABI build foundation. The plugin's `create()` deliberately returns a not-ready error; it is not launchable and is not packaged into a Core archive or Release. No APK or other engine target was built.