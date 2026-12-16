# OAgin 0.5.65 — DOOM 3 BFG post-exit native output recovery

## DOOM 3 BFG Edition

- The 0.5.64 HONOR CRT-NX1 / Android 15 log confirms Q3E is started with signalHandler=2, but the isolated process still exits with SIGABRT and no Java backtrace/tombstone appears in the shared log.
- The main-process exit reporter now recovers bounded final stdout.txt and stderr.txt output from the latest safe private BFG session after Android reports the process exit.
- Reject symlink/out-of-root paths, correlate staged output modification time with the OS exit timestamp, and limit recovery to 96 KiB / 120 lines per stream with bounded line size.
- Keep BFG device-unverified. The change improves crash evidence; it does not claim to fix SIGABRT or establish gameplay.

## Other engines and native build policy

- Reuse the user-confirmed working GZDoom artifact from build 49753493713.
- Reuse immutable DOOM 3 BFG #130, Quake 4 #120 and all other independently verified engine artifacts.
- No native engine source, native library, NDK configuration or per-engine build ID is changed. No engine is selected for recompilation.

## Package and validation boundary

- App version: versionCode 73 / versionName 0.5.65.
- Package-only Java/app diagnostics. The package workflow restores the existing runtime Releases; it must not invoke native engine builders.
- The next on-device log should contain BFG_POST_EXIT_NATIVE_STDOUT and/or BFG_POST_EXIT_NATIVE_STDERR for the failed process.
