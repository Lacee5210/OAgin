# OAgin 0.5.22 — validation report

## Result summary

| Check | Result | Interpretation |
|---|---|---|
| Full Python regression suite | 132/132 passed | Existing engine and new integration tests pass |
| dhewm3 JVM launch-plan harness | 13/13 passed | Actual production launch-plan Java code compiled and exercised |
| Host CMake Release | Configure passed; full compile not completed | The compile progressed through SDL/OpenAL but hit the execution time limit without a compiler diagnostic; no completed executable is claimed |
| Android native verifier synthetic fixture | Passed | Temporary AArch64 test libraries validate verifier logic only |
| Global SDL/JNI namespace audit | Passed | All ten runtime namespaces unique |
| Native basename collision audit | Passed | Only hash-identical `libc++_shared.so` sharing is allowed |
| Android SDK/NDK build | Not run | SDK/NDK not installed in this workspace |
| APK/device smoke test | Not run | No Android native libraries or device/adb available |

## Regression commands

```bash
python3 -m unittest discover -s tests -v
python3 scripts/verify_arm64_runtime_matrix.py
python3 scripts/prepare_dhewm3_source.py --work-dir /tmp/oagin-dhewm3-verify --verify-only
```

The project suite reports **132 tests passed**. The launch-plan harness compiles the actual `Dhewm3LaunchPlan.java` with its app DTO and runs 13 positive/negative fixtures: valid DOOM 3 and RoE profiles, missing packages, malformed PK4 files, unsafe/traversal entry paths, duplicate/case-colliding names, symlink escapes, out-of-profile roots, unsupported game/engine IDs and blocked mods.

A synthetic AArch64 test fixture exercises the native verifier's 4-library inventory and `SDL_main`/SONAME/dependency/16 KB checks. Those test objects are generated in a temporary directory and are never copied into `dhewm3-runtime/src/main/jniLibs/` or the release package.

## Source and syntax checks

- Upstream dhewm3 1.5.5, SDL 2.32.10 and OpenAL Soft 1.25.2 archives match their pinned SHA-256 hashes.
- Source preparation verifies safe archive paths and SDL Java/JNI package relocation.
- The Android no-network stub passes host C++ syntax validation.
- OAgin shell build scripts pass `bash -n`; OAgin Python scripts/tests/tools pass `compileall`.
- The Android build script exits before CMake when SDK Platform 36 is absent and does not stage placeholder `.so` files or set native-success markers.
- The runtime matrix reports **1/10** Android-native engines verified: OpenJK only. dhewm3 remains fail-closed.

## Host build boundary

The host Release CMake configuration succeeded for x86-64 Linux with CURL disabled. A full build attempt progressed into SDL/OpenAL compilation but the available execution window expired before the dhewm3 target completed; no compiler diagnostic was observed, but this is not counted as a successful full host build. It does not prove Android NDK compilation, AArch64 ABI, Android linker compatibility, 16 KB load-segment layout, device audio/graphics or Android lifecycle behavior.

## Android work not completed

No Android SDK Platform 36, NDK `28.2.13676358`, Android `llvm-readelf` or `adb` is available in this workspace. Accordingly, no Android ARM64 `libD3SL.so`, `libdhewm3.so`, `libdhewm3roe.so` or NDK `libc++_shared.so` was produced/staged; no combined OAgin APK or physical-device test is claimed. The runtime manifest remains false/empty for all native-build and package-verification fields, and the adapter blocks launch.
