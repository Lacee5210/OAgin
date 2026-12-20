# OAgin 0.5.84

## DOOM 3 BFG Edition

- Correct the Q3E SDL JNI invocation to use `CallStaticVoidMethod` for Java `Q3ESDL.InitSDL()V`.
- Add JNI lookup/exception guards and SDL startup phase diagnostics.
- Run a Ghidra headless audit against the built ARM64 BFG engine library and require the SDL startup string xref.
- Rebuild DOOM 3 BFG only; reuse all other verified engine Cores.

## FTEQW / Quake

- Normalize retained `fte.cfg` renderer settings at launch.
- Preserve unrelated user settings while enforcing `sys_orientation landscape` and `gl_screenangle 0`.
- Reuse FTEQW Core #49090407738 without native recompilation.
- The supplied run selected classic `quake1`; Quake Enhanced requires its original KEX rerelease layout and `QuakeEX.kpf`.

## Validation boundary

- Version target: 0.5.84 / versionCode 92.
- Native build, package CI and physical-device tests are pending.
