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

## Package workflow 50610617223 — Java compile failure (2026-12-20)

- Result: failed during `:app:compileDebugJavaWithJavac`; no APK was assembled.
- Regression gate: passed, 523 tests executed.
- Native artifacts: all twelve independently built ARM64 engine artifacts were restored; the complete thirteen-engine inventory and native SHA-256 attestation passed. Pinned GZDoom assets also passed re-verification. No engine was rebuilt.
- Root cause: `FileStager.java:333` refers to `FileInputStream` twice, but the file did not import `java.io.FileInputStream`. Javac reported `cannot find symbol: class FileInputStream` for the variable type and constructor.
- Downstream Core Host SDK, APK inventory/alignment verification, checksum generation and release steps were skipped after the compile failure.
- Corrective action: add the missing import, then rerun the application-only packaging workflow against the already verified engine artifacts. The correction must not initiate native engine builds.
