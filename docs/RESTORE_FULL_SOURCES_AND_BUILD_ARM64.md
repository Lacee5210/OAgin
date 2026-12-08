# OAgin 0.5.27 — restoring the full source tree and building ARM64

The currently connected `main` branch is only a partial upload. The complete, hash-verified 0.5.27 project and engine-source archives must first be synchronized into this repository from the extracted full source directory.

## One-time source restoration

1. Extract `OAgin-0.5.27-source.zip` and all three `OAgin-0.5.27-engine-sources-part*.zip` files into the same parent directory. Their common root must be `OAgin-0.5.27/`.
2. Run the provided `sync_oagin_full_sources_to_github.sh` from the extracted root. It verifies every archive in `third_party/SOURCE_ARCHIVE_MANIFEST.json`, clones the private repository using GitHub CLI authentication, preserves GitHub-managed Actions/LFS files, synchronizes the complete project and pushes the result.
3. The synchronization script does not copy local signing keys, credentials, build caches, `.git`, `.github`, `.gitattributes`, or the GitHub-pinned Gradle wrapper configuration. It does not delete remote-only files.

Required host packages on Arch Linux:

`sudo pacman -S --needed git git-lfs github-cli rsync python`

Authenticate once with `gh auth login` and `gh auth setup-git`.

## Automatic Android build

The workflow `.github/workflows/android-arm64-full-build.yml` is triggered by source changes on `main` or can be started manually from the Actions page.

It provisions JDK 21, Android SDK Platforms 35/36, Build-Tools 36.0.0, SDK CMake 3.22.1 and the exact NDK revisions r27c, r28c and r29 required by the engine build scripts. It checks out the Gradle 9.6.0 distribution from the repository's Git LFS object and verifies the SHA-256.

Upstream build inputs are pinned to GZDoom Android commit `d207c89484b8b8a1a801073c82a5121d1a42a6b5` and Xash3D FWGS commit `12203a90b8e913bc354cb4785c4c87af8f4b5f8f`; Xash3D submodules are initialized recursively. GL4ES is pinned separately by `openjk-runtime/src/main/assets/openjk/native-dependencies.json`.

The workflow runs the Python regression suite, verifies the Android toolchain, builds the full 11-runtime matrix and assembles the combined debug APK. It uploads the APK only if the complete native matrix and APK verification steps succeed. On failure it uploads any available runtime libraries and the final diagnostic matrix.

An Actions workflow being present is not proof of a successful build. Native completion is established only by a successful workflow run, all runtime manifests passing `verify_arm64_runtime_matrix.py --require-all`, the APK verifier, and the 16 KB APK alignment verifier. Physical-device testing remains a separate requirement.