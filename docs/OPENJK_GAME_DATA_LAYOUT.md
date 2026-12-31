# Jedi game-data folder layout

OAgin uses the legacy folder-based Jedi title identification contract. The selected Android Storage Access Framework (SAF) tree must expose both the title folder and the game's base/ directory.

## Expected source layout

    Selected game library/
    ├── Jedi Knight II/
    │   └── GameData/
    │       └── base/
    │           ├── assets0.pk3
    │           ├── assets1.pk3
    │           └── ...
    └── Jedi Academy/
        └── GameData/
            └── base/
                ├── assets0.pk3
                ├── assets1.pk3
                └── ...

The intermediate GameData/ folder may have another name. The important path contract is:

- Jedi Outcast: a recognized Jedi Knight II / Outcast / JK2 title folder, followed by base/assets0.pk3.
- Jedi Academy: a recognized Jedi Academy / JKA title folder, followed by base/assets0.pk3.

The app scans the parent-folder names and does not open the commercial PK3 to decide which title it is. OpenJK validates the PK3 archive after the private data directory is prepared.

## Which folder to select in Android

Select the complete folder that contains the title directory (or select the Jedi title directory itself). Do not select only:

- the base/ directory;
- the assets0.pk3 file;
- a generic GameData/ directory if the parent folder that names the Jedi title is above it.

When the title-folder segment is absent from the SAF path, OAgin marks the result AMBIGUOUS rather than guessing between Outcast and Academy.

## Private profile storage and repeated launches

For each OpenJK game/profile, OAgin stores the imported data below:

    files/
    └── oagin/
        └── runtime-staging/
            └── openjk_<gameId>/
                └── <profileId>/
                    └── game-incoming/
                        └── base/
                            ├── assets0.pk3
                            ├── assets1.pk3
                            └── ...

On first import, OAgin creates the missing game-incoming/base/ directories and copies the full contents of the source base/ directory. When the profile already has a base/ directory, PLAY reuses those files and does not clear, overwrite or recopy them.

An existing incomplete or invalid private installation is reported by the launch validator. It is not automatically replaced, because silently overwriting a user's existing game data would be unsafe. Create a new profile for a separate imported copy rather than relying on automatic overwrite.


## OAgin-managed JK2MV Multiplayer menu package

For the Jedi Outcast Multiplayer client, OAgin also manages its own JK2MV menu/compatibility package at the private profile path `game-incoming/base/assetsmv.pk3`. This is separate from the legally obtained commercial files such as `assets0.pk3` and `assets1.pk3`; the app never rewrites those commercial archives as part of this menu-package update.

When an older OAgin menu PK3 already exists, the app compares the internal entry paths and uncompressed file bytes with the authenticated current OAgin package. ZIP metadata differences alone (timestamps, compression and entry order) are allowed. If the payload is identical, the old OAgin-generated container is atomically refreshed. If the internal file list or any file contents differ, or the archive is malformed/unsafe, the existing file is kept untouched and the multiplayer launch gate reports a conflict. This prevents overwriting user/mod content while allowing safe upgrades from earlier OAgin versions.
