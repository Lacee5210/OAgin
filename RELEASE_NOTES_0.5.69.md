# OAgin 0.5.69 — Final Release

**Release:** [v0.5.69](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.69)  
**Build:** [GitHub Actions run 50063428462](https://github.com/Lacee5210/OAgin/actions/runs/50063428462)  
**Status:** Stable release; published as the repository's Latest release.  
**Date:** 2026-12-17

## Downloads

- [OAgin-v0.5.69-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk) — 215,216,672 bytes
- [SHA-256 sidecar](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk.sha256)

APK SHA-256:

`9f54afed07a063783e0da1534e339c91f410593d24036bab8dcb7d12a483d9e2`

## Highlights

- The Engine Core Store uses the public `Lacee5210/OAgin` repository.
- Users do not need a GitHub account or personal access token to browse, download, or update public Engine Cores.
- Core archives continue to be checked against SHA-256 and ARM64 native-library requirements before activation.
- Engine binaries are modular Release assets rather than being rebuilt into every APK update.
- This package restored the previously verified engine artifacts, checked the complete 13-engine ARM64 matrix and SHA-256 inventory, and passed APK and 16 KB native alignment verification. No native engine was recompiled for this package.

## Validation boundary

The release workflow and package checks validate source regressions, Android compilation, APK contents, native manifests, checksums and 16 KB alignment. They do not prove that every game launches or renders on every physical device. Game-specific device smoke tests remain separate; DOOM 3 BFG must not be marked device-playable solely on the basis of CI success.
