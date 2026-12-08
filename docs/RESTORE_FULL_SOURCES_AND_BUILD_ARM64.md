# OAgin 0.5.27 — full source restoration and Android ARM64 build

## Source restoration status (2026-12-08)

The complete OAgin 0.5.27 source tree has been synchronized to the private `main` branch in incremental commits after the original single-pack push returned HTTP 408.

Verified from the GitHub API:
- All eleven native runtime directories are present.
- The `third_party/` source manifest and all 17 source archives are present.
- All 17 archive Git LFS pointers match the manifest's exact SHA-256 and size.
- Gradle 9.6.0 is present as a Git LFS pointer with SHA-256 `bbaeb2fef8710818cf0e261201dab964c572f92b942812df0c3620d62a529a01` and size 140,681,093 bytes.
- The GitHub Actions source-sync/build workflows are present.

The earlier sync-script error `Gradle LFS object is not registered` was a false negative caused by relying on `git lfs ls-files` in a clone with LFS smudging disabled. The check is now fixed to validate the committed LFS pointer, .gitattributes filter rule, exact OID and size. The full build workflow now verifies the materialized Gradle ZIP bytes with sha256sum.

## Android build environment

The full ARM64 Actions workflow provisions JDK 21, Android SDK Platforms 35/36, Build-Tools 36.0.0, SDK CMake 3.22.1 and the pinned NDK revisions:
- 27.2.12479018
- 28.2.13676358
- 29.0.14206865

Upstream build inputs are pinned to GZDoom Android commit `d207c89484b8b8a1a801073c82a5121d1a42a6b5` and Xash3D FWGS commit `12203a90b8e913bc354cb4785c4c87af8f4b5f8f`. Xash3D submodules are initialized recursively. GL4ES is pinned by `openjk-runtime/src/main/assets/openjk/native-dependencies.json`.

## Full build workflow

Workflow: `.github/workflows/android-arm64-full-build.yml`

It can be run manually from GitHub Actions. It also triggers when the final `.oagin-source-sync-complete` marker is pushed to `main`; intermediate source batches do not trigger premature builds.

The workflow runs the Python regression suite and source archive hashes, verifies the Android toolchain, builds the full 11-runtime matrix, assembles the combined debug APK and checks:
- ELF64 / AArch64 / ET_DYN format;
- engine-specific SONAME and dependency closure;
- 16 KB PT_LOAD alignment;
- unique native library names and SDL JNI namespaces;
- APK contents and 16 KB APK alignment.

The APK is uploaded as a GitHub Actions artifact only after all checks pass. On failure, diagnostics and any available native outputs are uploaded.

## Completion criteria

A workflow file being present is not proof of a successful build. Native completion is established only by a successful GitHub Actions run, all runtime manifests passing `verify_arm64_runtime_matrix.py --require-all`, the APK verifier and the 16 KB alignment verifier. Physical Android device testing remains a separate requirement.
