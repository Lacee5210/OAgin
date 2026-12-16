# OAgin 0.5.66 — DOOM 3 BFG startup argument correction

## DOOM 3 BFG Edition

- Corrected the Q3E/RBDoom3BFG command-line contract: the native Android entry point discards `argv[0]`, so OAgin now prefixes a dummy `doom3bfg` token before the first `+set` argument.
- This preserves the explicit `fs_basepath` setting. Without it, BFG checks for `base/` below its CWD (`gameRoot/base/base`) and then falls back to Android's `/sdcard/diii4a/doom3bfg`, where `default.cfg` may be missing.
- Added a regression test for the argv[0] token and ordering of `fs_basepath`, `fs_savepath`, `fs_cdpath` and `fs_game`.

## Other engines and native build policy

- Reuse the user-confirmed working GZDoom artifact from build 49753493713.
- Reuse immutable DOOM 3 BFG #130, Quake 4 #120 and every other independently verified engine artifact.
- No native engine source, native library, NDK configuration or per-engine build ID is changed. The package workflow must not invoke any engine builder.

## Package and validation boundary

- App version: versionCode 74 / versionName 0.5.66.
- Package-only Java/app correction. The APK includes the existing engine releases unchanged.
- The Q3E argument fix is source-verified; physical-device confirmation is still required. BFG remains unverified until the GLES renderer and title/menu are observed on the target device.
