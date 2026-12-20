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
- The corrected run is documented below: the import fix was applied and the full package-only workflow passed.
- A successful CI/package result does not certify physical-device gameplay or prove that native engine initialization remains resident between Activity launches.

## Package workflow 50610617223 — Java compile failure (2026-12-20)

- Result: failed during `:app:compileDebugJavaWithJavac`; no APK was assembled.
- Regression gate: passed, 523 tests executed.
- Native artifacts: all twelve independently built ARM64 engine artifacts were restored; the complete thirteen-engine inventory and native SHA-256 attestation passed. Pinned GZDoom assets also passed re-verification. No engine was rebuilt.
- Root cause: `FileStager.java:333` refers to `FileInputStream` twice, but the file did not import `java.io.FileInputStream`. Javac reported `cannot find symbol: class FileInputStream` for the variable type and constructor.
- Downstream Core Host SDK, APK inventory/alignment verification, checksum generation and release steps were skipped after the compile failure.
- Corrective action: add the missing import, then rerun the application-only packaging workflow against the already verified engine artifacts. The correction must not initiate native engine builds.

## Corrected package workflow 50621612852 — successful candidate APK (2026-12-20)

- Source revision built: `cc4cc7bfd11ec31a4e01bfbc519ae1fe98c6ca5a`; app version `0.5.83`, versionCode `91`.
- Clean-source regression suite: 523 tests, 2 skipped, all executed tests passed.
- Gradle: `BUILD SUCCESSFUL`, 347 actionable tasks executed.
- Core Host SDK ABI v1 example: built successfully as AArch64 ET_DYN; every PT_LOAD segment met the 16 KB alignment requirement.
- Engine artifacts: restored previously verified builds only; no native engine was rebuilt. The complete thirteen-engine ARM64 inventory, per-library SHA-256 inventories, ELF64/AArch64 metadata, dependency closure and 16 KB PT_LOAD checks passed.
- APK: 211,959,632 bytes. Embedded provenance, native-library SHA-256, AArch64 ELF, SONAME, DT_NEEDED and APK ZIP 16 KB alignment checks passed.
- APK SHA-256: `a87895101a046ab4ced9d7180d59274d9e9e056c3512860447e4182a3e4759d5`.
- Published candidate Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-launch-cache-50621612852. The APK and `.sha256` sidecar are attached. Candidate is prerelease/non-latest; stable publication still requires merging the PR and a successful main-branch stable packaging workflow.
- CI success does not prove installation, native engine startup or gameplay on a physical Android device.

## Stable Latest publication — workflow 50631637684 (2026-12-20)

- Main-branch package workflow completed successfully. Regression suite: 523 tests, 2 skipped; all executed tests passed.
- Gradle assembly: `BUILD SUCCESSFUL in 49s`.
- Core Host SDK ABI v1 example built successfully; its AArch64 ELF PT_LOAD segments passed the 16 KB alignment gate.
- Restored the existing independently built native artifacts; no native engine was rebuilt. The complete thirteen-engine manifest and native SHA-256 inventory, dependency closure, AArch64 ELF metadata and 16 KB checks passed.
- APK ZIP alignment and extracted native library checks passed. The versioned APK asset is 211,959,632 bytes.
- Published as stable GitHub Latest: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.83
- APK SHA-256: `a87895101a046ab4ced9d7180d59274d9e9e056c3512860447e4182a3e4759d5`.
- This CI result confirms build/package integrity, not physical-device installation, engine first-frame startup or gameplay.
