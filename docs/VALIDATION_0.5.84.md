# OAgin 0.5.84 — BFG SDL JNI and FTEQW renderer-angle correction

Date: 2026-12-20

## Source-level findings

- DOOM 3 BFG: the supplied device log reaches Q3E callback registration, native engine load and `GetIDTechAPI`, then aborts directly after `SDL2 API found!`. Source inspection found Java `Q3ESDL.InitSDL()V` called by JNI `CallStaticObjectMethod`; the source preparer now changes this to `CallStaticVoidMethod`.
- FTEQW: Activity and EGL Surface are already landscape, and native startup returns success. The app now normalizes preserved renderer CVars in `fte.cfg` and appends `gl_screenangle 0`.
- The supplied run selected classic `quake1`, not `quake1-enhanced`; Enhanced/KEX data and `QuakeEX.kpf` were not staged.

## Engine isolation

- DOOM 3 BFG: selected as the sole native engine rebuild.
- FTEQW Core #49090407738: reused, no native rebuild.
- Quake 4 and all other engine Cores: unchanged and not rebuilt.

## Required validation

1. Python source-contract regressions and full repository tests pass.
2. BFG isolated ARM64 build passes ELF/dependency/16 KB verification.
3. Ghidra headless audit locates the SDL startup string and function xref.
4. New BFG Core Release is published and its run ID is recorded.
5. Package-only APK build passes Gradle, DEX, native inventory, SHA-256 and 16 KB checks.
6. On device, restart OAgin after installing the new BFG Core and verify renderer/title-screen startup.
7. Verify classic Quake upright; separately import the complete Enhanced KEX layout to test `quake1-enhanced`.

CI success does not replace physical-device verification.

## CI follow-up — Android test contract correction

The PR #31 workflow passed the Python source checks but the Android JVM test task reported one failing test out of 173. The failing Quake Enhanced launch-plan assertion expected the two-character text backslash+n; the manifest builder correctly emits an actual newline character. The assertion has been corrected to match the real manifest output. This change does not alter runtime behavior or relax the required QuakeEX.kpf validation.

The device log still records classic quake1 with autoEnhanced=false. It is not evidence that the KEX Enhanced profile launched or that the renderer correction is device-verified. A complete rerelease import and a physical-device retest remain required.

## CI follow-up — dynamic ARM64 runtime matrix totals

The strict USTAR Quake 4 republish completed successfully from the existing native artifact. It added Quake 4 as a verified module in the ARM64 readiness audit. The old regression assertions still assumed the previous fixed 11-runtime count (or 13 in strict mode) and a zero verified count. The current audit correctly reports 1/12 for the non-strict run and 1/13 for the strict run because Quake 4 is verified while the other listed runtimes are still pending. The affected tests now compute the summary from the actual PASS/PENDING engine rows rather than hard-coding the old matrix size. No engine build is run by this test-only correction.
