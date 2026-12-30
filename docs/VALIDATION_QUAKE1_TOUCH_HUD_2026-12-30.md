# Quake 1 gameplay touch HUD — device acceptance

Date: 2026-12-30  
Application: OAgin 0.5.123-debug  
Engine: FTEQW / classic Quake 1  
Fix scope: APK-owned Java/Android host; no native Engine Core rebuild

## User-confirmed result

The user confirmed that Quake 1 now displays the on-screen controls and that touch control works correctly during gameplay. This closes the physical-device acceptance item recorded as pending in the OAgin 0.5.123 release notes and build status.

The earlier landscape orientation and menu cursor behavior were already reported as working and remain part of the accepted context. No regression was reported with this confirmation.

## Implementation context

OAgin 0.5.123 replaces the FTEQW Activity's `getWindow().takeSurface(this)` path with a dedicated `NativeContentView extends SurfaceView`. The native FTEQW renderer uses the SurfaceView holder, preserving the RGB_565 format and native surface lifecycle. The Activity window remains available for normal Android View composition, allowing the OAgin FrameLayout-based touch HUD to be drawn above the game surface.

The HUD is explicitly made visible and brought to the front. Its menu/gameplay visibility continues to follow FTEQW's native `wantrelative()` state rather than being forced on in menus. The upstream-import hardener and regression checks were also updated to preserve the SurfaceView-based host and reject the old window-surface ownership path.

## Evidence and limits

- Acceptance source: user's explicit confirmation on 2026-12-30.
- Supplied screenshot: OAgin 0.5.123-debug Core Store, showing the installed ARM64 Core entries.
- The supplied screenshot is not an in-game HUD capture. The visible-control and working-touch result is therefore recorded as user-confirmed, not independently inferred from the image.
- This record does not claim individual movement/look/action button test results, a fresh `oagin.log` inspection, or an additional cold-launch/regression matrix.

## Native build impact

This is an APK-owned Java/Android host correction. FTEQW Core #52620509461 and all other verified Engine Cores are reused unchanged. No native engine rebuild is required for this documentation/acceptance update.

## Related records

- `RELEASE_NOTES_0.5.123.md`
- `docs/TOUCH_INPUT_ANDROID.md`
- `BUILD_STATUS.md`
