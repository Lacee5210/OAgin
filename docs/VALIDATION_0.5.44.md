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

## CI status

The Python regression workflow for the initial 0.5.44 commit passed. The Android package workflow passed source syntax checks, the Python pre-package regression suite, Android SDK/NDK provisioning and restoration of three engine payloads, then failed during the QuakeSpasm Actions-artifact download with `OSError: [Errno 113] No route to host`. No native compile failed or was started.

The downloader now uses bounded retries for transient network failures and has dedicated regression tests. The self-hosted Python workflow was also changed to use direct Git/Git-LFS checkout plus the runner's cached JDK 21, avoiding external GitHub Action downloads that the runner could not reach. A workflow-resilience test protects that setup. The Android package selector now validates the exact per-engine build job result instead of treating an aggregate workflow failure as an engine failure; multiple engine artifacts from one workflow run share a cached job-status query. The updated commit triggers both the Python regression and Android ARM64 verified-package workflows. The package workflow must reuse the previously successful independently built engine artifacts; it must not start any native engine build.

Do not mark this release build-verified until the updated workflow reports success and the APK verification checks pass.

## Physical-device validation checklist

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

- No native engine source, binary, runtime hash manifest or previously successful per-engine build artifact is changed by this patch.
- CI can verify APK assembly and native payload integrity; physical gameplay still requires a device test.
- The OAgin file logger records Java/application-side diagnostics. For native process crashes and SDL/C/C++ output, collect Android logcat separately.
