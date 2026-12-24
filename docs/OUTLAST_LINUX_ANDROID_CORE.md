# Outlast Linux ARM64 Core

## Decision and compatibility boundary

OAgin uses the Linux release of the user's GOG Outlast installation together with the open-source Android port at https://github.com/zwaetschge/outlast-android, pinned to commit 92f2795cac9b265b83dd58441b2623380ec7436d.

The Android port executes the original Linux x86-64 game executable through its Cranelift-based ARM64 Lazy JIT. It does not convert the Windows executable, and it does not require the Windows recompilation. This Core therefore accepts only:

- Binaries/Linux/OLGame.x86_64 — little-endian ELF64, machine EM_X86_64.
- Engine/.
- OLGame/.

A Windows OLGame.exe, a Windows-only game directory, a 32-bit Linux executable, or a partial installation is rejected before launch. The game must come from the user's own GOG Linux installer; the Core build does not download, extract, transform, or redistribute commercial game data.

A Windows GOG installation that contains only Binaries/Win32/OLGame.exe and/or Binaries/Win64/OLGame.exe is a different executable target. OAgin reports this platform mismatch explicitly; renaming the PE executable or copying the Windows Binaries tree does not create the required Linux ELF. The Linux Core remains installed, but launch is blocked until a complete Linux GOG installation is supplied.

## Runtime architecture

- Android target: arm64-v8a, API 29 or newer.
- Native build: Android NDK 27.3.13750724.
- Rust target: aarch64-linux-android, using the matching API-29 NDK linker.
- Engine entry point: liboutlast.so.
- SDL2 2.32.10: fetched from the official libsdl-org/SDL repository at commit 5d249570393f7a37e037abf22cd6012a4cc56a71, then namespaced as libOLSL.so. The Outlast port's source checkout references this SDL tree but does not vendor it; the build fetches this separate pinned dependency and checks the exact upstream version.
- SDL Java namespace: com.oagin.outlast.sdl.
- Outlast Activity/JNI namespace: com.oagin.app.engine.outlast.
- Android process: :outlast.
- The APK's existing Core installer validates the Release archive checksum, runtime manifest, ELF architecture, 16 KB load-segment alignment, library hashes and dependency order. The Activity then loads the verified Core from OAgin's private app storage.

The SDL Java/JNI namespace and SDL ELF SONAME are deliberately unique so Outlast cannot collide with other SDL-based engines in the same OAgin installation. The Android Java host is an app-side integration; native libraries remain an independently downloadable Core.

## Pinned native build dependencies

The pinned Outlast Android-port commit references `third_party/SDL2-2.32.10-src`, but does not vendor that directory in its clean Git checkout. The Outlast-only builder fetches the official `libsdl-org/SDL` source repository at immutable commit `5d249570393f7a37e037abf22cd6012a4cc56a71`, associated with SDL 2.32.10. It validates the exact version fields and the upstream license file before starting the Rust or CMake build. The checkout is stored below the ignored per-engine source cache and is not included in the published native Core.

The cache root is initialized before the SDL source path is derived. The builder checks out only the pinned Outlast and SDL commits, keeps all generated files in the Outlast cache/output directories, and invokes no other engine builder.

## Build one engine only

Run the existing per-engine workflow with engine=outlast, or invoke the selected builder on a configured NDK host:

    bash scripts/build_one_android_arm64.sh outlast

This selection invokes only scripts/build_outlast_android_arm64.sh. It does not invoke another engine builder and does not assemble the combined OAgin APK. The build uses a pinned upstream commit, an isolated Rust/Cargo home, a per-engine build directory, and the Outlast-only NDK selection.

Expected build output:

    outlast-core/
      native-libs/arm64-v8a/libOLSL.so
      native-libs/arm64-v8a/liboutlast.so
      oagin-outlast-runtime.json
      licenses/

The independent Release archive is named OAgin-ARM64-outlast-<run-id>.tar.gz and is published with the existing oagin-engine-outlast-<run-id> tag convention. The archive contains only the native Core, its runtime manifest, and source/license notices. It never contains the GOG executable, game assets, saves, or user configuration.

## GOG installation on the device

Install the Linux version of Outlast from the user's GOG library on a Linux system and copy the installed game directory contents to:

    OAgin/Games/Outlast/
      Binaries/Linux/OLGame.x86_64
      Engine/
      OLGame/

OAgin creates the Games/Outlast folder automatically. When the game directory is accessed through Android's Storage Access Framework, OAgin stages the full directory into the selected profile's private persistent storage on first launch. Repeated launches reuse a complete staged copy. Direct file-backed installations can be launched from their existing folder without an additional copy.

The user's source game files remain in their selected folder. The public Core Release and this repository must never contain the user's GOG files.

## Full game-data validation before launch

The launcher does not use a primary-file signature as proof that the installation is complete. Before the native Activity is opened, `OutlastGameDataInspector` performs a read-only walk of the selected root and requires:

- `Binaries/Linux/OLGame.x86_64` to be a little-endian ELF64 x86-64 executable (EM_X86_64).
- Non-empty `Engine/` and `OLGame/` trees.
- No symbolic links and no canonical path escaping the selected game root.
- At most 50,000 regular files and 8 GiB of total file data.

The Windows PE executable in `Binaries/Win32` or `Binaries/Win64` is reported as a platform mismatch and never satisfies the Linux runtime signature. The inspector does not modify or convert user files.

The application package includes the Outlast Android port MIT notice and SDL2 zlib notice in `app/src/main/assets/licenses/`; the independent native Core archive also retains the corresponding notices.

## OAgin 0.5.75 application integration and validation

The Outlast Android host and launcher integration is included in the stable [OAgin 0.5.75 release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.75).

- App version: `versionCode 83`, `versionName 0.5.75`.
- The APK contains the namespaced SDL2 Java/JNI host, isolated non-exported `:outlast` Activity, Core loader/adapter, game catalogue entry, game-folder provisioning, Linux data inspector and Windows/Linux compatibility feedback.
- The APK also contains the Outlast Android port MIT notice and SDL2 zlib notice under `app/src/main/assets/licenses/`.
- The separately downloadable native Core remains [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977). Its native libraries are installed through the Core Store and are not embedded in the base APK.
- Integration PR [#25](https://github.com/Lacee5210/OAgin/pull/25), mainline regression [50276126146](https://github.com/Lacee5210/OAgin/actions/runs/50276126146) and package-only build [50277143510](https://github.com/Lacee5210/OAgin/actions/runs/50277143510) passed. The package workflow reused existing engine artefacts; it did not rebuild any engine.
- The package workflow ran 463 Python tests and passed Android JVM/Java compilation, the complete thirteen-engine native matrix, library SHA-256/dependency checks and 16 KB alignment verification.
- External mods remain disabled until the Linux port's mod paths are verified. This Core is single-player; multiplayer support is not claimed.

## Current device validation gate

**Not yet verified on a physical Android device.** `androidDeviceSmokeTested` remains false. The automated tests and successful APK publication prove source/build/package integrity, not successful gameplay. Still required on the target device with complete user-owned Linux GOG files: first process startup, title screen, GLES rendering, audio, touchscreen/controller input, pause/resume, save/load and a sustained gameplay session.

The game-data requirements remain strict: `Binaries/Linux/OLGame.x86_64` (little-endian ELF64 x86-64), non-empty `Engine/` and `OLGame/`, no symbolic links or paths escaping the selected root, at most 50,000 regular files and 8 GiB total game data. Windows-only `Binaries/Win32/OLGame.exe` / `Binaries/Win64/OLGame.exe` files are explicitly incompatible and cannot be made compatible by renaming.

## GitHub Linux game-binary availability review — 2026-12-18

The public GitHub search was checked for the exact Linux executable name and expected path (`OLGame.x86_64`, `Binaries/Linux/OLGame.x86_64`), as well as Outlast Linux/GOG repositories, source ports, and the known Android-port forks.

Findings:

- The only directly relevant maintained source project located was [zwaetschge/outlast-android](https://github.com/zwaetschge/outlast-android). Its README explicitly states that the repository and its prebuilt Lazy-JIT APK contain zero copyrighted game files, binaries, shaders or assets, and requires the user's own Linux installation.
- Its published GitHub Releases expose Android APK assets and SHA-256 files only; no `OLGame.x86_64`, Linux GOG installer, or Linux game-data archive is published there.
- The checked Android-port forks/mirrors also did not expose a Linux Outlast executable in their tracked repository trees or Releases.
- Exact GitHub code searches for `OLGame.x86_64` and `Binaries/Linux/OLGame.x86_64` returned source references and Mesa application-profile entries, not the proprietary Linux executable itself.
- Other Outlast-related results were source/mod projects or unrelated repositories, not a verifiable Linux GOG game binary.

**Result: no usable, provenance-verified Linux Outlast game executable was found on GitHub in this review.** No binary was downloaded, imported, or added to the OAgin Core.

The existing Core architecture remains unchanged: the independently published Core contains the ARM64 runtime only; the user supplies their own game data. Even if an unauthorized copy of a commercial game executable appeared in a public repository, OAgin must not mirror it into a public Core release. Use the Linux executable from the user's own legitimate GOG installation and import it into `OAgin/Games/Outlast/Binaries/Linux/OLGame.x86_64`.

## Source and notices

- Android port: https://github.com/zwaetschge/outlast-android, MIT, pinned commit above. The MIT notice is preserved in the Core archive.
- SDL2 2.32.10: official source libsdl-org/SDL at commit 5d249570393f7a37e037abf22cd6012a4cc56a71, zlib license. The exact upstream LICENSE.txt is copied into the Core archive.
- Original Outlast game code and content remain proprietary and are supplied only by the user through the GOG Linux installation.

## Confirmed OAgin Core build from the user-provided source

On 2026-12-18, the supplied repository URL was matched against the source pin and the completed native build:

- User-provided source: https://github.com/zwaetschge/outlast-android
- Current upstream `main` HEAD and the OAgin build pin both resolve to `92f2795cac9b265b83dd58441b2623380ec7436d` (upstream v0.1.3).
- OAgin's isolated per-engine workflow run: [50256201977](https://github.com/Lacee5210/OAgin/actions/runs/50256201977), source branch `feature/outlast-linux-core`, OAgin source commit `6f80041678fde815a2a3ac74b05805916d42a946`.
- The Outlast-only native build job [155008717491](https://github.com/Lacee5210/OAgin/actions/runs/50256201977/job/155008717491) completed successfully. Its log shows the exact upstream checkout at `92f2795...`, links `liboutlast.so`, renames/namespaces SDL as `libOLSL.so`, verifies its unique SONAME and `DT_NEEDED` references, and generates the runtime manifest with exact SHA-256 and 16 KB ELF checks.
- The independent release-publication job [155010400230](https://github.com/Lacee5210/OAgin/actions/runs/50256201977/job/155010400230) verified the 3,413,504-byte archive and SHA-256 sidecar, then uploaded both assets successfully.
- Published OAgin Core: [oagin-engine-outlast-50256201977](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50256201977).
- Archive: `OAgin-ARM64-outlast-50256201977.tar.gz`; checksum sidecar has the same filename plus `.sha256`.

This confirms the Core was already built from the exact source URL and pinned revision supplied by the user. No rebuild was necessary because upstream HEAD has not moved beyond that pin. The native Core contains the ARM64 runtime (including `liboutlast.so` and namespaced SDL `libOLSL.so`), its runtime manifest and license notices; it does not contain `OLGame.x86_64`, game assets or any commercial game data.

**Build boundary:** the native Core build is successful and separately published. Physical-device launch/gameplay is still an independent gate. A complete user-owned Linux GOG installation remains required at runtime; the Windows GOG files do not satisfy the Linux executable requirement.


## Outlast controller overlay — right-stick source detection correction — 2026-12-24

The isolated Outlast Android host previously hid its virtual touch overlay only when a generic motion event reported `SOURCE_JOYSTICK`, and the active-axis detector covered X/Y/Z/RZ but omitted Android's standard right-stick `AXIS_RX`/`AXIS_RY`. Some controllers therefore continued to show the touch HUD while the physical right stick was already driving the game.

The Activity now recognizes both the joystick source class and the complete `SOURCE_GAMEPAD` source mask. Its active-axis detector includes `AXIS_RX` and `AXIS_RY` while retaining X/Y/Z/RZ, triggers, brake/gas and hat axes. Overlay hiding still occurs only for an active controller motion event above the existing 0.25 dead-zone threshold; keyboard-only input and idle controller events do not hide the overlay.

A source-level regression test checks the standard right-stick axes, both accepted controller source forms and the dispatch path. This change is limited to the Outlast Android host and tests; it does not change the independently built native `liboutlast.so` / `libOLSL.so` Core, its upstream source pin, or any other engine. Physical-device validation with a controller remains required before changing the Outlast device-smoke-test flag.


### Outlast controller-policy JVM coverage — 2026-12-24

The axis/source selection logic has been extracted into `OutlastControllerInputPolicy`, a pure Java helper with no Android `MotionEvent` dependency. The Android Activity supplies the standard left/right stick, alternate Z/RZ, trigger and hat-axis values; the helper applies a strict 0.25 dead zone and ignores non-finite values. Controller source detection separately accepts the Android joystick class and gamepad source masks while rejecting zero/unclassified masks.

The app JVM test suite now covers left/right-stick activation, alternate axes, trigger/hat axes, dead-zone boundaries, idle/no-axis input, NaN/infinite values, joystick/gamepad masks and non-controller sources. This makes the controller policy testable without a physical controller; it does not replace the required end-to-end controller test on the target Android device.
