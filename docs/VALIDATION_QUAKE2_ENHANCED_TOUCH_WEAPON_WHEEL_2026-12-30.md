## OAgin 0.5.126 package-only build #1411 — published

- Workflow: [#1411 — success](https://github.com/Lacee5210/OAgin/actions/runs/52740187859).
- Stable release: [OAgin 0.5.126](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.126).
- APK: `OAgin-v0.5.126-Android-ARM64-debug.apk`, 211,864,389 bytes.
- APK SHA-256: `8cc780908101aee8f53701cdefec48560368911135512724d9166802af696e62`.
- SHA-256 sidecar uploaded.
- Clean-source regression suite: 665 passed, 2 skipped, 0 failures.
- Quake 4 Android host tests passed; all 13 selected Core run IDs were validated and their artifacts restored.
- Fourteen-runtime ARM64 manifest/native hash inventory and all packaged ELF/16 KB alignment checks passed.
- The package selector remained `engine=package`; **zero Engine Core native compilers were selected**. The previously verified Core binaries were reused unchanged.

The matching isolated Q2REPRO-only ARM64 Core was separately built and published in [Core build #78](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-52737561639). This is not a native rebuild of the other engines.

The 0.5.126 APK and Q2REPRO Core are now available for target-device validation. CI/package success does not prove that the user's crouch and circular weapon-wheel interactions are correct on-device; those two checks remain open.
## 0.5.126 APK and Q2REPRO Core publication — CI validation passed

- OAgin APK: [stable release v0.5.126](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.126), versionCode 134.
- APK size: 211,864,389 bytes.
- APK SHA-256: `8cc780908101aee8f53701cdefec48560368911135512724d9166802af696e62`.
- Package workflow [#1411](https://github.com/Lacee5210/OAgin/actions/runs/52740187859): success.
- Clean-source test suite: 665 passed, 2 skipped.
- Quake 4 host unit tests: passed.
- All 13 previously verified ARM64 Core artefacts were restored; full fourteen-runtime manifest and native SHA-256 inventory passed.
- APK ZIP alignment and native 16 KB page compatibility checks passed.
- No Engine Core native build was selected by the package-only workflow.

The separate Q2REPRO ARM64 Core correction is published in [Core Release #78](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-q2repro-52737561639), archive SHA-256 `81f407ee6be3394830f2d4c47b4ae8956bd1bad6720bc9c97b937b6758e82468`.

## Device acceptance remains pending

CI validates source, Java host, package contents, native inventory, SHA-256 and 16 KB alignment. It does not simulate the target device's gameplay. After installing both the OAgin 0.5.126 APK and Q2REPRO Core #78, verify:
- Hold CROUCH: player crouches; release: player stands.
- Hold WHEEL: circular inventory appears; pointer movement highlights a weapon; release commits the selection.
- No magenta/black checkerboard appears behind the wheel, and weapon icons/ammo remain readable.
- Movement, aim, fire, jump and menu interaction remain correct.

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
