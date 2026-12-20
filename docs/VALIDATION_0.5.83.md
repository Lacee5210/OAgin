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

- Initial regression run `50606685890` reached the full Python suite and ran 523 tests; 522 passed and one legacy Outlast source-contract test failed because it expected a game folder to be created at app startup. The implementation is intentional: the shared `Games` root starts empty, and `CoreGameDirectoryProvisioner` creates `Outlast/` only after the Outlast Core is installed. The static contract now checks that boundary and the existing JVM test checks the exact `Outlast` mapping.
- The corrected regression and package-only APK runs are pending for the follow-up commit. Build/package results will be added only after the actual GitHub Actions runs complete.
- A successful CI/package result does not certify physical-device gameplay or prove that native engine initialization remains resident between Activity launches.
