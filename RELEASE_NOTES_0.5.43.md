# OAgin 0.5.43

## Jedi folder detection and persistent game data

- Restores the original title-folder-based identification for Jedi Knight II: Jedi Outcast and Jedi Academy.
- Requires the source layout: Jedi title folder, optional intermediate folder, then base/assets0.pk3.
- Copies the complete base/ subtree only on the first import for a profile.
- Creates missing private game-incoming/base/ folders automatically.
- Reuses an existing profile-private base/ directory on subsequent launches. Existing files are not deleted or overwritten and the SAF source is not recopied.
- Continues to block Jedi Outcast Multiplayer as a native launch target because the current Android OpenJK client does not include a JK2 multiplayer engine.

## Build and validation

The change is app-side Java/storage work. All native engine artefacts were reused; no individual game engine was rebuilt. Python regression tests (290 passed, 2 skipped), Gradle JVM tests, ARM64 APK assembly, all eleven runtime artefact audits and 16 KB alignment checks passed.\n\nPublished APK: [OAgin-v0.5.43-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.43/OAgin-v0.5.43-Android-ARM64-debug.apk) (483,598,193 bytes). SHA-256: `469c9ffef64c51f1dd706a51f7bf4bdef2ae2ee73a2667b8d78ba02e63ce9600`.\n\nPhysical-device gameplay validation remains pending; successful APK packaging does not confirm that the games reach their menus or levels on the target device.
