# OAgin 0.5.38 — OpenJK Android rendering fix

## Fixed

- Corrected the OpenJK Android renderer viewport being smaller than the full-screen game surface. Android SDL replaces the requested mode with the actual SurfaceView dimensions, but OpenJK could retain a saved fixed r_mode resolution in glConfig.
- The Android native window setup now reads the actual SDL window bounds immediately after creation and synchronizes glConfig.vidWidth / glConfig.vidHeight before fullscreen mode setup and EGL context creation.
- Applied the same guard to both SDL window creation paths. Invalid surface dimensions fail the window setup rather than silently starting with a mismatched render viewport.
- Added regression coverage tying the SDL Android SurfaceView dimensions to the OpenJK renderer viewport update.

## Included runtimes and validation boundary

- Preserves the existing Jedi Outcast single-player, Jedi Academy single-player and Jedi Academy multiplayer runtime variants.
- No commercial game assets are bundled.
- CI must complete the native ARM64 build, full engine matrix verification, APK packaging, SHA-256 attestation and 16 KB alignment checks before this version is considered a verified build.
- Physical-device rendering and touch-input smoke testing remains required after installation.
