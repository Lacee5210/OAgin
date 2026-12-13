# OAgin Android engine-port template

Use this checklist for every new engine family. A game-detection signature or `EngineDescriptor` is catalogue metadata only; it must never make an engine launchable by itself.

## 1. Source and legal eligibility

- Record the exact uploaded archive filename, SHA-256, upstream URL and (when available) full Git commit.
- Inspect the primary license and every bundled third-party notice. Do not treat source availability as permission to redistribute.
- Determine whether the archive is a full build source or a snapshot that omits Git submodules/generated files.
- Identify the Android application entry point, manifest, Gradle plugins, SDK levels, NDK pin and native ABI filters.
- Record which upstream build scripts fetch further repositories or dependencies.

## 2. Android runtime module

- Add a dedicated `:<engine>-runtime` library module; do not mix engine Java/JNI code or assets into another engine module.
- Keep app launcher UI in OAgin. Import only the required upstream Activity, helper classes, resources, permissions and native components.
- Match the exact upstream Intent extras, library load order and JNI callback contract. Pin these contracts to the inspected upstream commit.
- Restrict native outputs to supported ABIs; for the current phone target, `arm64-v8a` is mandatory.
- Preserve upstream notices and keep commercial game data/user mods out of the application package.

## 3. Game-data and launch contract

- Add detection signatures as hints only; make the engine-specific launch planner validate the full required base-game and expansion layout.
- Stage complete directory trees into a canonical app-private directory. Reject traversal, symlinks, duplicate targets, paths outside the selected game root and oversized input.
- Model expansions that require a base game explicitly.
- Do not accept a mod format until the engine's real loading semantics are implemented. Reject unsupported add-ons instead of silently dropping them.
- Construct launch arguments as structured tokens where possible. If upstream parses a space-delimited string, reject or safely escape paths according to the actual upstream parser.

## 4. Provenance and fail-closed readiness

- Create a versioned runtime provenance manifest containing the upstream commit, submodule verification result, build method, ABI, expected and packaged native library inventory, SHA-256 values for imported support assets, 16 KB ELF result, and whether commercial game data is absent.
- Invalidate all old readiness flags and stale `.so` files before a source/native rebuild or replacement import.
- Require every native `.so` to be ELF64 little-endian AArch64 and validate the full `DT_NEEDED` dependency closure.
- Verify 16 KB `PT_LOAD` segment alignment and APK ZIP alignment using Android Build Tools.
- Require the actual upstream Activity class, all referenced resources and every expected native library to be present before exposing a launch action.

## 5. Required tests before calling a port launchable

1. Java/Kotlin compile against the Android SDK and the complete Android Gradle build.
2. Real NDK ARM64 build against pinned upstream sources and recursively verified dependencies.
3. Unit tests for data layout, malformed packages, path traversal, expansion dependencies, mods and launch arguments.
4. APK inventory, manifest, permissions, ELF dependencies, 16 KB ELF and ZIP alignment checks.
5. Installation and launch on a representative emulator/device; capture `logcat` and native crash output.
6. Renderer, touch input, keyboard/gamepad, audio, pause/resume, rotation, storage, save/load and sustained stability tests.
7. A successful title screen or real gameplay session, repeated after a clean reinstall. Do not use source compilation alone as a gameplay claim.

## 6. OAgin release state

Use one of these exact meanings in documentation and UI:

- **Catalogue only:** recognized game/engine metadata; no engine launch contract.
- **Source-prepared:** source/build requirements investigated and documented.
- **Adapter integrated / blocked:** a launch adapter exists, but the fail-closed runtime gate has outstanding requirements.
- **Runtime package verified:** the APK/native package passed structural and provenance checks; gameplay may still be unverified.
- **Playable on device:** all mandatory functional/stability tests passed on a named device, OS build, renderer and engine commit.
