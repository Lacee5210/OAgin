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

Q2REPRO is the selected source for this device's game-data edition. Its upstream README describes it as a Q2PRO fork intended as a drop-in replacement for the KEX Quake II rerelease engine, with the goal of full rerelease single-player and asset support. The pinned source uses an SDL3 client, an OpenGL renderer with an OpenGL ES 3.0-aware function loader, and a separately built rerelease game module. Its Meson build requires Meson 1.10.0 or newer. The reviewed SDL3 wrap pins SDL 3.4.14 archive SHA-256 `30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb`.

The reviewed upstream `master` commit is:

`d9b759715e798cdba37200998607152480231850` (2026-11-18).

This is the pinned source baseline for a dedicated Android port. OAgin's branch `integrate/quake2-enhanced-q2repro` now contains the deterministic preparation script, isolated Android build script, native ELF verifier, USTAR Core packager, regression tests and an engine-only Actions workflow. The first Actions attempts stopped in SDK/NDK environment setup before running tests or compiling; the latest environment-bootstrap workflow is tracked separately below. No Android binary has passed yet and no device launch is claimed.

### Current Q2REPRO integration state

### Current Q2REPRO integration state — 2026-12-18

- Added `tools/prepare_q2repro_android.py`, pinning Q2REPRO, rerelease-game, q2proto and SDL3 3.4.14. It adds an Android `SDL_main` entrypoint, an exact absolute rerelease game-library override and an ES 3.0 SDL context.
- Added `scripts/build_q2repro_android_arm64.sh`, which is isolated to the Q2REPRO client and rerelease game module, using Android NDK 28.2.13676358 / API 29 / arm64-v8a / 16 KB linker alignment.
- Added `tools/verify_q2repro_native.py`, `scripts/package_q2repro_core.py` and focused regression tests for the strict USTAR archive and the single Enhanced `pak0.pak` data contract.
- The Core native inventory is intentionally separate and namespaced: `libOQ2SDL3.so`, `libOQ2Cxx.so`, `libq2repro.so`, `libOQ2Game.so`. No commercial game data is packaged.
- The catalogue now distinguishes `quake2` (classic/Yamagi) from `quake2-enhanced` (Q2REPRO, exactly `rerelease/baseq2/pak0.pak`). No classic Yamagi requirement was loosened.
- CI runs #50333477609 and #50333805921 stopped before regression tests/build because the self-hosted Android SDK had no NDK 28.2 and no `sdkmanager`. Run #50334079881 downloaded and checksum-verified the official Android command-line-tools archive but failed because its extracted `sdkmanager` lacked executable permissions.
- The workflow now restores executable permissions after the verified command-line-tools extraction, accepts no unverified NDK version, installs only Android Platform 29 and NDK 28.2.13676358, and exports those paths for the engine-only build.
- Latest focused Q2REPRO workflow run: [#50334403744](https://github.com/Lacee5210/OAgin/actions/runs/50334403744). It is queued at the time of this documentation update; no Q2REPRO native compile has yet been confirmed.
- The Q2REPRO Android Java Activity/Core loader/launch adapter and the app-only APK integration remain outstanding. Do not publish a Core Release or call the engine playable until the native build, Android host integration, package checks and HONOR device smoke tests pass. No other engine was rebuilt.

### Android integration work required

1. The source pin and both submodule pins are checked by `tools/prepare_q2repro_android.py`: Q2REPRO `d9b759715e798cdba37200998607152480231850`, rerelease-game `e4e233a5f38bd0a7c2c143916723386051241091`, q2proto `17cdce41baa1032dee9e79cfe2f110a90f7b13e8`.
2. Build the client against the pinned SDL3 3.4.14 wrap. The Android Java host is reused from OAgin's already integrated SDL3 Quake 4 module in a separate `:q2repro` process; the SDL3 3.4.14 native JNI references are relocated to the existing `com_oagin_quake4_sdl` namespace. Reuse of that 3.4.18 Java bridge remains a compatibility item to verify by compilation and on-device startup.
3. The preparation script changes the desktop `main()` into an exported Android `SDL_main()`, patches the SDL video backend to request an ES 3.0 context and sets the default GL profile to `es3.0`.
4. The Android build uses Meson 1.10+, NDK `28.2.13676358`, API 29, `arm64-v8a` and 16 KB linker page alignment. It builds only the `q2repro` client and the pinned rerelease game module. No other engine is in the build target.
5. The Core uses four uniquely named libraries: `libOQ2SDL3.so`, `libOQ2Cxx.so`, `libq2repro.so` and `libOQ2Game.so`. SDL3 and libc++ dependencies are renamed to private SONAMEs to avoid collisions with other engines in OAgin. The game loader receives an absolute `OAGIN_Q2REPRO_GAME_LIBRARY` path to the exact Core-verified rerelease game library and must not silently fall back to another DLL.
6. The native verifier checks ELF64/AArch64/ET_DYN, 16 KB `PT_LOAD` segments, unique SONAMEs, dependency allow-list and the exported `SDL_main` entrypoint. The packager writes strict USTAR, reopens and validates it, records per-library SHA-256 values, and includes license notices only.
7. OAgin's existing Quake II catalogue entry is explicitly labelled Classic. A separate `quake2-enhanced` entry requires only `rerelease/baseq2/pak0.pak` and selects engine ID `q2repro`; the classic Yamagi three-PAK contract is unchanged.
8. The next integration tasks are the Java Core loader/Activity/adapter, secure single-PAK launch staging, UI wiring, JVM/CI success and a separate app-only APK package. No Yamagi, Quake 4, DOOM 3 BFG or unrelated engine build may be triggered.

### Acceptance criteria

- The Enhanced `rerelease/baseq2/pak0.pak` is the only mandatory base-game package; optional user-provided add-on data is handled separately.
- The Core loads its exact verified ARM64 client/game libraries from its own app-private payload.
- The engine gets the correct private `rerelease/baseq2` data path and a separate writable profile directory.
- The game reaches the Enhanced main menu and starts a single-player campaign on the HONOR test device.
- Rendering, audio, touch input, save/load, suspend/resume and process recreation are tested before the Core is called playable.

Until these conditions pass, the installed classic Yamagi Core must not be presented as compatible with Quake II Enhanced, and the Q2REPRO port must not be labelled playable.
