# Star Wars: Shadows of the Empire (PC) — Android runtime foundation

**State: source-prepared, not playable. No Engine Core Release is published.**

This isolated OAgin engine target is for the 1997 Windows PC release, version 1.1. It is not the N64 build and is not the separate SOTE.EXE setup program. The primary PC game executable is Sdata/Shadows.exe; SOTE.EXE is installer/launcher metadata only.

## Current contents

- An OAgin Core Host ABI v1 entrypoint named libstar_wars_shadows_oagin_plugin.so.
- A fail-closed plugin callback table. create() deliberately returns a not-ready error; it does not start a game.
- A bounded SMUSH SAN header recognizer that checks only ANIM and the first AHDR chunk tag.
- A bounded PE32/I386 export-table reader that reports whether a DATA module contains GetTheDataStub and GetLevelStub.
- Host synthetic tests and an isolated Android arm64-v8a plugin build/16 KB ELF validation workflow.

The PE/SAN helpers inspect headers only. They do not execute DLLs, extract level resources, decode movies, load audio, or implement gameplay.

## Build isolation

scripts/build_star_wars_shadows_foundation.sh creates two build trees under oagin-engine-builds/star-wars-shadows/<source-commit>/: one host-test build and one Android ARM64 build. It never uses another engine's CMake cache, generated sources or native output. The workflow is limited to this engine branch and this CMake target.

## Legal and data boundary

The repository contains no commercial game data, Shadows.exe, SOTE.EXE, SteamStub-unwrapped executable, SMUSH movie, DATAxx payload or generated lifted C. Those inputs stay in the user's private Reverse_enginering workspace. Any per-user generated recompilation output must remain private and must not be committed or included in a public Core Release.

sp00nznet/shadows-recomp and sp00nznet/pcrecomp are MIT-licensed technical references, not vendored dependencies in this initial foundation. The upstream PC recompiler uses a Windows native32 host today; the separate win32hle path is the candidate for a POSIX/SDL2 64-bit host. An Android port still has to prove the required Win32, DirectDraw/Direct3D 5, input, audio, SMUSH and DATAxx module behavior.

## Readiness gates

1. Complete hash-pinned private Ghidra export for the PC 1.1 Shadows.exe image.
2. Map its import/callback surface and resolve every DATAxx PE export contract.
3. Implement and test the user-provided data-module loader and level/resource access.
4. Port or replace the required DirectDraw/Direct3D, DirectInput, audio, movie and window APIs on Android.
5. Implement save/configuration/input/lifecycle behavior and a real render loop.
6. Only then change the plugin from fail-closed to launchable, package an ABI v1 Core, and run device gameplay tests.

Until all gates pass, do not add this engine to the public Core Store catalogue and do not call it playable.
