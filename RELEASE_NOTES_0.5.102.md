# OAgin 0.5.102 — Quake 4 Core/APK native hash alignment

## Quake 4 / openQ4

- Aligns the APK-extracted Quake 4 ARM64 native libraries with the SHA-256 inventory in the independently installed Quake 4 Core.
- Resolves the runtime-readiness blocker reported as `Quake 4 library SHA-256 mismatch: libSDL3.so` after Core build #281 was installed on OAgin 0.5.101-debug.
- The cause was a version split: Core build #281 was successfully built and published, but its combined APK packaging job was skipped. The artifact manifest still pointed to the earlier Quake 4 build, so the existing APK retained a different SDL3 library from the one attested by the new Core manifest.
- The package-only handoff now restores Quake 4 from successful isolated build #281 (run ID `51810279726`) and reuses the other verified engine releases. No Quake 4 native compilation and no unrelated engine build are selected.
- Keep the installed Quake 4 Core build #281. The updated APK is intended to make its seven-library hash inventory and the APK `nativeLibraryDir` agree; physical-device confirmation is still required.

## Build and compatibility

- App version: 0.5.102 / versionCode 110.
- Packaging-only correction; native engine artifacts are reused from their existing successful isolated builds.
- A successful CI package and APK hash verification establish package consistency, not a successful physical-device game launch.
- After installing the new APK, repeat the Quake 4 runtime preflight and launch test on the HONOR CRT-NX1. Record the runtime status and actual SDL surface geometry before marking device acceptance complete.
