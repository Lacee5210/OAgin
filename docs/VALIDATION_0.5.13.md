# OAgin 0.5.13 — final pre-build audit record

Date: 2026-11-20

## Scope

This audit was performed against the latest OAgin source tree and its embedded OpenJK Android patch. It covers the Jedi Outcast and Jedi Academy single-player build variants, CMake target generation, SDL2 Java/JNI package relocation contract, GL4ES configuration, native module loading, touch input, Gradle/CI toolchain consistency, runtime readiness gates, release metadata and the existing engine regression suite.

## Findings and fixes in this release

- **Fixed — stale application version in the UI.** The main launcher header and Settings/About information previously showed 0.5.8 even though Gradle had advanced. Both now show 0.5.13, matching `versionName`; `versionCode` advanced to 21.
- **Fixed — CI did not install the pinned native toolchain.** The Android workflow previously installed only SDK Platform 36 and Build-Tools 36.0.0. It now also installs NDK 28.2.13676358 and SDK CMake 3.22.1, exports the exact SDK/NDK paths and runs the verified OpenJK native build/ELF/provenance/APK pipeline after JVM unit tests.
- **Fixed — current build status documentation was stale.** `BUILD_STATUS.md`, the README release header and the OpenJK integration status now distinguish source-level integration from an actual built/playable Android runtime.

The earlier 0.5.12 fixes remain present: primary mouse release state, cancellation and pause-time input release, per-pointer key ownership, single-owner virtual stick, native-host session protection, `.pk3` rejection order, Android SONAME fallback for renderer and SP game modules, GL4ES GBM/KMSDRM disablement, pinned GL4ES/SDL/NDK toolchain and ZIP archive source identity.

## Passed checks

- Full project Python regression suite: **51 tests passed** (`python3 -m unittest discover -s tests -v`), covering OpenJK and Xash3D paths, patcher idempotence, native fail-closed gates, source identity, touch control regression checks, CI toolchain declaration and application-version consistency.
- Python syntax compilation: **passed** (`python3 -m compileall -q scripts tools tests`).
- Shell syntax validation: **passed** (`bash -n` for every top-level `scripts/*.sh`).
- Android XML validation: **7 XML files parsed successfully**.
- OpenJK Java host/touch source syntax: **passed** with `javac -Xlint:all -Werror` against temporary minimal Android/SDL API stubs. This checks Java language/type consistency against the stubbed method signatures; it is not a substitute for compilation against the actual SDL2 Android project and Android SDK.
- OpenJK CMake configure/generate gate: **passed**. It generated target/link metadata for `openjk_sp`, `openjo_sp`, `jagame`, `jospgame`, `rdsp-vanilla` and `rdjosp-vanilla`; each target link file contains the 16 KB page-size flag and places output under `oagin-native-libs`. It verified the pinned archive identity in the generated version header and confirmed the simulated GL4ES branch does not enter the GBM/KMSDRM path when `GBM=OFF`.
- The uploaded OpenJK source archive SHA-256 matches the runtime provenance manifest: `f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295`.
- Readiness check correctly reports **`readyForAndroidNativeBuild=false` and `playable=false`** in this environment; native success flags remain false.
- ZIP integrity check: **passed** on the delivered release archive after packaging.

## Blocked / not performed

- Android SDK Platform 36, Build-Tools 36.0.0, NDK 28.2.13676358, SDK CMake 3.22.1 and `adb` are not installed in this execution environment.
- `./gradlew help --no-daemon` was attempted. The wrapper could not download Gradle 9.6.0 because DNS resolution for `services.gradle.org` failed (`curl: (6) Could not resolve host`). Gradle DSL evaluation, AGP task graph and Android module compilation therefore remain unverified here.
- SDL2 2.32.10 and GL4ES v1.1.6 source trees are bootstrapped from checksum-/commit-pinned sources during the build; they are not included in this ZIP. Their real Android CMake sources have therefore not been compiled or linked here.
- The OpenJK CMake gate uses stub SDL2/GL4ES targets. It verifies CMake configuration, target names and linker metadata only; it does **not** compile the real C/C++ source.
- No ARM64 `.so`, APK, Android installation or gameplay test was performed. Renderer output, audio, save/load, touchscreen/gamepad behavior and Activity suspend/resume still require on-device validation.

## Release state

**Source-audited; native build pending; not playable.** The corrections in this audit are complete, and the build package remains intentionally fail-closed. Jedi Outcast and Jedi Academy must each pass a real ARM64 build, ELF/dependency/16 KB verification, final APK verification and device smoke test before the runtime may be marked playable. Commercial game data is not bundled.
