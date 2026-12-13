# OAgin 0.5.0 — GZDoom Android integration foundation

## Added

- Dedicated `:gzdoom-runtime` and `:gzdoom-touchcontrols` Android library modules, both configured for minSdk 29.
- `GzdoomRuntimeAdapter` registered as the concrete Doom-family adapter rather than a metadata-only `EngineDescriptor`.
- Runtime status checks for ARM64 ELF headers, required native libraries, engine assets, SDL Game Activity, upstream provenance, native build verification, Android 10 smoke-test status and 16 KB alignment on Android 15+.
- IWAD/mod launch planner with command-line argument ordering, `IWAD` magic verification, private-path containment and whitespace rejection for the upstream split-on-space parser.
- Installation of the six engine-only support resources into `<game_path>/res`.
- Actual launch call to the imported `com.msa.freedoom.Game` SDL Activity using the upstream `args`, `game_path`, `res_div`, and `game` extras.
- GZDoom profile launch button appears only after the packaged runtime passes all structural/status gates.
- Persistent per-game/profile private runtime paths so `user_files/` saves/configuration survive app restart; data/mod subtrees can be refreshed without deleting user files.
- Upstream source importer, NDK build script, ARM64 ELF verifier and an explicit Android 10 test-result recording script.
- Unit test sources for launch argument ordering, invalid IWADs, unsupported game IDs, staging escapes, duplicate files, whitespace paths and ELF machine validation.

## Not included in this source archive

- No upstream GZDoom/UZDoom C/C++ source checkout.
- No compiled `.so` native libraries.
- No upstream engine support PK3/SF2 resource assets.
- No commercial IWADs or user mods.

The project environment could not resolve GitHub or Gradle downloads. Run `scripts/import_gzdoom_runtime.sh` and `scripts/build_gzdoom_native.sh` on a provisioned development machine to fetch/pin the source checkout and build the native libraries. `GzdoomRuntimeAdapter` deliberately remains unavailable until these files and verification markers are present.

## Verification

- Pure Java source compile: passed for `EngineLaunchRequest`, `GzdoomRuntimeSpec`, `GzdoomLaunchPlan` and `NativeElfInspector`.
- Executed standalone checks: argument order, IWAD header rejection, unsupported game rejection, path containment, duplicate path rejection and AArch64 ELF header acceptance/rejection passed.
- Shell scripts: `bash -n` passed.
- Android/Gradle build and JUnit task: not run (Android SDK/NDK absent; Gradle distribution/dependency download blocked by network/DNS).
- Device tests: not run.
