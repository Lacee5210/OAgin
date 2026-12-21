# OAgin 0.5.90 — Quake 1 Android landscape renderer correction

- Fixes the persistent Quake 1 sideways/compressed rendering observed on the target Android device even though the Activity and EGL Surface were correctly in landscape.
- Root cause: FTEQW used the user-editable `gl_screenangle` CVar independently in OpenGL 2D/HUD projection, OpenGL 3D camera setup, software 2D projection, software 3D camera setup, and console/HUD virtual-resolution calculation. The previous manifest-only `gl_screenangle 0` override could not guarantee a zero-degree transform across all renderer paths.
- Adds the shared native `Oagin_FTE_ScreenAngle()` policy. On Android it always returns zero degrees and logs the effective landscape renderer setting once; on other platforms it preserves the upstream `gl_screenangle` CVar.
- Updates the FTEQW source patcher and regression fixtures to check every OpenGL/software 2D/3D path, the console/HUD dimension calculation, patcher idempotence and fail-closed behavior on unknown upstream layouts.
- Rebuilds exactly one native engine: FTEQW ARM64 with Android NDK 28.2.13676358. Isolated workflow [#50886566739](https://github.com/Lacee5210/OAgin/actions/runs/50886566739) passed 537 Python tests (2 skipped), linked `libftedroid.so`, and passed ELF64/AArch64, Android dependency-closure and 16 KB `PT_LOAD` checks.
- Publishes the independently verified FTEQW Core [oagin-engine-fteqw-50886566739](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50886566739). Archive size: 8,738,985 bytes. SHA-256: `d412fd2ed6152996fb64308b16fb08726d655e51c4343bd0fdf3835114c38b26`.
- All other engine Core artifacts are reused unchanged. No Quake 4, DOOM 3 BFG, GZDoom, or other native engine was rebuilt.
- App versionCode: 98. App versionName: 0.5.90.
- The package-only APK build must pass the Android JVM tests, all thirteen engine/runtime provenance checks, APK native-library hash checks and 16 KB APK ZIP alignment before publication.
- Physical-device acceptance remains pending until OAgin 0.5.90 is installed and classic Quake plus a Quake I mission pack both display the menu, HUD and 3D world upright in landscape.

Technical root-cause and acceptance record: [docs/VALIDATION_FTEQW_ANDROID_DISPLAY_ROTATION.md](docs/VALIDATION_FTEQW_ANDROID_DISPLAY_ROTATION.md).
