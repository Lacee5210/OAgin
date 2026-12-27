# Quake 4 device validation — OAgin 0.5.116

Date: 2026-12-28  
Result source: user-confirmed device report  
Application release: [OAgin v0.5.116](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.116)  
Application version: 0.5.116-debug / versionCode 124  
Quake 4 Engine Core: #364 / workflow run 52170104855

## User-confirmed result

The user reports:

- The current Quake 4 version works.
- The in-game cursor is visible.

Record this as a successful device-level running-state and cursor-rendering confirmation. It supersedes earlier documentation that treated basic launch/cursor visibility as still pending.

## Build and package provenance

Quake 4 Core #364 was built independently in [workflow #364](https://github.com/Lacee5210/OAgin/actions/runs/52170104855). The package-only workflow [#1264](https://github.com/Lacee5210/OAgin/actions/runs/52182609285) restored that immutable Core and the other twelve verified Engine Core releases; it did not compile any native engine.

Package workflow #1264 passed:
- 630 regression tests (2 skipped).
- Quake 4 Android host unit tests.
- Exact seven-library Quake 4 ARM64 inventory and native SHA-256 provenance.
- Full fourteen-runtime ARM64 manifest/hash checks.
- ELF64/AArch64, dependency and 16 KB alignment verification.
- Combined APK verification and publication.

Published APK: `OAgin-v0.5.116-Android-ARM64-debug.apk`  
Size: 212,286,845 bytes  
SHA-256: `a58ade0858f3577cccd5ece99314685ca70fef2452672db851bd3400f13d5164`

## Scope of this device confirmation

Confirmed by the user's report: Quake 4 works in the current version and the cursor is visibly rendered.

The report does not include a separate trace proving each individual touchscreen tap, menu hit-test, button activation or audio output. Do not infer those low-level results from cursor visibility alone. Do not alter touch-coordinate transforms or the native input route without new device evidence showing a specific remaining defect.

## Decision

Keep Quake 4 Core #364 and OAgin 0.5.116 as the current verified pairing. No additional Quake 4 native rebuild is justified by this report.


## Balanced graphics preset regression report — 2026-12-28

The user reports that raising Quake 4 graphics quality to **Balanced** caused the game to exit to the OAgin Library. On the next launch, the screen showed `Settings display recovery failed: Unable to initialize OpenGL. Recovery data was retained.` and named `user-data/baseoq4/ui-settings-recovery.dat` in the persistent profile staging path.

This confirms a display-settings/OpenGL recovery failure after the graphics change. The screenshot alone does not identify which renderer option or GL/EGL operation failed. OAgin 0.5.116 already runs `Quake4SettingsRecovery` before native startup; on the next launch after this failure it should detect the explicit fatal in the previous `baseoq4/logs/openq4.log` and atomically quarantine only the failed recovery journal to `baseoq4/logs/ui-settings-recovery.failed-<timestamp>.dat`. Its bytes remain available. No game saves, normal settings, retail archives or Core data are deleted.

Device recovery step: Quit the error screen and launch Quake 4 once more. Confirm `QUAKE4_SETTINGS_RECOVERY_ARCHIVED`, renderer startup and menu entry. If the fatal repeats, export a fresh `oagin.log` so the recovery event and native `R_InitOpenGL` diagnostics can be checked. Keep the Balanced preset unselected until the baseline configuration starts reliably.

The existing report that Quake 4 launches and displays its cursor remains valid for the previous working configuration. The Balanced-preset failure is a separate regression report and does not invalidate the verified OAgin 0.5.116 / Core #364 provenance pairing. No native rebuild has been performed or requested by this report.
