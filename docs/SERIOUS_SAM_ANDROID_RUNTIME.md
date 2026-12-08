# Serious Sam Classic: The Second Encounter — OAgin Android integration

## Status

OAgin 0.5.19 contains a dedicated source-integrated Android runtime module and an ARM64-oriented LP64 source port. The Android NDK build has **not** been run in the current workspace. The runtime manifest intentionally records `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29Verified=false` and `androidDeviceSmokeTested=false`; the app blocks launch until those gates have been fulfilled.

## Source provenance and licensing

- Supplied upstream archive: `Serious-Sam-Android-master.zip`
- SHA-256: `24f35054cbb5fec0c5041bec953ddddbb34f6623276705684c902de98ffbc3ea`
- Upstream wrapper snapshot: Serious Engine 1 / 1.10 Android wrapper
- Engine license: GPL-2.0; the upstream engine license is retained in `serioussam-runtime/LICENSE-Serious-Engine-GPL-2.0.txt`.
- The original source checkout contained a commercial game archive (`SE1_10.gro`) and a private Android signing key (`serious-sam.jks`). Both were deleted from the working tree. Neither is in the runtime module or release archive. No user game data is packaged.

The runtime is intended for Serious Sam Classic: The Second Encounter. It does not assert support for The First Encounter.

## LP64 / AArch64 source changes

The upstream Android project is 32-bit-only (`armeabi-v7a`); flipping the Gradle ABI filter would cause pointer truncation and data-layout drift. OAgin audited the engine types and native Android layer instead:

- `SLONG`, `ULONG`, `DWORD`, `LONG`, `RESULT` and `INDEX` use explicit 32-bit integer types. These are legacy engine scalar/data fields; changing them to 64-bit on LP64 would alter serialized/network/game formats.
- Pointer values and transient pointer identities use `uintptr_t`; pointer-keyed structures use pointer types as keys rather than encoding addresses into engine `ULONG` fields.
- Android adapters include a compile-time `sizeof(void*) == 8` assertion.
- Pointer-sensitive BSP/list/CSG/edge/plane/sound/entity/session code was reviewed and adjusted. Remaining `ULONG` casts found by the focused scan are scalar/color/arithmetic and buffer-size uses, not pointer storage. Desktop editor-only sources are outside the Android CMake target.
- ARM feature detection includes AArch64.

These source edits are a porting baseline; only the exact NDK compile can expose all compiler/ABI incompatibilities. The port is not marked build-complete before that compile succeeds.

## Android application/native architecture

- Gradle module: `:serioussam-runtime`
- Adapter: `SeriousSamRuntimeAdapter`
- Activity: `com.oagin.serioussam.SeriousSamActivity` (not exported)
- Surface: `SeriousSamSurface`, Android `SurfaceView` / `ANativeWindow`
- Java callback bridge: `com.oagin.serioussam.NativeEvents`
- JNI package: `com.oagin.serioussam`
- Main native entrypoint expected: `libSeriousSamOagin.so`
- C++ runtime expected: `libc++_shared.so`
- Renderer: OpenGL ES 2 / EGL via Android NativeWindow
- Android minimum: API 29
- Native ABI: `arm64-v8a`

Game/engine code is statically linked into the single JNI entrypoint (`STATIC_LINKING=ON`). The root CMake project configures 16 KB maximum/common page sizes for Android shared linking. The native builder also passes explicit 16 KB linker flags.

The NativeWindow bridge takes a temporary `ANativeWindow_acquire()` reference before handing a changed surface to the viewport and releases that reference after initialization. The JNI-owned reference is swapped/released when Android replaces or destroys a Surface. This avoids using a released surface during EGL replacement.

The Activity routes touch controls and hardware key events into the legacy input callbacks. Android Back queues the engine's own `Quit();` command; the Activity is closed after the native engine thread reports exit. The JNI thread detaches from the Java VM when the engine main function returns; it does not call `exit(0)` and terminate the OAgin process.

## Game-data contract

The complete Second Encounter installation requires eight GRO archives in the same selected game folder:

1. `SE1_00.gro`
2. `SE1_00_Extra.gro`
3. `SE1_00_ExtraTools.gro`
4. `SE1_00_Levels.gro`
5. `SE1_00_Logo.gro`
6. `SE1_00_Music.gro`
7. `1_04_patch.gro`
8. `1_07_tools.gro`

The app identifies the group by the `SE1_00.gro` marker, then requires all eight files to share the same source folder. It stages them into `game-incoming/`, validates them, and copies them into the profile-private `user_files/serioussam` home. The engine is given that private home as its application path.

GRO is a ZIP container. `SeriousSamLaunchPlan.validateGro()` checks:

- valid ZIP central directory and non-empty archive;
- maximum 200,000 entries;
- maximum 64 GiB total expanded-size metadata;
- no absolute paths, backslashes, drive/colon paths, NULs, `.` or `..` path components;
- no empty interior path components;
- no duplicate or case-colliding entry names;
- the base `SE1_00.gro` contains a `Data/` tree.

The copy step writes to `.part`, syncs the file and atomically renames it into place. The source package and final APK are scanned to reject `.gro`, `.jks`, `.keystore` and `.p12` files. External mods are currently disabled; the adapter rejects enabled add-ons instead of silently ignoring them.

## Build

Required toolchain:

- Android SDK Platform 36 and Build Tools 36.0.0 for the global OAgin package pipeline;
- Android NDK `28.2.13676358` for this Serious Engine LP64 port;
- CMake and Ninja;
- NDK `llvm-readelf` and `llvm-nm`;
- Android API 29 minimum platform for the native compile.

Run from the project root:

```bash
ANDROID_NDK_HOME=/path/to/android-ndk-28.2.13676358 \
  bash scripts/build_serioussam_android_arm64.sh
```

The script configures `arm64-v8a`, `android-29`, `c++_shared`, `STATIC_LINKING=ON`, networking/splitscreen disabled, and 16 KB linker alignment. It then runs the native verifier with `--attest`.

`verify_serioussam_runtime.py` requires exactly the two expected `.so` files and checks ELF64, little-endian, AArch64, `ET_DYN`, 16 KB-compatible `PT_LOAD` alignment, `DT_SONAME`, every `DT_NEEDED` dependency, JNI exports, source provenance and no bundled commercial game data. Only after all checks pass can it mark the native build as complete. The API 29/device gates are tracked separately; a physical-device test is still required to set `androidDeviceSmokeTested=true`.

After the native build, assemble the complete project using the documented global pipeline:

```bash
bash scripts/build_all_arm64_runtimes.sh
```

The global matrix requires all seven engine manifests to pass before it invokes `:app:assembleDebug`. The package verifier checks library inventory/hashes and rejects bundled game data or signing credentials.

## Current workspace validation boundary

This source workspace has host CMake, Ninja and JDK, but no `ANDROID_SDK_ROOT`, `ANDROID_HOME`, Android NDK, Android platform `android.jar`, `adb` or NDK LLVM inspection tools. The native builder was run as a negative test; it exits before CMake with the expected requirement for NDK `28.2.13676358`. No `libSeriousSamOagin.so`, Android `libc++_shared.so`, merged APK or Android-device test was created here.

The project Python test suite and source-level contracts pass; this does not substitute for the missing Android compile. The runtime remains intentionally unavailable in the app until the NDK build, ELF/JNI/dependency verification, APK verification and device smoke tests are completed.
