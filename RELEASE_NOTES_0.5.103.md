# OAgin 0.5.103 — Quake 4 display-recovery journal

## Quake 4 on Android

- Detects a previous openQ4 `Settings display recovery failed` / `Settings startup recovery failed` recorded in the profile's last `baseoq4/logs/openq4.log`.
- Atomically quarantines only the stale `baseoq4/ui-settings-recovery.dat` to a timestamped file in `baseoq4/logs/`, preserving the exact bytes for diagnosis.
- Leaves the journal untouched unless the previous log proves that a display-recovery failure occurred after the latest renderer-start marker.
- Rejects symbolic links and paths outside the app-private Quake 4 profile.
- Does not delete saved settings, save games, retail PK4 files, installed Engine Cores or any other engine runtime.

## Build and verification

- App version: 0.5.103 / versionCode 111.
- Quake 4 Core #281 (`51810279726`) reused unchanged.
- Package-only ARM64 APK build; no native engine compilation selected.
- Device acceptance still requires the recovery archive event, menu entry and a successful single-player map load.
