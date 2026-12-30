# Quake II Enhanced crouch and weapon-wheel touch controls — validation

Date: 2026-12-30  
App target: OAgin 0.5.126 / versionCode 134  
Engine: Q2REPRO / Quake II Enhanced

## User-reported regression

The user reported that after the prior Core update, the CROUCH control no longer caused crouching and the circular weapon inventory was not visible/available from the touch HUD.

## APK-owned correction

- The shared HUD now supports an optional `weaponWheelKey` and a dedicated WHEEL button. It is profile-gated: default value zero leaves the button absent for other engines.
- Q2REPRO sets the key to Android F8. Press-down sends F8 down; touch-up sends F8 up, so the native `+wheel/-wheel` lifecycle is preserved.
- On launch, the Activity writes `oagin-mobile-controls.cfg` inside the app-private user's `baseq2` directory. It contains:
  - `bind c +movedown`
  - `bind F8 +wheel`
- The Activity executes this file after configuring `basedir` and `homedir` and before `+pushmenu main`.
- The config path is canonicalized and kept within the private `baseq2` directory; symlink paths are rejected.
- The Q2REPRO joystick keeps automatic Shift disabled.

## Native circular wheel correction

The isolated Q2REPRO Core patch replaces the missing/invalid KEX wheel background with a procedural concentric circular plate, using the renderer's existing fill primitive. Missing wheel-button art is replaced with a cross pointer. If valid KEX artwork is present, the original art remains in use. Weapon-slot icons, names, ammo and native selection logic are unchanged; no proprietary game artwork is redistributed.

## Build isolation

- OAgin APK: package-only, all previously verified Engine Core artifacts reused; no native engine compilers selected.
- Q2REPRO Core: separate Q2REPRO-only ARM64 build; no other Core rebuild.
- The package workflow and Q2REPRO workflow are independent.

## Device acceptance checklist

Pending target-device test:
- [ ] Hold CROUCH: the player crouches.
- [ ] Release CROUCH: the player stands.
- [ ] Hold WHEEL: circular weapon inventory appears.
- [ ] Move/look while holding WHEEL: highlighted slot follows the pointer.
- [ ] Release WHEEL: selected weapon is committed and wheel closes.
- [ ] No magenta/black checkerboard appears behind the wheel.
- [ ] Weapon icons, names and ammo counts remain readable.
- [ ] Standard movement, firing, aiming, jumping and menus remain functional.

CI success alone is not device acceptance.
