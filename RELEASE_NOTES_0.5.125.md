# OAgin 0.5.125

## Quake II Enhanced / Q2REPRO forward touch movement

- Disable generic full-forward auto-sprint for the q2repro-enhanced touch profile.
- Set its sprint key to zero so full-forward stick movement cannot inject Shift.
- Keep forward/back/strafe on W/S/A/D and retain the independent Crouch action on C.
- Add a Q2REPRO startup marker describing the effective touch profile.
- Add a source regression asserting the Q2REPRO profile cannot synthesize Shift while preserving its explicit Crouch mapping.
- This is APK-owned Java/input-profile work only. The existing verified Q2REPRO ARM64 Core and all other Engine Cores are reused unchanged.
- App version: **0.5.125** / versionCode **133**.

## Cause

The pinned Q2REPRO source defaults cl_run to 1. Its +speed modifier toggles the movement multiplier; with this default, holding Shift reduces running movement to walking speed. The shared OAgin stick previously injected Shift at maximum forward deflection, unintentionally activating the opposite of the intended auto-sprint behavior.

The new profile removes that extra key event. Physical-device validation of the crouch-like stance and normal movement speed remains required.
See [the Q2REPRO touch movement validation](docs/VALIDATION_QUAKE2_ENHANCED_TOUCH_MOVEMENT_2026-12-30.md).
