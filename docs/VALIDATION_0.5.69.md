# OAgin 0.5.69 — public Core access and final ARM64 package

Date: 2026-12-17

## Release scope

- Fix the Core Store source to the public `Lacee5210/OAgin` repository.
- Remove the on-device GitHub token and custom repository setup. Public Core discovery, archive downloads and SHA-256 sidecar downloads require no account or credential.
- Keep the existing Core archive validation and transactional activation checks.
- Package OAgin 0.5.69 from previously verified per-engine Release assets. This is a package-only workflow; it must not start native engine compiler jobs.

## Build and verification

The main-branch package workflow is triggered by the app-source changes in this commit. The isolated engine workflow sees `engine=package` and selects an empty native-build matrix. This intentionally preserves all successful engine artifacts and their individual build records.

**Final release: PUBLISHED — stable / Latest.** GitHub's `/releases/latest` endpoint resolves to [v0.5.69](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.69). The Release is `draft=false`, `prerelease=false`, published on 2026-12-17 at 13:38:21 UTC.

- Main commit: `4a32b47f07763f6eced75c43e2c4310bd5f7e062`.
- Successful package workflow: [run 50063428462](https://github.com/Lacee5210/OAgin/actions/runs/50063428462).
- Successful regression workflow: [run 50063428334](https://github.com/Lacee5210/OAgin/actions/runs/50063428334).
- APK: [OAgin-v0.5.69-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk), 215,216,672 bytes.
- APK SHA-256: `9f54afed07a063783e0da1534e339c91f410593d24036bab8dcb7d12a483d9e2`.
- Checksum sidecar: [OAgin-v0.5.69-Android-ARM64-debug.apk.sha256](https://github.com/Lacee5210/OAgin/releases/download/v0.5.69/OAgin-v0.5.69-Android-ARM64-debug.apk.sha256).
- The public Core Store endpoint is anonymous: no GitHub token, account, Authorization header or in-app credential is required to list, download or update Core assets. The publisher's Actions credential is used only by CI to publish the public release; it is not embedded in the APK and is not required by users.
- The package restored the twelve independently built ARM64 engine artefacts, restored the attested Xash3D runtime, and passed the complete 13-engine native matrix and SHA-256 inventory checks. No engine was recompiled during this package run.
- APK content, engine manifests and 16 KB native alignment verification passed.

**Device-validation boundary:** successful CI/package verification does not prove that every game reaches its menu or renders on a physical Android device. Keep game-specific device-smoke-test claims separate from package CI.

## Device validation boundaries

A successful package build proves compilation, source regression checks, native inventory/hash validation, APK verification and 16 KB alignment. It does not by itself prove that every game reaches its menu or renders on a physical Android device. Keep game-specific device-smoke-test claims separate from package CI.


## JVM compile correction — 2026-12-17

The first post-refactor JVM compile found one stale call in `GitHubCoreRepository.readResponse`: it still passed the removed token variable to the new two-argument HTTP opener. The call now uses `open(url, accept)`, and the Python source regression test explicitly rejects token-bearing calls to the opener. This is a Java-client-only correction; it does not change any native engine artifact.
