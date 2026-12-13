# OAgin 0.5.44 — Public shared game-folder validation

Date: 2026-12-13

## Scope

- Create `/storage/emulated/0/OAgin` and the game folder tree after explicit Android all-files access approval.
- Automatically scan `OAgin/Games` while preserving the previous SAF tree and manually selected file workflows.
- Retain Jedi title-parent folder names and Quake/Quake II mission-pack contexts.
- Write app-side diagnostic events to `OAgin/Logs/oagin.log`; use private fallback storage until permission is granted.
- Keep existing per-profile app-private staging and all engine launch adapters unchanged.

## Automated coverage added

- Java unit tests for initial directory creation, full game-folder layout, log-file creation and idempotent reruns.
- Preservation of an existing user-edited README and user game file.
- Rejection of an unavailable shared-storage root.
- Python source-contract tests for manifest permission, special-access flow, public directory scanning, file-URI handling, symlink/path boundaries, file logging and app version increment.
- Library UI status now distinguishes the automatically available OAgin/Games folder from a separately selected SAF tree and does not prompt users to select a second folder when automatic public scanning is active.

## CI status — complete

- Final source commit: [`7779e31544474cd752a8c1cba2259d37315f03d0`](https://github.com/Lacee5210/OAgin/commit/7779e31544474cd752a8c1cba2259d37315f03d0).
- Python regression workflow [49117374302](https://github.com/Lacee5210/OAgin/actions/runs/49117374302): **304 tests passed, 2 skipped**; shell syntax checks passed.
- Android package workflow [49117374180](https://github.com/Lacee5210/OAgin/actions/runs/49117374180): **success**.
- The per-engine artifact selector confirmed the exact successful `Build <engine> (ARM64)` job for each of the ten restored engines. Xash3D's previously verified ARM64 payload was also restored and checked. No native engine compilation was run for this app-only update.
- Final runtime matrix: **11/11 verified**, **48 ARM64 native libraries** packaged. All declared native inventories and SHA-256 hashes, AArch64 ELF headers, SONAME/DT_NEEDED closures, GNU_RELRO and 16 KB `PT_LOAD` alignments passed.
- Gradle `:app:testDebugUnitTest` and `:app:assembleDebug` passed. APK native inventory and 16 KB ZIP alignment checks passed. The APK contains the intended Jedi Outcast SP and Jedi Academy SP/MP runtime assets/classes and no bundled commercial Jedi game data.
- GitHub Release: [OAgin 0.5.44](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.44).
- APK: [`OAgin-v0.5.44-Android-ARM64-debug.apk`](https://github.com/Lacee5210/OAgin/releases/download/v0.5.44/OAgin-v0.5.44-Android-ARM64-debug.apk).
- Size: **483,614,609 bytes**.
- SHA-256: `bd919bf3c2a63637e69be016bac7ba8a9d9a791e7f69af17aa51f88c81f9467d`.
- Checksum: [`OAgin-v0.5.44-Android-ARM64-debug.apk.sha256`](https://github.com/Lacee5210/OAgin/releases/download/v0.5.44/OAgin-v0.5.44-Android-ARM64-debug.apk.sha256).

## Physical-device validation checklist — still pending

- Install the resulting APK on Android 15/16.
- On first launch, confirm the one-time explanation opens Android's app-specific all-files access setting.
- Grant access and return to OAgin. Confirm `/storage/emulated/0/OAgin/`, `Games/`, `Logs/`, all title folders and `README.txt` appear in the system file manager.
- Confirm `Logs/oagin.log` has `APP_START`, `SHARED_STORAGE_INITIALIZED` and `LIBRARY_SCAN_*` records.
- Place user-owned sample game-data files into several folders and run SCAN LIBRARY. Confirm the correct title signatures appear, particularly both Jedi parent-folder variants and the Quake/Quake II rogue context.
- Confirm the game files are still copied into app-private profile staging before an engine hand-off.
- Deny or revoke all-files access and confirm the SAF picker still imports a selected game folder.
- Confirm Android 10 uses the SAF path without attempting the all-files settings flow.
- Force-stop/reopen OAgin and confirm existing files are not overwritten and the directory structure is reused.

## Native and log limitations

- No native engine source, binary, runtime hash manifest or previously successful per-engine build artifact was rebuilt or changed by this patch.
- CI verifies APK assembly and native payload integrity; physical gameplay still requires a device test.
- The OAgin file logger records Java/application-side diagnostics. For native process crashes and SDL/C/C++ output, collect Android logcat separately.
