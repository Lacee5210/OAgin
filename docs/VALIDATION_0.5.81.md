# OAgin 0.5.81 — Quake landscape orientation and DOOM 3 BFG early-init correction

Date: 2026-12-19

## Device evidence from the uploaded 0.5.80 log and screenshot

### Quake / FTEQW
- The FTEQW Activity now reaches `OAGIN_FTEQW_NATIVE_START_RESULT started=true` and `OAGIN_FTEQW_NATIVE_READY`; the previous native-axis JNI crash is no longer present in the later 15:51 launch attempt.
- The screenshot shows the game surface and menu rotated by 90 degrees inside a landscape Android display.
- The log records a landscape Surface of 2388 × 1080, so data staging and basic FTEQW startup succeeded. The prior route was still `gameId=quake1`, source prefix `Quake/`, 11 staged files and no Enhanced basedir support file. That attempt does not demonstrate a complete KEX rerelease import: the Enhanced launch planner requires the original `rerelease/id1/pak0.pak` and matching `QuakeEX.kpf`.
- The source manifest already uses a landscape Activity, but the upstream FTE `sys_orientation` callback could override it from an archived config.

### Quake changes
- Set the FTEQW manifest activity to fixed `landscape`.
- Force native `updateOrientation()` requests back to Android `SCREEN_ORIENTATION_LANDSCAPE`, recording both the requested CVar and enforced value.
- Record Surface frame dimensions, display rotation, Android configuration orientation and current requested orientation on every surface resize.
- Add explicit `sys_orientation "landscape"` to packaged `fte.cfg`.
- Add Python regression coverage for manifest/config/orientation clamping and viewport diagnostics.
- The verified FTEQW native artifact #49090407738 is reused. No FTEQW native build is selected.

## DOOM 3 BFG evidence
The latest 0.5.80 device attempt:
- installed Core #50234604313 loads and is verified;
- the BFG Activity and Java host initialize, 37 callbacks register, Q3E PreInit completes, game data and Surface validate;
- `Q3EJNI.init()` begins and Android records the isolated process exit as `SIGNALED`, status 6 (`SIGABRT`);
- no native stdout/stderr files were created, even though Java prepared their paths and started the monitor.

Source inspection against the pinned Q3E commit `413a7b318078286ce5c4f2c4c1923491586999c1` shows why: upstream calls `Q3E_RedirectOutput()` only after `loadLib()`, which performs `dlopen()` and calls the `GetIDTechAPI` symbol, and after `INIT_SDL()`. Therefore the previous monitor could not capture an abort in those early stages. The old loader also called the result of `dlsym("GetIDTechAPI")` without checking for a null/error result or validating the returned callback table.

## BFG changes
- Add `Q3E_RedirectOutputAt(directory)` to the pinned Q3E helper and create the two native output files in the exact private BFG `base/` directory before Q3E environment setup, backtrace setup, dynamic engine loading or SDL initialization.
- Record early phases including output redirection, environment setup, backtrace setup, `GetIDTechAPI` invocation, `dlopen/dlsym` result, callback-table validation and SDL setup to both the output files and Android logcat.
- Check `dlerror()`, the `GetIDTechAPI` function pointer and all required Q3E engine callbacks before invoking the dynamic interface. Missing symbols/callbacks become a controlled JNI initialization failure with a recorded cause.
- Extend source verifier and Python regressions for the patch contract and manifest attestation.
- Build only the `doom3bfg` ARM64 Core with NDK `28.2.13676358`; reuse FTEQW #49090407738 and every other verified engine artifact.
- Keep BFG device validation false until the new Core reaches the title/menu and confirms renderer, audio and input on the target device.

## BFG native Core build result

- Isolated BFG-only workflow [#50504228365](https://github.com/Lacee5210/OAgin/actions/runs/50504228365) passed all 510 project regression tests (2 skipped) before native compilation.
- Pinned Q3E source commit preparation and the BFG verifier passed, including the earliest native stdout/stderr redirect and checked `GetIDTechAPI` / callback interface.
- Native build completed 1101/1101 steps. All three ARM64 libraries passed ELF64/AArch64, dependency closure, defined dynamic export and 16 KB PT_LOAD alignment checks.
- Published BFG-only Core [oagin-engine-doom3bfg-50504228365](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50504228365). Archive SHA-256: `3427f5e320ecdd8bcdf4dde4a07f8099dd6059381d3516c6259beb6bcf51fda2`.
- Only BFG was rebuilt. Existing FTEQW #49090407738 and all other native artifacts are unchanged.
- The combined APK is not yet verified. Package-only run [#50505351291](https://github.com/Lacee5210/OAgin/actions/runs/50505351291) is waiting at `select-artifacts`; no Gradle/APK/13-engine/16 KB result is claimed.

## Build and release validation
Version: `0.5.81`, versionCode `89`. The app package must pass Python/JVM regression, Java compilation, the complete 13-engine SHA-256/ELF inventory and APK 16 KB alignment. A separate BFG-only native build must pass the source verifier and Core package checks before the Core is installed on-device. APK/CI success is not a device gameplay confirmation.

## Package verification finding — FTEQW support-asset digest

The first combined package run `50505356607` passed artifact selection, source checks, Python/JVM regression, Java compilation, APK assembly and the Core Host SDK example. The final APK verifier stopped at the FTEQW support-asset check because `fte/fte.cfg` contained the new OAgin landscape directive while `engineAssetSha256["fte/fte.cfg"]` still contained the previous digest.

The exact checked-in config digest is now recorded as `1b07863b269a542402a399eb54b760d9b13b38da929f4dd3e496de2079147bf0`. The FTEQW importer also reapplies the landscape directive before generating its asset hashes, and regression coverage verifies both the digest and import order. This fix changes no native engine artifact. A new package-only run must still pass the full APK/native provenance and 16 KB alignment gates before a release is published.

## Package-only Core restore follow-up — preserve current FTEQW asset metadata

Combined package run `50511921238` passed the clean-source regression suite, restored all verified engine artifacts, compiled the application APK and built the Core Host SDK example. Its final verification failed because restoring the immutable FTEQW native Core copied the historical Core manifest over the source-controlled app manifest. The historical manifest's `engineAssetSha256["fte/fte.cfg"]` described the older support asset, while the current source contains the OAgin landscape directive.

The package workflow now saves the current FTEQW source manifest before restoring the independent Core artifact. After native payload restoration it merges the current asset/source metadata with the restored Core's native build ABI, 16 KB and native-library SHA-256 attestations. `scripts/merge_fteqw_runtime_provenance.py` validates the complete source asset inventory before writing the merged manifest. The helper and workflow ordering have regression coverage. This is package provenance only; FTEQW #49090407738 and every other native engine artifact remain unchanged.
\n

## Legacy FTEQW Core attestation compatibility

Package run `50513261418` passed the source regressions and APK assembly but stopped in the new manifest merge because the original immutable FTEQW Core manifest does not contain the later-added `nativeLibrarySha256` map. The original Core still records the completed ARM64 build, 16 KB alignment and packaged library inventory; the combined packaging pipeline deliberately computes per-library SHA-256 values later, after its full ELF/dependency/16 KB matrix succeeds.

The merge helper now accepts this historical manifest shape while still requiring `nativeBuildCompleted=true`, `nativeBuildAbi=arm64-v8a`, `native16kAligned=true` and the declared/packaged native-library inventory. Any pre-existing hash map is still validated if present. `scripts/attest_arm64_native_hashes.py` remains responsible for creating the exact-byte `nativeLibrarySha256` map before APK assembly. No engine was rebuilt for this compatibility correction.

