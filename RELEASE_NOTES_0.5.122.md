# OAgin 0.5.122

## Quake 1 gameplay touch HUD lifecycle fix

- The 0.5.121 device screenshot confirms correct landscape orientation and working menu cursor taps, but the shared gameplay touch HUD is absent after loading the 3D world.
- Root cause: `onResume()` can run before the deferred landscape Surface exists. The initial `touchModeSync` exits while `nativeStarted` is false and does not reschedule. Later native startup from `surfaceChanged()` did not restart the 150 ms gameplay-state poll.
- The FTEQW Activity now starts the poll after native startup succeeds and the Surface attaches, and restarts it on Activity resume.
- New diagnostics: `FTEQW_TOUCH_HUD_SYNC_STARTED` and `FTEQW_TOUCH_HUD_MODE`.
- Menu/gameplay visibility remains driven by FTEQW's native `wantrelative()` state; controls are not forced visible in menus.
- This is a Java Activity/package-only change. FTEQW Core #52620509461 and every other verified Engine Core are reused unchanged.
- App version target: **0.5.122** / versionCode **130**.

## Verification and device acceptance

The source regression suite must verify that the poll restarts after the deferred native-start path as well as on Activity resume. The package-only APK build must re-attest all fourteen runtime manifests, per-library SHA-256 inventories, ELF dependency closure and 16 KB alignment. On the target phone, confirm the virtual movement stick, camera-look surface and action controls appear in the 3D game, send movement/look/fire/jump/use input, and that menu cursor clicks still work. Device acceptance remains pending until a new screenshot and `oagin.log` are checked.
