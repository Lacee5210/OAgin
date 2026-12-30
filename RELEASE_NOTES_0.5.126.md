# OAgin 0.5.126

## Quake II Enhanced touch controls

- Add a dedicated, profile-gated `WHEEL` button to the FPS touch HUD. Q2REPRO maps the press-and-hold action to Android F8 and the native `+wheel` command; touch-up sends the corresponding release.
- Reassert `bind c +movedown` in a private `baseq2/oagin-mobile-controls.cfg` file so the CROUCH button works as a hold action and reliably releases.
- Execute the private mobile-controls config before opening the Q2REPRO main menu.
- Keep full-forward automatic Shift injection disabled; W/S/A/D movement remains unchanged.
- The shared HUD button is hidden for engines that do not opt in with a non-zero weapon-wheel key.
- Update the Android host/tests/documentation only; the verified Engine Cores are reused unchanged.

App version: **0.5.126** / versionCode **134**.

## Package scope

The package selector is `engine=package`. This APK update must reuse the previously verified 13 ARM64 Engine Core Releases and must not invoke any native engine compiler. The independent Q2REPRO circular wheel fallback is built and released through the Q2REPRO-only Core workflow.

## Device acceptance

Pending installation on the target Android device:
- Hold CROUCH: player ducks; release: player stands.
- Hold WHEEL: circular inventory appears; drag/look to select; release: chosen weapon is equipped.
- Confirm the wheel has no magenta/black checkerboard and that normal gameplay rendering/touch controls still work.
