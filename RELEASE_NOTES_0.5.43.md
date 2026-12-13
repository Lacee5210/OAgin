# OAgin 0.5.43

## Jedi folder detection and persistent game data

- Restores the original title-folder-based identification for Jedi Knight II: Jedi Outcast and Jedi Academy.
- Requires the source layout: Jedi title folder, optional intermediate folder, then base/assets0.pk3.
- Copies the complete base/ subtree only on the first import for a profile.
- Creates missing private game-incoming/base/ folders automatically.
- Reuses an existing profile-private base/ directory on subsequent launches. Existing files are not deleted or overwritten and the SAF source is not recopied.
- Continues to block Jedi Outcast Multiplayer as a native launch target because the current Android OpenJK client does not include a JK2 multiplayer engine.

## Build and validation

The change is app-side Java/storage work. All native engine artefacts are reused; the individual game engines are not rebuilt. Gradle/JVM CI and physical Android gameplay validation are pending.
