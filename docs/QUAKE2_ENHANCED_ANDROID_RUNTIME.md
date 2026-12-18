# Quake II Enhanced Android runtime — Q2REPRO port

## Device game-data finding — 2026-12-18

The target device uses **Quake II Enhanced / 2023 rerelease**, not the original Quake II retail data layout. Its base-game content is supplied as a single large file:

- Source layout: `rerelease/baseq2/pak0.pak`.
- There is no separate classic `baseq2/pak1.pak` or `baseq2/pak2.pak` in this Enhanced data set.
- OAgin must stage the user's original `pak0.pak` unchanged. It must not require the classic update archives or attempt to rewrite/extract the commercial archive.

The target-device screenshot reports a Quake II `baseq2/pak0.pak` signature, and the user confirmed that this is the Enhanced edition with only that PAK file. The earlier classic Yamagi launch plan incorrectly required three base-game packages; this was based on the original retail data layout.

## Why the installed Yamagi Core is not the Enhanced engine

The currently installed `yamagi` Core is built from upstream Yamagi Quake II 8.70, based on the classic Quake II 3.21 client. It is not a Quake II Enhanced runtime.

The upstream Yamagi issue tracker records that the Enhanced `rerelease/baseq2/pak0.pak` cannot be launched by the classic Yamagi client: the engine reports a missing classic resource such as `pics/conchars.pcx`. The upstream maintainer explains that the rerelease changed assets and game code, so accepting the single PAK at the OAgin preflight layer would merely defer the failure into the engine.

The separate `yquake2/yquake2remaster` repository is an experimental compatibility fork. Its own README still lists Quake II rerelease single-player support among unfinished goals. It is therefore not the preferred basis for a full single-player Android port at this stage.

References:

- [Yamagi issue: remaster assets/Pak](https://github.com/yquake2/yquake2remaster/issues/3)
- [Experimental Yamagi Remaster fork](https://github.com/yquake2/yquake2remaster)
- [Q2REPRO source repository](https://github.com/Paril/q2repro)
- [id Software Quake II rerelease game source](https://github.com/id-Software/quake2-rerelease-dll)

## Selected Android port target: Q2REPRO

Q2REPRO is the most promising source found for this device's game-data edition. Its upstream README describes it as a Q2PRO fork intended as a drop-in replacement for the KEX Quake II rerelease engine, with the goal of full rerelease single-player and asset support. It includes a cross-platform SDL2 video/audio client, an OpenGL renderer with an OpenGL ES-aware function loader, and the rerelease game module.

The reviewed upstream `master` commit is:

`d9b759715e798cdba37200998607152480231850` (2026-11-18).

This is a candidate source pin only; it has **not** yet been ported, built or device-tested by OAgin.

### Android integration work required

1. Import the Q2REPRO source at the exact pinned commit and record its full source archive/commit provenance.
2. Keep the existing verified SDL2 2.32.10 source dependency and use the Android SDL Java/JNI namespace already present in OAgin.
3. Add a dedicated Android SDL entrypoint that exports `SDL_main`, supplies app-private game/home paths, and starts the Q2REPRO client as an Android-loadable shared object.
4. Adapt the Q2PRO Meson targets for Android NDK r28c / API 29 / `arm64-v8a`; package the client and the matching rerelease game module in a separate `q2repro` Core.
5. Update the SDL video backend to request an OpenGL ES 3.0 context on Android. The upstream SDL2 path's current `USE_GLES` block requests ES 1.1, while the QGL loader has an ES 3.0 path; these settings must be made consistent and verified.
6. Resolve Android-compatible optional libraries and use SDL audio or another supported Android audio path; do not make OpenAL a hard runtime dependency.
7. Preserve the existing OAgin touch-control overlay, lifecycle handling, private profile/save directories, Core SHA-256/ELF verification and 16 KB PT_LOAD alignment checks.
8. Build and verify Q2REPRO separately. Do not rebuild the already verified Yamagi, Quake 4, DOOM 3 BFG or any unrelated engine.

### Acceptance criteria

- The Enhanced `rerelease/baseq2/pak0.pak` is the only mandatory base-game package; optional user-provided add-on data is handled separately.
- The Core loads its exact verified ARM64 client/game libraries from its own app-private payload.
- The engine gets the correct private `rerelease/baseq2` data path and a separate writable profile directory.
- The game reaches the Enhanced main menu and starts a single-player campaign on the HONOR test device.
- Rendering, audio, touch input, save/load, suspend/resume and process recreation are tested before the Core is called playable.

Until these conditions pass, the installed classic Yamagi Core must not be presented as compatible with Quake II Enhanced, and the Q2REPRO port must not be labelled playable.
