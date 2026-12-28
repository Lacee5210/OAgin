# Quake 4 APK/Core SHA-256 pairing — OAgin 0.5.117

Date: 2026-12-28  
Source: user-provided device screenshot  
Displayed APK: OAgin 0.5.116-debug / versionCode 124  
Latest Quake 4 Core: isolated build #369 / workflow run 52303574005  
Core Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52303574005  
Package target: OAgin 0.5.117 / versionCode 125

## Device evidence

The screenshot shows OAgin 0.5.116-debug and reports:
Quake 4 library SHA-256 mismatch: libquake4.so

It also reports a positive primary game-data signature for Quake 4/q4base/pak001.pk4. The screenshot does not show the installed Engine Core build number, so it cannot independently prove which Core is active. It does establish that the currently installed APK is still 0.5.116.

## Confirmed provenance boundary

OAgin 0.5.116 / versionCode 124 was built to pair its APK-owned Quake 4 native libraries with Core #364 / run 52170104855. Quake 4 Core #369 / run 52303574005 is a newer immutable native build and has a different SHA-256 inventory. When Core #369 is active alongside the 0.5.116 APK, the app correctly rejects the byte-mismatched libquake4.so instead of weakening or bypassing the hash check.

The hash verifier is functioning as designed. This is an APK/Core version-pairing issue, not evidence that the game-data scanner failed or that libquake4.so failed to compile.

## Verified Core #369

The isolated Quake 4 workflow #369 completed successfully. It passed the v5 Android Activity-owned SDL3 strict-window regression, built all 1,295 Ninja targets, and verified the exact seven-library ARM64 set, ELF64/AArch64, SONAMEs, dependency closure, SDL_main and 16 KB PT_LOAD alignment.

Published Core Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52303574005  
Archive: OAgin-ARM64-quake4-52303574005.tar.gz  
Archive size: 769,045,799 bytes  
Archive SHA-256: 64750a037eaaa58bb39bcf72c285f5464907f11f1416fdd6f21e7f72bbce95e8

No other engine was rebuilt.

## Package-only correction

The repository is advanced to:
- Quake 4 Core run 52303574005 (#369).
- OAgin 0.5.117 / versionCode 125.
- .oagin-build-engine-matrix set to engine=package.

The package workflow must restore all thirteen already verified Engine Core Releases, use the exact seven Quake 4 libraries and matching manifest from #369, pass the clean-source/JVM/native provenance/16 KB APK checks, and publish the versioned APK. No native engine compiler is selected. The other twelve Core run IDs remain unchanged.

## Acceptance boundary

CI build and native Core publication: passed. APK/Core hash synchronization: pending package workflow. Physical-device verification of the new APK/Core pair: pending.

After installing 0.5.117, Runtime Info must confirm all seven native hashes before testing game launch. The screenshot only proves that pak001.pk4 was found as a primary signature; it does not prove that the complete retail pak001.pk4 through pak022.pk4 set is present. The required pak001.pk4 through pak022.pk4 set must still be validated separately. Do not retry graphics-profile changes until the matching APK/Core pair reports ready.
