# OAgin 0.5.64 — DOOM 3 BFG native SIGABRT backtrace diagnostics

## DOOM 3 BFG Edition

- The 0.5.63 device log records the isolated BFG process exit as `SIGNALED` with status 6 (SIGABRT); Android did not provide a retained native tombstone in that run.
- Enable the pinned Q3E native signal/backtrace handler using `SIGNAL_HANDLER_BT=2`.
- Correct the Java backtrace callback's parameter labels to report signal number, PID, TID, unwind-solution mask and native frame strings accurately.
- Keep BFG marked device-unverified. This change captures evidence for the next diagnosis; it does not claim that the startup crash is fixed or that gameplay works.

## Other engines and native build policy

- Reuse the user-confirmed working GZDoom artifact from build 49753493713.
- Reuse immutable DOOM 3 BFG #130, Quake 4 #120 and all other independently verified engine artifacts.
- No native engine source, native library, NDK configuration or per-engine build ID is changed. No engine is selected for recompilation.

## Package and validation boundary

- App version: versionCode 72 / versionName 0.5.64.
- Package-only diagnostic update. The package workflow restores the existing engine releases, verifies their hashes/ELF inventory and assembles the APK without invoking native engine builders.
- Physical-device verification is still required. A useful next log must contain `BFG_NATIVE_BACKTRACE` and native frames if Q3E catches the SIGABRT.

## Regression-suite follow-up

- Updated two legacy Python test expectations that still pinned versionCode 71 / versionName 0.5.63. They now validate the 0.5.64 / versionCode 72 package; no runtime engine code or native binary was changed by this test-only correction.
