# OAgin 0.5.113

- Synchronizes the APK-owned Quake 4 native libraries with independently downloadable Quake 4 Core #355 / run 52116028234.
- Includes the Quake 4 v8 Android touchscreen-menu route: finger input uses an Android-specific gate while the desktop mouse path remains unchanged.
- Keeps the pinned openQ4 v0.15.0 source, retained-menu input target handling, K_MOUSE1 diagnostics, native SHA-256 verification, dependency closure and 16 KB ELF alignment checks.
- Package-only application update: the other twelve verified Engine Cores are reused unchanged; no other engine is rebuilt.
- App version: 0.5.113 / versionCode 121.
- Physical-device title-menu activation, OpenAL audio playback and single-player gameplay still require retesting with this APK and Core installed.
