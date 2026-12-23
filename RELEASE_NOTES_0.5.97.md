# OAgin 0.5.97

## Highlights

- Align the Quake 4 SDL3 host with openQ4's Android working-directory contract: the isolated process uses the existing APK-owned JNI bridge in `liboagin_core_host.so` to call POSIX `chdir()` into the validated private directory containing `q4base/` before native startup.
- Keep the installed Core's `baseoq4/` overlay on the pinned `OPENQ4_CONTENT_ROOT` / Android `fs_cdpath` path. Retail `q4base`, Core resources, saves and cache remain separate.
- Add isolated Quake 4 process startup diagnostics and capture Android native process-exit records, available tombstone traces and recent openQ4 logs. Reuse the existing APK-owned JNI host for the POSIX working-directory change; no new native library or Engine Core is introduced.

## Upgrade notes

Install OAgin 0.5.97 and keep the already installed Quake 4 Core. The Quake 4 native Core does not need to be rebuilt or re-downloaded.

Physical-device validation remains required: confirm that Quake 4 reaches its menu and a single-player map on the target Android device.
