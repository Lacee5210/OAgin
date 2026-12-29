# OAgin 0.5.119

- Restores Quake 4's centered 16:9 gameplay viewport on ultrawide Android displays. On a 2388×1080 Activity, the expected SDL/GL game surface is 1920×1080, centered with 234-pixel side margins.
- Keeps Android immersive fullscreen and the physical display at the device's native dimensions; the change affects only Quake 4's game viewport and does not change the Android display mode.
- Preserves the existing Quake 4 SDL surface contract v2, which rejects mismatched SurfaceHolder buffer, SurfaceView, measured View and viewport dimensions.
- Leaves the Quake 4 GLES backend, touch event routing, surface-local touch normalization, Android display-settings restrictions and Resolution Scale behavior unchanged.
- Reuses Quake 4 Core #399 (workflow run 52516427322) and the other twelve independently verified ARM64 Engine Core Releases. This is a package-only release; no engine is recompiled.
- App version: 0.5.119 / versionCode 127.
- CI packaging verifies all thirteen Core artifacts, APK/native SHA-256 pairing, ELF architecture and 16 KiB load alignment. After installation, the user confirmed on 2026-12-29 that Quake 4 works fully on the target Android device; the previously reported zoom-like gameplay view and camera-turn texture distortion are resolved.
