# OAgin 0.5.24

## Android ARM64 builder tooling

- Added a Linux bootstrap script that imports the uploaded Android SDK archives into a standard SDK directory and installs the engine-pinned NDK and SDK packages through `sdkmanager`.
- Added strict Android builder environment verification for JDK 21, API 35/36, Build-Tools 36.0.0, SDK CMake 3.22.1, host CMake 3.31+, NDK r27c and NDK r28c.
- Added a full-build wrapper that checks the required Git checkouts and commit pins before starting the fail-closed eleven-runtime ARM64 pipeline.
- Documented the source and toolchain prerequisites, including why NDK r30 cannot be substituted for the two revisions pinned by the existing native build scripts.

## Validation boundary

- Full regression suite after the builder tooling change: **147/147 tests passed**.
- New builder bootstrap/preflight tests and shell syntax checks passed.
- Native Android builds and APK packaging were not run in this workspace because SDK Platform 35, SDK CMake 3.22.1 and the pinned NDK packages are not present, and Google's package host is unreachable from this environment.
- OpenJK remains the only runtime with an already verified ARM64 native library inventory (1/11). No additional engine is marked playable.
