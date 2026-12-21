# OAgin 0.5.87

- Fixes the FTEQW manifest post-config execution path in the Android native source. The old Android startup path stored plus-prefixed manifest directives in defaultoverrides but never executed that list after the game's configuration files.
- Normalizes the leading plus when parsing post-config manifest commands and runs the resulting defaultoverrides command buffer immediately after CL_ExecInitialConfigs() completes.
- Retains the launch manifest's gl_screenangle 0 and sys_orientation landscape commands so they now take effect after saved Quake configuration values.
- Adds a native diagnostic line recording the effective gl_screenangle and sys_orientation values after the overrides run.
- Rebuilds only the FTEQW ARM64 Core with the pinned Android NDK 28.2.13676358. Other verified engine Cores are reused without recompilation.
- Bumps the app to versionCode 95 / versionName 0.5.87. Release publication is gated on the FTEQW native build, ELF/AArch64/16 KB/provenance checks, APK packaging and verification.
- Physical-device acceptance remains required: launch both classic Quake and the separate quake1-enhanced profile and confirm the menu, HUD and in-game view are upright in landscape. A successful CI build alone is not gameplay confirmation.

- The FTEQW ARM64 Core has now been built and published separately as [oagin-engine-fteqw-50754540083](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50754540083). The 8,740,081-byte archive passed ELF64/AArch64, 16 KB PT_LOAD alignment, Android dependency and provenance checks. Only FTEQW was rebuilt; all other engine Cores are reused unchanged.
- The 0.5.87 APK package and physical-device orientation retest are still pending. Do not treat the release as device-verified until the Quake menu, HUD and world view are confirmed upright in landscape.
