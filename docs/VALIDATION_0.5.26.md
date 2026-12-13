# OAgin 0.5.26 validation report

## Checks completed

- Python regression suite: **154 passed, 22 subtests passed**.
- `bash -n` on every top-level `scripts/*.sh`: passed.
- Python bytecode compilation for `tools/` and `tests/`: passed.
- Android XML manifest parsing: **14/14 passed**.
- Retained source archive hash audit: **17/17 passed**.
- Runtime manifest/source readiness audit: completed; **1/11 integrated ARM64 runtimes verified**.
- Existing native ELF audit: OpenJK's nine libraries pass ELF64, little-endian AArch64, `ET_DYN`, SHA-256, dependency-closure and 16 KB `PT_LOAD` alignment checks.
- Declared SDL SONAME / Java/JNI namespace collision audit: passed.
- Declared and present native library basename collision audit: passed.

## Runtime audit results

The audit found no native `.so` outputs in the ten pending runtime modules. It therefore leaves their manifests fail-closed and does not mark them as playable. The new audit utility does not create native binaries, modify provenance success flags or infer runtime readiness from Gradle ABI filters.

## SDK/NDK environment observed

Present: Android Command-line Tools, Platform-Tools, SDK Platform 36, Build-Tools 36.0.0, JDK 21, host CMake 3.31.6 and Ninja 1.12.1.

Missing:

- Android SDK Platform 35
- Android SDK CMake 3.22.1
- Android NDK r27c `27.2.12479018`
- Android NDK r28c `28.2.13676358`
- Android NDK `29.0.14206865`

`bash scripts/verify_android_builder_env.sh` reports these five missing SDK/NDK items. The SDK directory used in this workspace does contain Platform 36, Build-Tools 36.0.0, Platform-Tools and Command-line Tools.

## Build attempts and limits

The aggregate ARM64 native build was not started because its mandatory SDK/NDK prerequisites are absent. Attempting `./gradlew --no-daemon :app:assembleDebug` also stopped before Gradle configuration: the wrapper could not resolve `services.gradle.org` to download the declared Gradle 9.6.0 distribution.

Additional upstream source checkouts are still required for the selected GZDoom Android port, the recursive Xash3D submodules and the pinned GL4ES source. The OpenQ4 upload is dependency-only and does not contain the Quake 4 engine. iortcw and The Dark Mod have retained source snapshots but no OAgin Android platform/JNI runtime port. Wolfenstein 3D source was excluded because of its restrictive license.

No new Android ARM64 `.so`, combined APK or physical-device playability result is claimed by this release. OpenJK remains the only verified native bundle; a device smoke test is outstanding even for OpenJK.
