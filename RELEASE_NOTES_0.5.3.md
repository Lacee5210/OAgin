# OAgin 0.5.3 — GZDoom runtime import and verification

- Version code 11, version name 0.5.3; minimum Android remains API 29.
- Importer now detects and copies upstream prebuilt ARM64 libraries from `doom/src/main/libs/arm64-v8a` when present.
- Prebuilt native imports immediately run the same ELF architecture, dynamic dependency, 16 KB load-segment and GNU_RELRO checks as an NDK build.
- If upstream prebuilt libraries are absent, the NDK r27 build path remains available.
- Re-import and native rebuild operations clear prior readiness metadata before replacing runtime artifacts.
- Native rebuild removes stale ARM64 outputs before invoking upstream build tools, preventing old binaries from being accepted after a failed/incomplete build.
- Native manifest now records ABI and the validated import/build method; runtime and APK gates require both values.
- Runtime status additionally checks `nativeBuildAbi` and `nativeBuildMethod` before enabling the adapter.
- UI version label and settings screen updated to 0.5.3.

## Validation and release boundary

The importer and verifier were tested with synthetic upstream fixtures containing generated ARM64 ELF files, not genuine GZDoom binaries. Positive and negative tests cover import, dependency closure, ELF alignment, stale-output invalidation, APK contents and GLES3 runtime gating. Java engine code was compiled against local Android/JSON stubs.

The real upstream checkout, GZDoom native libraries and support archives were not downloadable in this workspace. The Gradle/JUnit/NDK builds and device/gameplay tests were not run. No installable APK or playable GZDoom runtime is included or claimed.
