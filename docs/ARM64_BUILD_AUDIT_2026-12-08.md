# OAgin 0.5.27 — Android ARM64 motor build audit (2026-12-08)

The complete 11-runtime Android ARM64 compilation and combined APK assembly were attempted but **not completed** in the available build environment.

## Verified
- The four supplied OAgin source archives passed SHA-256 integrity checks.
- The full local extracted OAgin source tree contains 17,334 files and all eleven runtime module directories.
- Python regression suite: 160 passed, 2 skipped.
- Python compileall: passed.
- Bash syntax audit: 332 shell scripts passed.
- Existing OpenJK bundle: 9 ELF64/AArch64 shared libraries passed ET_DYN, 16 KB PT_LOAD alignment and native DT_NEEDED closure checks.
- Gradle 9.6.0 distribution successfully stored in Git LFS. GitHub Actions run 48050262534 completed with conclusion success; the object is 140,681,093 bytes with SHA-256 bbaeb2fef8710818cf0e261201dab964c572f92b942812df0c3620d62a529a01.

## Not completed
- The runtime matrix remains 1/11 verified. The other ten engine manifests remain pending and no new native .so was generated.
- No APK or AAB was produced by this attempt.
- The aggregate builder stopped at its first preflight because ANDROID_SDK_ROOT / ANDROID_HOME is absent. Android SDK Platforms 35/36, Build-Tools 36.0.0, Platform-Tools, SDK CMake 3.22.1 and NDK 27.2.12479018 / 28.2.13676358 / 29.0.14206865 are not installed.
- The shell environment could not resolve/connect to GitHub, so SDK/NDK installation could not be completed here.
- The current GitHub main tree is incomplete for a full build: it lacks fteqw-runtime/, openjk-runtime/, chocolate-doom-runtime/, uhexen2-runtime/, serioussam-runtime/, quakespasm-runtime/, yamagi-runtime/ and third_party/. These modules and source archives are present in the supplied local source archive, but are not yet present in the GitHub tree.

The complete audit and validation log are available in the conversation attachments. No placeholder libraries or fabricated build attestations were created.