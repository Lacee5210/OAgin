# OAgin 0.5.87 — FTEQW post-config manifest execution

Date: 2026-12-21  
Android package target: versionName 0.5.87, versionCode 95  
Native target: FTEQW ARM64 / arm64-v8a  
Pinned Android NDK: 28.2.13676358

## Root cause and source correction

FTEQW's Android manifest parser stores plus-prefixed directives in ftemanifest_t::defaultoverrides. The previous Android startup route called CL_ExecInitialConfigs() to process the game's initial configuration files but did not subsequently execute defaultoverrides. Consequently the 0.5.86 launch manifest's +set gl_screenangle 0 and +set sys_orientation landscape directives were not guaranteed to reach the running renderer after saved Quake configuration values.

The native source patch:
- strips exactly one leading plus from the command token when storing a post-config manifest directive;
- queues and executes defaultoverrides after CL_ExecInitialConfigs() completes;
- logs the effective gl_screenangle and sys_orientation values.

This change requires rebuilding FTEQW. It does not require rebuilding any other engine.

## First isolated build attempt

Workflow: [#50751350018](https://github.com/Lacee5210/OAgin/actions/runs/50751350018)  
Build job: [156609054914](https://github.com/Lacee5210/OAgin/actions/runs/50751350018/job/156609054914)

Checkout, LFS materialization and host/toolchain preparation passed. The Python gate ran 536 tests, with 5 failures and 2 skipped. The failures were:
- two FTEQW patcher tests used incomplete synthetic source trees and were not updated for the newly patched engine/common/fs.c file;
- test_oagin_terminal_theme.py expected versionCode 94 / 0.5.86;
- test_public_oagin_storage.py expected 0.5.86;
- test_quake4_integration.py expected versionCode 94 / 0.5.86.

The failure happened before NDK installation and before native compilation. No new FTEQW library or Core archive was built or published.

## Regression corrections committed

- tests/test_fteqw_android_source_patch.py now creates the minimum supported CMake, Android GL and common filesystem source files; it tests the parser marker normalization and checks that defaultoverrides execute after CL_ExecInitialConfigs().
- tests/test_oagin_terminal_theme.py, tests/test_public_oagin_storage.py and tests/test_quake4_integration.py now track OAgin 0.5.87 / versionCode 95.
- The fail-closed unknown-upstream-layout test still requires an anchor-not-found error rather than accepting an unrecognized source tree.

## Required acceptance gates

1. Full Python regression suite passes.
2. Only FTEQW ARM64 is compiled using the pinned NDK.
3. The resulting libftedroid.so passes ELF64/AArch64, Android dependency and 16 KB PT_LOAD alignment checks.
4. The FTEQW Core package contains matching source/support-asset provenance and exact native-library SHA-256.
5. The combined APK restores all already verified engine artifacts, passes the complete native matrix and APK/16 KB checks, and is published as OAgin 0.5.87.
6. On the target Android device, launch classic Quake and the separate quake1-enhanced profile. The native log must include the effective settings marker:
   OAgin FTE post-config overrides: gl_screenangle=0 sys_orientation=landscape

The game menu, HUD and in-game view must all be upright in landscape. CI success alone does not confirm the physical-device rendering result.


## 2026-12-21 — corrected FTEQW native build passed

The corrected isolated workflow [#50754540083](https://github.com/Lacee5210/OAgin/actions/runs/50754540083) completed successfully:
- Full clean-source Python regression suite: 536 passed, 2 skipped.
- Only fteqw was selected and compiled; the native link completed for libftedroid.so.
- ELF verifier: ELF64 AArch64, 16 KB PT_LOAD alignment, Android dependency closure passed.
- FTEQW source/support-asset provenance and exact native-library SHA-256 verification passed.
- Published Core: [oagin-engine-fteqw-50754540083](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-fteqw-50754540083). Archive size: 8,740,081 bytes; matching SHA-256 sidecar uploaded.
- The package artifact manifest now points fteqw at run 50754540083, and the build marker selects engine=package. APK assembly, complete twelve-engine restore/provenance verification and OAgin 0.5.87 publication remain pending.

**Physical-device acceptance is still pending.** After installing the new APK and FTEQW Core, launch classic Quake and the separate quake1-enhanced profile. Confirm the native log marker OAgin FTE post-config overrides: gl_screenangle=0 sys_orientation=landscape and verify that the title/menu, HUD and in-game view are all upright in landscape. The Core's native smoke-test marker remains unset.
