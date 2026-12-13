# OAgin 0.5.45 — GZDoom SDL Activity launch validation

Date: 2026-12-13

## Evidence reviewed

- User screenshots show a runtime class-resolution error for `org.libsdl.app2012.SDLActivity`.
- Uploaded `oagin.log`: shared library scan completed with 129 files, 46 directories and 7 detected game profiles; the log records successful file staging and activity hand-offs. It records a GZDoom request (`doom1` / `gzdoom`) immediately before the reported SDL error context.
- The separate Jedi Outcast Multiplayer detail screen is not the same failure: it accurately identifies that title as catalogue-only because the current Android OpenJK client does not bundle a JK2 multiplayer engine. The `jka-mp` profile in the log is Jedi Academy Multiplayer, a distinct target.

## Root cause

The upstream GZDoom `com.msa.freedoom.Game` Activity inherits from `org.libsdl.app2012.SDLActivity`. OAgin imports and relocates that package to `com.oagin.gzdoom.sdl2012.SDLActivity`. The previous combined APK verifier checked for the presence of the expected classes but not the DEX `superclass_idx` connecting `Game` to the relocated Activity, so a stale upstream superclass could pass APK verification.

## Fixes and automated tests

- Import-time source check verifies the relocated Game import, direct Activity inheritance and absence of old `org.libsdl.app2012` references.
- Runtime readiness checks the Game Activity's direct superclass before launch.
- APK verifier parses the DEX `class_defs` table and checks the direct class hierarchy and old package references.
- Synthetic DEX tests cover both the accepted relocated hierarchy and rejection of the stale upstream superclass.
- Updated consumer rules preserve the relocated SDL JNI and Activity classes.
- Added `GZDOOM_ACTIVITY_PREFLIGHT` to the per-launch file log.
- App version: `0.5.45`, versionCode `53`.

## Build and verification status

Pending. The final package must restore previous verified engine artifacts, not rebuild native engines. It must pass all Python regressions, Gradle tests/assembly, the combined DEX/native inventory verifier, 16 KB APK alignment and publication checksum validation before a 0.5.45 APK is declared ready.

## Device validation still required

- Install OAgin 0.5.45 on the HONOR CRT-NX1 / Android 15 device.
- Launch a supported GZDoom profile and confirm the SDL class-resolution dialog no longer appears.
- Confirm `oagin.log` includes `GZDOOM_ACTIVITY_PREFLIGHT` immediately before the GZDoom launch.
- Confirm pause/resume, landscape surface rendering, audio and touch controls.
- Confirm Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP separately. Do not select Jedi Outcast MP as a playable target; it remains catalogue-only until a JK2 multiplayer runtime is integrated.

CI can prove the compiled DEX class hierarchy and packaged native integrity, but it cannot prove gameplay on the physical phone.
