# Quake 4 Balanced graphics preset — OpenGL recovery failure

Date: 2026-12-28  
Source: user-provided device screenshot and reproduction description  
App/Core pairing context: OAgin 0.5.116 / Quake 4 Core #364 (run 52170104855), based on the immediately preceding device validation

## Reproduction reported by the user

1. Increase the in-game Quake 4 graphics quality to **Balanced**.
2. Quake 4 exits back to the OAgin Library.
3. On the next launch, the engine displays:

```text
Settings display recovery failed: Unable to initialize OpenGL.
Recovery data was retained.
```

The screen points to:

`.../files/oagin/runtime-staging/quake4_quake4/<profileId>/user-data/baseoq4/ui-settings-recovery.dat`

and says the game can start with the last saved settings after this failed display-recovery journal is removed.

## What is established

- The failure follows the Balanced graphics-quality change.
- The next engine startup cannot complete the saved display-settings recovery because OpenGL initialization fails.
- The engine retains `ui-settings-recovery.dat` rather than silently discarding the failed display transaction.
- The screenshot does not identify the exact cvar, EGL config, GL context attribute, resolution, multisampling or driver call that failed. Do not claim a specific unsupported setting without the native log.

## Existing safe recovery in OAgin 0.5.116

`Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery()` runs before the next native engine startup. It checks the previous profile's `baseoq4/logs/openq4.log` for `FATAL: Settings display recovery failed:` or `FATAL: Settings startup recovery failed:`, and verifies that the failure occurred after the latest renderer-start marker.

When that evidence is present, it atomically moves only `baseoq4/ui-settings-recovery.dat` to a timestamped backup in `baseoq4/logs/`:

`ui-settings-recovery.failed-<timestamp>.dat`

The backup preserves the original bytes. Saved settings, save games, retail PK4 files, installed Core binaries and other engine files remain untouched. Symbolic links and paths outside the app-private profile are rejected.

## Next device check

1. Press **Quit** on the error screen.
2. Start Quake 4 once more without reapplying the Balanced preset.
3. Verify that the next exported `oagin.log` contains `QUAKE4_SETTINGS_RECOVERY_ARCHIVED`, followed by successful GLES/OpenGL renderer startup and main-menu entry.
4. If the same fatal repeats, export the fresh `oagin.log`. Inspect the recovery marker and captured `openq4.log` around `R_InitOpenGL` before modifying renderer cvars or native code.

## Scope / build decision

This is a renderer-settings recovery issue, not evidence of an invalid Core or mismatched native-library provenance. Keep Quake 4 Core #364 and the verified OAgin 0.5.116 package unchanged while checking recovery. No native engine rebuild is justified by the screenshot alone. Do not retry the Balanced preset until the baseline launch has been restored and the failing renderer setting is identified.
