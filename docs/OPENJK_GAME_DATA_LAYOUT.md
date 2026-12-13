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


## Per-profile diagnostics and offline export

OAgin keeps diagnostics inside the same private profile session, alongside (not inside) the imported game-data directory:

    files/oagin/runtime-staging/openjk_<gameId>/<profileId>/
    ├── game-incoming/
    │   ├── oagin-process.log
    │   ├── oagin-process.log.lock
    │   ├── oagin-process.log.1       (when the current log has rotated)
    │   └── base/
    │       ├── assets0.pk3
    │       └── ...
    └── openjk-home/<gameId>/base/qconsole.log

`oagin-process.log` records OAgin's scan, detection, import, profile and launch steps. The app process and the isolated OpenJK `:openjk` process append to the same file using a file lock. The current log rotates at 2 MiB and retains one previous file as `oagin-process.log.1`.

OpenJK's own console output is enabled with `+set logfile 2` and is stored separately as `openjk-home/<gameId>/base/qconsole.log`. Both logs are combined when exported. These files are outside `game-incoming/base/`; they do not modify the imported PK3 archives or game assets.

To send diagnostics without USB:
1. Open OAgin → **Settings**.
2. Select **EXPORT OPENJK LOG**.
3. Choose the affected game/profile when prompted.
4. Save the generated `OAgin_<game>_<profile>_diagnostics.log` file using Android's document picker (for example, to Downloads).
5. Attach that file to the support conversation.

The export contains the current and rotated OAgin process log and the most recent portion of the native OpenJK `qconsole.log`. It includes Android-side Java stack traces when available. It cannot record a native crash that occurs before the OpenJK console/file system initializes; in that case, the exported log will still show the last OAgin/SDL startup stage reached.

An existing incomplete or invalid private installation is reported by the launch validator. It is not automatically replaced, because silently overwriting a user's existing game data would be unsafe. Create a new profile for a separate imported copy rather than relying on automatic overwrite.
