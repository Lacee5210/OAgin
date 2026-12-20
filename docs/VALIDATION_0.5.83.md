# OAgin 0.5.83 validation record

## Intended source revision

- Branch: `feature/catalog-cyberpunk-launch-cache`
- App version: 0.5.83 / versionCode 91
- Native Core policy: restore and verify the previously successful ARM64 engine artifacts; do not rebuild any engine.

## Implemented validation gates

- Python clean-source regression suite, including launch-stage-cache contract tests.
- Java source compilation and Gradle debug APK assembly.
- Core Host ABI v1 example build.
- Complete thirteen-engine ARM64 provenance/dependency verification.
- APK package/version, native library SHA-256, ELF64/AArch64 and 16 KB alignment verification.
- APK SHA-256 sidecar generation.

## Results

Build and workflow results are added here only after the actual GitHub Actions run completes. A successful CI/package result does not certify physical-device gameplay or prove that native engine initialization remains resident between Activity launches.
