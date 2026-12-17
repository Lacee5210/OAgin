# OAgin 0.5.69 — public Core access and final ARM64 package

Date: 2026-12-17

## Release scope

- Fix the Core Store source to the public `Lacee5210/OAgin` repository.
- Remove the on-device GitHub token and custom repository setup. Public Core discovery, archive downloads and SHA-256 sidecar downloads require no account or credential.
- Keep the existing Core archive validation and transactional activation checks.
- Package OAgin 0.5.69 from previously verified per-engine Release assets. This is a package-only workflow; it must not start native engine compiler jobs.

## Build and verification

The main-branch package workflow is triggered by the app-source changes in this commit. The isolated engine workflow sees `engine=package` and selects an empty native-build matrix. This intentionally preserves all successful engine artifacts and their individual build records.

Release status and the final APK SHA-256 are added here after the package workflow completes. Until the workflow reports success and the `v0.5.69` Release is published as `draft=false` and `prerelease=false`, this document does not claim that final publication has succeeded.

## Device validation boundaries

A successful package build proves compilation, source regression checks, native inventory/hash validation, APK verification and 16 KB alignment. It does not by itself prove that every game reaches its menu or renders on a physical Android device. Keep game-specific device-smoke-test claims separate from package CI.


## JVM compile correction — 2026-12-17

The first post-refactor JVM compile found one stale call in `GitHubCoreRepository.readResponse`: it still passed the removed token variable to the new two-argument HTTP opener. The call now uses `open(url, accept)`, and the Python source regression test explicitly rejects token-bearing calls to the opener. This is a Java-client-only correction; it does not change any native engine artifact.
