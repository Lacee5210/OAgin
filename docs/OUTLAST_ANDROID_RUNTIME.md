# Outlast / Outlast: Whistleblower — Android ARM64 runtime preparation

> Status: **OAgin SDL host, profile adapter and private game-data inspector integrated; Outlast ARM64 Core build and public Release complete.** The app remains fail-closed until both the process-scoped pointer-tagging review and the guest ELF loader address-space/W^X review are complete. No gameplay or device compatibility is claimed.

## 1. Selected runtime candidate

Candidate: [zwaetschge/outlast-android](https://github.com/zwaetschge/outlast-android), pinned to commit `92f2795cac9b265b83dd58441b2623380ec7436d` (upstream version 0.1.3, 2026-12-14).

This is a clean-room Android ARM64 **compatibility runtime**, not a source port of the proprietary Unreal Engine 3 engine. It loads the user's Linux x86-64 Outlast executable (`OLGame.x86_64`) and translates x86-64 guest code to ARM64 at runtime with Cranelift. It also supplies SDL2, an OpenGL 3.2-to-OpenGL ES 3.2 bridge, Wwise/audio callbacks, gamepad handling and an upstream touch overlay. OAgin must adapt the host/UI and data lifecycle rather than importing a second standalone launcher.

The upstream README states that the APK includes no commercial Outlast executable or assets and requires a separately owned Linux installation. It reports 59–62 FPS on an AYN Odin3 / Snapdragon 8 Elite / Adreno 830 / Android 15 at 1280×720. This is upstream-reported evidence only; it is not an OAgin build or a test on the target HONOR device.

**Edition constraint:** the candidate expects the Linux x86-64 edition (`Binaries/Linux/OLGame.x86_64`, `Engine/`, `OLGame/`). A Windows Steam installation containing `OLGame.exe` is not interchangeable with that input and must not be accepted by the importer.

## 2. Source, license and dependency provenance

| Item | Pinned / observed value | OAgin decision |
|---|---|---|
| Upstream repo | `https://github.com/zwaetschge/outlast-android` | Pin immutable commit above |
| Upstream commit | `92f2795cac9b265b83dd58441b2623380ec7436d` | Do not use a moving `main` branch |
| Upstream version | `0.1.3` | Candidate only |
| License file | `LICENSE` explicitly grants MIT rights to repository code | Preserve full MIT notice |
| GitHub license API | `NOASSERTION` / Other | Automatic classification only; it does not override the license file |
| Mewgenics paragraph | Explicitly states Mewgenics code/data are not part of this repository and are not covered by this license | Scope clarification, not a conflict |
| SDL | `SDL2-2.32.10.tar.gz` | Official release pinned separately |
| SDL archive SHA-256 | `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165` | Verify before extraction |
| SDL license | zlib (`LICENSE.txt`) | Preserve the full notice in the independently published Core and in the APK because the relocated SDLActivity Java sources are packaged there |

The upstream tree references `third_party/SDL2-2.32.10-src` from `android/native/CMakeLists.txt`, but this directory is not present in the pinned Git tree and there is no `.gitmodules` declaration. The missing dependency is now recorded in `outlast-runtime/.../source-lock.json`, including the official SDL release URL, size and digest. The OAgin builder must fetch/verify/extract it itself; it must not rely on an untracked folder left behind by a developer.

**Upstream source-code license review:** the pinned `LICENSE` file grants MIT rights to code in this repository. Its final paragraph clarifies that Mewgenics code/data are not part of this repository and are excluded from this license; this is a scope clarification, not a conflict. GitHub's `NOASSERTION` is automated repository metadata and does not override the explicit LICENSE text. OAgin may vendor the pinned Outlast project code under MIT while preserving the full notice. Audit each Cargo dependency separately. SDL has a separate zlib notice that must be retained.

## 3. ARM64 build contract

| Setting | Target |
|---|---|
| Guest executable | Linux ELF64 / x86-64 (`EM_X86_64`) |
| Host ABI | `arm64-v8a` / AArch64 |
| Android minimum | API 29 |
| Upstream NDK | `27.3.13750724` |
| Upstream Java | 17 |
| Upstream compile SDK | 35 (OAgin app compile SDK is 36) |
| Rust target | `aarch64-linux-android` |
| JIT backend | Cranelift 0.138 |
| C/C++ build | CMake + Ninja + Android NDK toolchain |
| Expected outputs | `libmain.so`, `libSDL2.so` |

The upstream build script calls `cargo build --locked --release --target aarch64-linux-android --lib`, then CMake/Ninja for the Android native host and SDL2. OAgin's isolated per-engine Actions job now installs JDK 21, the pinned Android NDK `27.3.13750724`, SDK CMake 3.31.6, Ninja and Rust stable with the `aarch64-linux-android` target. The environment is wired, but native compilation has not yet completed successfully.

The current upstream CMake file sets `-Wl,-z,max-page-size=16384` for `libmain.so`, but the SDL2 shared-library target does not visibly receive the same explicit link option. OAgin's native verifier must check **both** outputs and the final APK ZIP alignment; if SDL2 is below the 16 KB requirement, patch its target link options before considering the build complete.

The upstream manifest sets `android:allowNativeHeapPointerTagging="false"`, uses a large heap and runs the game Activity in a separate `:game` process. The pointer-tagging flag is application-wide, not a setting confined to the `:game` process; copying it would affect OAgin's other processes too. Do not adopt it automatically. First determine whether the JIT/guest address model can operate with normal Android pointer tagging, and document the residual risk if a global disable is truly required. The upstream `runtime/src/libc_bridge.c` also forwards guest `socket`, `bind`, `listen`, `accept`, `connect`, `send` and `sendto` calls to host libc. The upstream manifest has no `INTERNET` permission. OAgin's main application manifest does request `INTERNET` for public Core Store discovery and downloads; that application permission must not expose guest networking. The Outlast single-player/offline policy must compile out or fail-close the HLE socket calls and include tests. The fact that the game is single-player is not itself a network sandbox. The guest ELF loader uses fixed-address `mmap` operations, so its segment bounds, collision handling and W^X transitions also require a focused audit.

## 4. OAgin module, host and launch path

- Added the separate Gradle module `:outlast-runtime` with an OAgin-owned `OutlastActivity` in the isolated `:outlast` process. The Activity subclasses the pinned SDL host, loads `SDL2` before `main`, passes the private game/user paths through SDL arguments and forwards the Android AssetManager to JNI.
- Vendored the nine Java classes required by the pinned SDL host under `outlast-runtime/src/main/java/com/oagin/outlast/sdl/`. Their Java package and references are relocated to `com.oagin.outlast.sdl`; the native JNI exports are relocated to `com.oagin.outlast`. The pinned import step still verifies and materializes the exact upstream source. The upstream standalone Launcher and GameImporter are deliberately excluded.
- Reuses OAgin's shared `OaginTouchControlsView` with an Outlast profile: WASD, sprint, crouch, jump, use, battery, night vision and camera/right-mouse action. The shared HUD supports per-game action labels while other engines keep their defaults.
- Replaced the metadata-only registry entry with `OutlastRuntimeAdapter`, `OutlastRuntimeStatus` and `OutlastRuntimeSpec`. The status gate checks the isolated Activity process, ABI/API, pinned NDK, runtime provenance, exact two-library inventory, AArch64 ELF identity, SHA-256, 16 KB alignment and offline policy.
- Added `OutlastGameDataInspector` and MainActivity profile staging. It derives the selected game-root prefix from the detected executable, stages only `Engine/`, `OLGame/` and `Binaries/Linux/` into app-private profile storage, rejects duplicate/case-colliding paths, symbolic links, path traversal, non-x86-64 input, more than 50,000 files or more than 8 GiB. Windows `OLGame.exe` is never accepted.
- The base game is the only launch candidate. Whistleblower remains blocked even when a DLC marker is detected; a separate helper requires the complete DLC tree, but activation remains false until the campaign starts correctly on a device.
- The isolated engine selector continues to build only Outlast. It is excluded from `all-pending` and the normal combined APK package job, so failure cannot rebuild GZDoom, BFG, Quake 4 or any other engine.

**Remaining launch gate:** the two native ARM64 libraries have not yet passed the native verifier. In addition, the upstream `android:allowNativeHeapPointerTagging="false"` setting is application-wide. OAgin deliberately does not merge this attribute because it would change every app process; the Outlast runtime remains blocked until a process-scoped compatibility approach or a separate security review is completed. Device launch, rendering, audio, input and pause/resume tests are still outstanding.

## 5. Game-data profiles

### Outlast base game

After the Outlast Core is installed, OAgin pre-creates the user-visible folder `/storage/emulated/0/OAgin/Games/Outlast/` when Android all-files access is granted. The Core Store completion handler performs this setup immediately; the normal shared-storage setup also repairs the layout on the next app resume. Copy the CONTENTS of the complete Linux x86-64 installation directly into this folder, without an extra nested `Outlast/` directory. The expected paths are `Engine/`, `OLGame/` and `Binaries/Linux/OLGame.x86_64`. Optional Whistleblower files go under `OLGame/CookedLinuxDLC/`. If all-files access is not granted, the app cannot create the public shared-root folder; use **IMPORT GAME FOLDER** (SAF) or grant access from Settings.

The upstream importer looks for:

- `Binaries/Linux/OLGame.x86_64` — Linux ELF64 x86-64 game executable;
- `Engine/` — engine-side data and runtime files;
- `OLGame/` — game content.

It copies the `Engine/` and `OLGame/` trees, and the Linux executable under `Binaries/Linux/`; it skips `Binaries/Linux/lib` and Windows binaries. OAgin must reimplement this contract with its own SAF/FileStager transaction, path containment, symlink rejection, file-count/size bounds, interrupted-import recovery and content hash verification. The game files must never be embedded in the APK.

### Outlast: Whistleblower

Steam identifies Whistleblower as DLC that **requires the Outlast base game**. The Linux DLC is a separate Steam depot, ID `238325`, associated with the Outlast app. SteamDB lists its payload under `OLGame/CookedLinuxDLC/`; the depot is approximately 2.24 GiB on disk and contains 375 files. A visible file includes `OLGame/CookedLinuxDLC/GlobalPersistentCookerData.upk`.

The same Outlast Linux executable/runtime is the candidate for both profiles; the extra DLC content is data, not a second ARM64 engine. OAgin's catalogue uses that file only as a **detection hint**. The final importer must require the complete DLC tree and the base installation, not merely the one marker file. If Steam has already merged the two depots into one Outlast folder, import the combined tree once. If the user selects the DLC separately, apply a validated transactional overlay to the existing `OLGame/CookedLinuxDLC/` path without replacing base-game files.

Important: the upstream Outlast Android repository does not mention Whistleblower or test its DLC activation. Its recursive `OLGame/` importer should carry `CookedLinuxDLC` when present, but that alone does not prove that the game exposes the DLC campaign on Android. Keep `launchActivationVerified=false` until the actual game menu and campaign entry are tested on device.

Suggested storage model: one shared read-only game-content store for the base install plus DLC, with separate OAgin user/save/config/log directories for `outlast` and `outlast-whistleblower`. Do not duplicate the multi-gigabyte base install merely to create two profiles. JIT cache keys must remain content-addressed to the actual executable code, not to the profile name.

## 6. Implementation sequence

1. Preserve the explicit upstream MIT license and confirm the Mewgenics paragraph is a scope exclusion, not an Outlast code restriction. Keep the complete MIT notice with the bundle.
2. Add a deterministic source importer for the pinned commit and SDL release; verify every archive before extraction and preserve all notices.
3. Review the upstream clean-room JIT, ELF loader, HLE imports, GL bridge and JNI host against OAgin's Android API 29+ contract. Record unsupported imports and address-space assumptions.
4. Create an OAgin-owned SDL Activity/JNI namespace and replace the upstream standalone launcher with an `EngineAdapter`/`OutlastActivity` host. Integrate `OaginTouchControlsView`, OAgin logging and app-private storage.
5. Implement a shared Outlast content store and two independent launch plans: base Outlast and base + complete Whistleblower DLC. Validate x86-64 ELF headers and game-data layout; never treat filename detection as runtime readiness.
6. Add the isolated `outlast` native builder: Rust AArch64 static JIT library, then `libSDL2.so` and `libmain.so`; verify SONAME, ELF64/AArch64, `DT_NEEDED` closure and 16 KB `PT_LOAD` alignment for each output.
7. Publish only the Outlast engine bundle to its own Release. Update only the `outlast` run ID in the engine artifact manifest after success. The existing GZDoom, BFG, Quake 4 and other native run IDs remain untouched.
8. Add package-stage DEX/JNI/native hash and 16 KB ZIP checks, then build the combined APK from immutable existing artifacts plus the new Outlast Release; the package job must run no engine compilers.
9. Test on the target phone: base Outlast first, then Whistleblower. Check GLES 3.2 support, renderer/shaders, Wwise audio, touch, gamepad, keyboard, pause/resume, storage, saves, long sessions and campaign activation. Keep device smoke flags false until the title screen and real gameplay are confirmed.

## 7. Current validation

- [x] Pin upstream repository and immutable commit.
- [x] Read upstream build scripts, Android manifest, importer, SDL Activity bridge, native CMake, Rust dependency lock and runtime source layout.
- [x] Pin the missing SDL 2.32.10 source archive and official SHA-256.
- [x] Register non-launchable Outlast and Whistleblower Game Library profiles.
- [x] Add a dedicated, fail-closed Gradle module and source/runtime provenance manifests.
- [x] Review the pinned upstream MIT license scope and preserve its notice; audit Cargo/SDL dependencies separately.
- [x] Import and namespace-relocate source/dependencies on the Linux self-hosted builder.
- [x] Execute the dedicated isolated Outlast ARM64 build workflow and verify native outputs (workflow #182).
- [ ] Verify the complete Whistleblower DLC import and activation.
- [ ] Build combined APK and complete target-device testing.

Current state: **ARM64 Core built and published; mainline Core Store/host integration is under review.** Workflow #182 built only Outlast, verified both ARM64 shared objects and published the immutable Core archive with its SHA-256 sidecar. The existing native artifact is reused; package-only APK work must not invoke any engine compiler. Physical gameplay remains unverified.


## 8. Mainline integration wiring — 2026-12-16

The implementation has been ported onto the current OAgin mainline in the dedicated branch
`integrate/outlast-arm64-runtime-mainline`, rather than merging the older, heavily diverged preparation branch.

- The `:outlast-runtime` Gradle library is registered separately and restricted to `arm64-v8a`.
- The Game Library has separate `outlast` and `outlast-whistleblower` entries. The engine registry intentionally uses only a metadata descriptor; it is still not launchable.
- `scripts/build_one_android_arm64.sh outlast` dispatches only to `scripts/build_outlast_android_arm64.sh`, pinned to NDK `27.3.13750724`.
- The per-engine Actions workflow exposes Outlast as a manual-only selector. It is intentionally excluded from `all-pending` and the normal combined APK package job, so a failed Outlast build cannot rebuild or overwrite GZDoom, BFG, Quake 4 or other engines.
- The Outlast job additionally installs SDK CMake 3.31.6 and a Rust stable toolchain with the `aarch64-linux-android` target. It publishes only a dedicated Outlast native bundle and preserves the MIT / SDL zlib notices.
- The SDL native namespace relocator now audits extra native source roots, and the upstream SDL strip step is patched to use OAgin's host-specific NDK path rather than a hard-coded Linux prebuilt directory.
- The native verifier records `native-bundle-verified` only after both ARM64 shared objects pass ELF, dependency, JNI, offline-network and 16 KB alignment checks.

**Historical build gate (superseded by workflow #182):** at the time this note was written, native output and the Outlast Activity/JNI adapter were still pending. Workflow #182 subsequently built and published the isolated ARM64 Core. Final APK package verification and device launch tests remain pending; a successful native bundle alone does not enable Play.

**Whistleblower gate:** both catalogue profiles share the Outlast runtime. Import must include the complete `OLGame/CookedLinuxDLC/` tree and the Outlast base installation. A marker file is only a detection hint. Whistleblower campaign activation must be verified separately in-game before its readiness flag can be enabled.


### Build attempt 1 — 2026-12-16

The isolated workflow's selector job succeeded and the complete project regression suite passed. The SDK installation step then failed before NDK installation or native compilation because the step read `ENGINE_ID` under Bash `set -u` without receiving that matrix variable in its `env` block. The workflow now passes both `matrix.id` and `matrix.ndk` into that step. No native compiler was started and no prior engine artifacts were modified; the next run remains an Outlast-only retry.

### Build attempt 2 — 2026-12-16 — Cargo path not persisted between Actions steps

The retry after the Android SDK selector fix completed the source checkout, exact Git LFS materialization, Python regression suite, CMake/NDK installation and Rust toolchain/`aarch64-linux-android` target installation. The isolated native build step then exited before compilation with `ERROR: Rust cargo is required.`

Root cause: the Rust setup step added `$HOME/.cargo/bin` only to its own shell's temporary `PATH`. GitHub Actions starts a fresh shell for the following build step, so `build_outlast_android_arm64.sh` could not resolve `cargo` or `rustup`. No Outlast Rust, C/C++ native compilation started and no other engine was selected.

Correction: persist `$HOME/.cargo/bin` through `GITHUB_PATH`, persist the default `CARGO_HOME` through `GITHUB_ENV`, and make the Outlast builder prepend `$CARGO_HOME/bin` itself before checking for Cargo. A regression test requires all three safeguards. The next retry remains manually isolated to the `outlast` engine; it does not enter `all-pending` and does not request the combined APK package job.

### OAgin SDL Activity and shared touch HUD — 2026-12-17

The Outlast runtime module now declares an OAgin-owned `com.oagin.outlast.OutlastActivity` in its isolated `:outlast` process. It subclasses the pinned SDL Activity under the relocated `com.oagin.outlast.sdl` namespace, loads `SDL2` before `main`, passes the private game/user paths as SDL arguments and supplies the Android AssetManager to the native bridge. The Activity rejects paths outside OAgin's internal files directory and rechecks the Linux x86-64 ELF64 executable signature before starting SDL. No Outlast-specific INTERNET permission is added; the main application still uses INTERNET for public Core Store downloads. Guest network syscalls are denied in the Outlast HLE bridge, and no upstream application-wide pointer-tagging override is added.

The upstream SDL Java host is copied by `scripts/import_outlast_runtime.sh` into `outlast-runtime/src/main/java/com/oagin/outlast/sdl` after the pinned source/JNI relocation. Only SDL Java sources are imported; the upstream standalone Launcher and GameImporter are deliberately excluded so OAgin retains ownership of its library UI, SAF import, profile data and logging.

The Activity overlays the shared `OaginTouchControlsView` from `:oagin-touchcontrols`. Its Outlast mapping exposes WASD movement, Shift sprint, Ctrl crouch, Space jump, E use, R battery, F night vision and right mouse/camcorder. The native bridge translates Android keycodes to SDL scancodes and converts OAgin's pointer-button bitmask to SDL mouse-button events. Physical keyboard/gamepad delivery continues through SDL's normal input path.

**Historical note:** the earlier source-checkout failures in this section were corrected before workflow #182. The successful native build and Core Release are recorded in section 10. The pointer-tagging review still keeps launch fail-closed; physical-device testing and Whistleblower activation remain unverified.

### Build attempt 3 — 2026-12-17 — stale non-Git Outlast source cache

The Cargo PATH persistence correction worked: the build step entered `scripts/import_outlast_runtime.sh`, so `cargo` and `rustup` were now found. Import then stopped before native compilation because the persistent runner workspace already contained `.cache/outlast-upstream` as a directory without `.git`. The importer correctly refused to overwrite that path. No Rust/CMake native compilation or engine artefact publication occurred.

Correction: the builder now defaults to `$RUNNER_TEMP/outlast-upstream` on GitHub Actions runners, falling back to the repository cache only for local runs where `RUNNER_TEMP` is unavailable. The explicitly supplied `OAGIN_OUTLAST_SOURCE` still has precedence. Existing stale cache content is left untouched; no other engine workspace/artifact is changed. A regression assertion covers this isolated temporary source path.

### Build attempt 4 — 2026-12-17 — runner temporary directory is persistent

The RUNNER_TEMP fallback removed the old repository `.cache` path, but the self-hosted runner preserves its `_temp` directory between workflow runs too. The next retry therefore found a stale `/.../_temp/outlast-upstream` non-Git directory and correctly refused to overwrite it. Cargo/Rust setup succeeded; source import stopped before native compilation.

Correction: the default temporary source checkout is now run-scoped: `$RUNNER_TEMP/outlast-upstream-$GITHUB_RUN_ID`. Each Actions invocation receives an independent checkout directory; explicit `OAGIN_OUTLAST_SOURCE` remains supported for deliberate local reuse. All old cache directories are left untouched. The per-run path is covered by a regression assertion.

### Build attempt 5 — 2026-12-17 — reserved temporary directory was pre-existing

The run-scoped deterministic path `$RUNNER_TEMP/outlast-upstream-$GITHUB_RUN_ID` was also present as a non-Git directory when the self-hosted job began. Cargo setup and the full Python suite passed, but the importer correctly refused the occupied path; native compilation still did not start.

Correction: the Outlast builder now allocates a genuinely unique source path with `mktemp -d` for each invocation (or honours an explicitly supplied `OAGIN_OUTLAST_SOURCE`). The importer removes the reserved placeholder only when it is demonstrably empty, then lets `git clone` create the checkout. It never removes, resets or overwrites a non-empty cache directory. A regression test covers both sides of this handoff.

### Vendored SDL source and Outlast launch preflight — 2026-12-17

The nine Java files used by the pinned SDL Activity have been committed under `outlast-runtime/src/main/java/com/oagin/outlast/sdl/` from upstream commit `92f2795cac9b265b83dd58441b2623380ec7436d`, with the package namespace rewritten to `com.oagin.outlast.sdl`. This is required for a clean Gradle checkout: the app must not rely on a build-time-only generated Java source tree. The import script keeps its pinned checkout and will materialize the relocated source for native preparation; the upstream standalone launcher and importer remain excluded.

The OAgin `EngineAdapter` and MainActivity path now stage the selected base installation into a persistent app-private profile directory and run the bounded Linux ELF/data-tree inspector before handoff. The status/launch gate additionally blocks on the upstream pointer-tagging requirement. `android:allowNativeHeapPointerTagging` is an application-level manifest attribute; OAgin does not set it globally. The exact guest pointer behavior must be resolved without weakening other OAgin processes before launch can be enabled.

### Build attempt 6 — 2026-12-17 — fresh temporary source checkout

The latest retry uses a randomly reserved `mktemp -d` directory rather than the runner's persistent `.cache`, `_temp`, or run-ID paths. The importer now removes the reserved placeholder only when it is empty; it continues to refuse any occupied non-Git directory. Native build results from this run are recorded separately after the runner completes.

## 9. Isolated CI retry history — 2026-12-17

- Run #176 passed the Rust/Cargo setup step after the PATH fix. The builder then stopped because the old persistent `.cache/outlast-upstream` directory was not a Git checkout.
- Run #177 stopped on a pre-existing, non-Git `$RUNNER_TEMP/outlast-upstream` directory. Run #178 stopped on the equivalent run-ID source path. Neither attempt started Rust or C/C++ compilation.
- The current builder reserves a fresh `mktemp -d` source directory under `RUNNER_TEMP` for each run. The importer may remove that path only when it is an empty placeholder, after which `git clone` creates the checkout. Any non-empty pre-existing directory is rejected and left untouched.
- Run #179 passed checkout, toolchain preparation and environment checks but the pre-build regression suite failed on two test-only errors: the EngineRegistry test expected the retired metadata descriptor after `OutlastRuntimeAdapter` had replaced it, and the isolated builder test referenced `importer` before assigning it. The current branch updates the assertion for the adapter and declares the importer content in the test. The next Outlast-only run must pass all tests before invoking Cargo.

Every attempt remains manual-only for the `outlast` matrix entry. It does not rebuild or publish other engine artifacts and skips the combined APK package workflow. A successful Python suite is not evidence that the Outlast native libraries compile; they still require AArch64 ELF, dependency, JNI/offline-network and 16 KB alignment verification. The pointer-tagging security gate and a real Android device smoke test remain release blockers.

- Run #180 passed the clean checkout and build-environment preparation but ran 413 tests and stopped on one brittle adapter source assertion. The adapter correctly references `OutlastRuntimeSpec.ENGINE_ID`, `GAME_ID` and `WHISTLEBLOWER_GAME_ID`; the test incorrectly searched for literal IDs inside the adapter. The test now checks the constant references in the adapter and the exact values in `OutlastRuntimeSpec`. No native compile occurred in #180.

- Run #181 passed all 413 Python regression tests and the Android SDK/NDK plus Rust toolchain setup. It then failed before compilation because `build_outlast_android_arm64.sh` created `SOURCE/android/app/src/main/jniLibs/arm64-v8a` before invoking the importer, making the fresh `mktemp` directory non-empty and causing the importer's safe refusal. The builder now clones and prepares the pinned source first, then creates the native output directory. A test checks that order. No native compiler was reached in #181.


## 10. Core Store migration — 2026-12-17

The successful isolated native build is reused as a separately installed Core:

- **Native build:** [workflow #182](https://github.com/Lacee5210/OAgin/actions/runs/50148407137), source commit `2b7a68a8683c965abed3e11d0ff58598a08d5922`. Only the `outlast` matrix entry ran; other engine compilers and the APK package job were skipped.
- **Published Core:** [`oagin-engine-outlast-50148407137`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50148407137). The public Release includes `OAgin-ARM64-outlast-50148407137.tar.gz` and its SHA-256 sidecar.
- **Native payload:** `libSDL2.so` and `libmain.so`, Android `arm64-v8a`, NDK `27.3.13750724`. The build verifier passed the exact library inventory, AArch64 identity, JNI namespace, offline HLE network policy, dependency closure and 16 KB ELF/RELRO checks.
- **APK boundary:** the base APK keeps the one-time relocated SDL Java host, OAgin-owned `OutlastActivity`, touch controls, game-data inspector and app-side adapter. The Outlast Gradle module excludes native `jniLibs` and the engine provenance manifest; it includes only the SDL zlib license notice needed by the bundled SDLActivity Java sources. The two engine libraries and provenance manifest are not bundled in the APK.
- **Load path:** `OutlastActivity.loadLibraries()` loads the verified active Core from `files/oagin/engine-cores/outlast/<build>/payload` before SDL JNI setup. The loader validates active version, exact library inventory, ELF architecture, manifest hashes and dependency order (SDL2 before libmain) before `System.load()`.
- **Legacy-host boundary:** this is intentionally not an ABI v1 plugin. The pinned upstream native entrypoint is SDL `SDL_main` and requires the SDLActivity JNI contract. The APK host is a one-time migration; future native Outlast Core updates use the existing public Core Store without rebuilding the APK.
- **Security gates:** the upstream native heap pointer-tagging requirement remains unresolved. OAgin does not adopt the upstream application-wide `android:allowNativeHeapPointerTagging=false` attribute. The guest ELF loader also uses fixed-address mappings; segment bounds, `MAP_FIXED` collisions, W^X transitions and guest memory permissions have not been independently reviewed. Both the app-side status gate and isolated process loader remain fail-closed while `nativeHeapPointerTaggingSecurityReviewRequired` or `guestElfLoaderSecurityReviewRequired` is true.
- **Gameplay gate:** no Outlast title-screen/gameplay, GLES 3.2, Wwise audio, touch, controller, suspend/resume, save/load, long-session or Whistleblower campaign test is claimed. Whistleblower remains blocked pending its complete DLC tree and in-game campaign activation test.

The #182 Core is reused as-is. The mainline Core-host integration and later package-only APK build must not recompile Outlast or any other engine.


**Current device-validation status:** Physical-device testing and Whistleblower activation remain unverified. Outlast launch stays fail-closed while the process-scoped pointer-tagging security review is pending.


## 11. One-time OAgin 0.5.72 host package

The planned app revision is `versionCode 80`, `versionName 0.5.72`. This is the one-time APK update that adds the SDLActivity/JNI host and Core-aware Outlast adapter. It must be produced using the existing twelve verified engine run IDs only; the Outlast #182 Core is separately downloaded at runtime. No native engine compiler is required for this APK package. This version bump is source preparation only until the verified package workflow publishes the APK.


The first Android JVM compile check identified missing `java.util.Set` and `java.util.HashSet` imports in the MainActivity game-data staging path; both imports were added before the next validation run.


### Shared game-data folder fix — 2026-12-17

The shared-storage catalogue previously omitted Outlast from `OAginStorageLayout.GAME_DIRECTORIES`, so installing the Outlast Core did not create a visible destination folder. The layout now pre-creates `Games/Outlast/Engine`, `Games/Outlast/OLGame`, `Games/Outlast/Binaries/Linux` and the optional `Games/Outlast/OLGame/CookedLinuxDLC` directory. The Core Store success callback also calls the shared-layout initializer immediately for the Outlast Core, records the resulting path in the OAgin log and reports when Android all-files access is missing. This changes only the Java/storage layer; it does not rebuild or replace the Outlast native Core or any other engine artifact.


### Installed Outlast Core in Game Library — 2026-12-17

The Game Library now shows a dedicated `OUTLAST ENGINE CORE · INSTALLED` card when `EngineCoreInstaller.readInstalled(..., "outlast")` finds the active Core. The card reports its build and release tag, distinguishes an absent game-data signature from imported data, and shows the cached Android runtime readiness/blocker summary. It links to the existing Outlast game-details screen. The card is driven by installed-Core metadata rather than game-file detection, so an installed runtime remains visible even when the user has not copied the commercial game installation. It never sets `DATA FOUND` or enables PLAY by itself.

## GOG Linux edition import

For the exact GOG Linux package, executable format, required directory layout and OAgin import steps, see [Outlast — GOG Linux game-data import](OUTLAST_GOG_LINUX_GAME_DATA.md). The Windows GOG installer and `OLGame.exe` are not valid substitutes for `Binaries/Linux/OLGame.x86_64`.
