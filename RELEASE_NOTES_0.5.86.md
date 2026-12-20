# OAgin 0.5.86

- Fixes the FTEQW/Quake landscape menu and HUD rotation by applying `gl_screenangle 0` after the saved game configuration loads.
- Applies `sys_orientation landscape` in the same late manifest phase to prevent stored orientation Cvars from overriding the app's landscape policy.
- Retains the existing landscape Activity lock and waits for the confirmed landscape Surface before native FTEQW startup.
- Reuses FTEQW Core #49090407738 and every other previously verified engine Core. This is an app/manifest-only update; no native engine is rebuilt.
- Adds regression tests for the generated manifest command phase/order and updates the app version to 0.5.86 / versionCode 94.
- Quake Enhanced remains a separate profile. A full KEX retest must confirm the `quake1-enhanced` route and the original `rerelease/id1/pak0.pak` plus `rerelease/QuakeEX.kpf` data layout.
