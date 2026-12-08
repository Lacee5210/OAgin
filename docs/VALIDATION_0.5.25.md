# OAgin 0.5.25 validation report

## Checks run

- Python regression suite: **150 passed, 22 subtests passed**.
- Android API 36 Java compile: passed for the checked-in FTEQW Activity (only upstream deprecation/system-module-path warnings).
- Android manifest XML parse: **16/16 passed**.
- Bash syntax: all top-level project `scripts/*.sh` files passed.
- Python bytecode compilation: `tools/` and `tests/` passed.

- Python regression suite, including the new FTEQW lifecycle and builder-preflight tests.
- FTEQW hardened Activity compiled with `javac` against the installed Android API 36 `android.jar`.
- FTEQW patcher applied twice to an untouched upstream Activity copy to verify idempotence.
- Static checks verified no `System.exit()` remains in the FTEQW Activity, and that pause/resume/destroy, surface detach, native shutdown and private runtime path validation are present.
- Manifest checks verified that FTEQW and Serious Sam run in their own Android processes.
- Bash syntax checks for the SDK bootstrap, environment verifier, top-level builder and all-engine builder.
- Existing runtime matrix and native library collision verification.

## Results and limitations

The source-level lifecycle changes and test suite pass: **150 tests plus 22 subtests**. The Android Java class compiles against the installed API 36 platform JAR. These checks do not prove JNI ABI correctness, native compilation, Android package assembly or device playability.

The workspace lacks Android SDK Platform 35, SDK CMake 3.22.1, NDK r27c `27.2.12479018`, NDK r28c `28.2.13676358`, and NDK r29 `29.0.14206865`. The Google SDK host cannot be resolved from this execution environment. Xash3D also requires a full recursive Git checkout; the GZDoom Android port and GL4ES require pinned full Git checkouts. The Gradle wrapper cannot download its declared Gradle distribution in offline mode.

The strict environment preflight reports five missing items (SDK Platform 35, SDK CMake 3.22.1, NDK r27c, NDK r28c and NDK r29). The verified ARM64 matrix remains **1/11**. OpenJK is the only runtime with a verified ARM64 shared-library bundle. The other ten remain source-integrated or build-prepared to differing degrees, but their Android ARM64 runtime binaries have not been produced and therefore they are not declared complete. No combined APK or physical-device result is claimed.
