# OAgin 0.5.123

## Quake 1 visible gameplay touch HUD

- The OAgin 0.5.122 device trace showed that FTEQW's gameplay-state poll worked (FTEQW_TOUCH_HUD_MODE gameplay=true) while the virtual controls remained invisible.
- Root cause: getWindow().takeSurface(this) transferred the Activity window Surface to FTEQW. Android stops drawing the normal View hierarchy into that Surface, so the FrameLayout-based OAgin HUD was not composited over the native game image.
- NativeContentView now extends SurfaceView. The Activity registers its SurfaceHolder.Callback2 on the SurfaceView holder, preserves RGB_565 format and native surface lifecycle, and leaves the normal Activity window available for HUD composition.
- The OAgin HUD is explicitly visible, is brought to the front, and remains driven by FTEQW's native wantrelative() gameplay/menu state.
- New diagnostics: FTEQW_RENDER_SURFACE_HOST, FTEQW_TOUCH_HUD_LAYOUT and FTEQW_TOUCH_HUD_DRAWN.
- tools/harden_fteqw_activity.py now emits a SurfaceView-based host on future upstream imports. Regressions reject the old Window.takeSurface() route and verify overlay ordering.
- This is a Java/Android host-only change. FTEQW Core #52620509461, Quake 4 Core #52516427322 and all other verified Engine Cores are reused unchanged.
- App version target: **0.5.123** / versionCode **131**.

## Verification and device acceptance

The package-only source gate must pass, the complete fourteen-runtime ARM64 matrix and all native SHA-256 inventories must remain valid, and the APK must pass ELF plus APK ZIP 16 KB alignment. The package workflow must rebuild zero native Engine Cores. On the target phone, confirm that the movement stick, look surface and action controls are visibly drawn and usable in Quake 1 gameplay, and that menu cursor taps still work. Check oagin.log for non-zero FTEQW_TOUCH_HUD_LAYOUT bounds and FTEQW_TOUCH_HUD_DRAWN. Device acceptance remains pending until this new APK is installed and retested.


## 2026-12-30 — Quake 1 gameplay touch HUD device acceptance

The user confirmed that Quake 1 now displays its on-screen controls and that gameplay touch control works correctly. This supersedes the earlier pending physical-device acceptance statement for the 0.5.123 SurfaceView HUD-layering fix.

The confirmed result is limited to visible, working gameplay touch controls. The 0.5.123 implementation remains an APK-owned Java/Android host change: FTEQW renders into a dedicated SurfaceView and the OAgin View-based HUD is composited above it. The native FTEQW Core and all other Engine Cores remain unchanged. The supplied screenshot shows the 0.5.123-debug Core Store; it is not represented as an in-game HUD screenshot, and no unprovided log markers or per-button test results are asserted.
