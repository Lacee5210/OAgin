# Self-hosted Android APK packaging without downloaded Actions

## Why this path exists

The original 0.5.42 package job stopped before source checkout: the self-hosted Ghostware-laptop runner could not reach codeload.github.com:443 while the runner tried to download actions/checkout@v4. The same job worked for 0.5.41 when that archive host was reachable. This was an Actions bootstrap/network failure, not a Gradle or application source error.

The replacement package workflow deliberately contains no third-party uses actions. It uses direct authenticated Git transport to fetch the exact workflow commit, Git LFS for the pinned project data, the runner's already installed Temurin JDK 21, Python's standard-library GitHub REST client for artifact recovery, and a small REST publisher for the final APK release.

## Runtime reuse; do not rebuild engines

The APK package step is an aggregation and validation step, not an engine build step:

- Ten engine runtimes are restored from their successful isolated Release assets using scripts/download_engine_release_artifact.py. The helper checks the Release SHA-256 sidecar before extracting only the expected libraries and their provenance manifest.
- Xash3D is restored from the retained OAgin-0.5.27-ARM64-build-diagnostics artifact via scripts/restore_legacy_xash3d_artifact.py. Only the seven Xash3D ARM64 .so files and the Xash3D provenance manifest are extracted. Each file must match its recorded SHA-256; the manifest must attest ARM64 and 16 KB alignment.
- The source checkout, Java/Kotlin sources, Gradle module files and other runtime sources remain from the current commit. Only native runtime payload directories and the matching verified manifests are overlaid.
- The package workflow does not call scripts/build_one_android_arm64.sh, scripts/build_all_arm64_runtimes.sh, or any per-engine build workflow.

The existing 11-engine runtime audit, common libc++_shared.so unification, native hash attestation, app/JVM tests, APK verification scripts and 16 KB alignment check remain mandatory before publication.

## Runner requirements

The self-hosted runner must provide the already configured Android SDK/NDK packages, sdkmanager, Git, Git LFS, Python 3.12+, base64, bash, and a cached Temurin JDK 21 under RUNNER_TOOL_CACHE (or the runner's _work/_tool directory). It also needs network access to github.com for Git/LFS and GitHub REST/Release endpoints, plus the upstream SDK/source endpoints still used by the build.

This workflow removes the observed dependency on downloading action archives from codeload.github.com; it does not claim that every external source host is unnecessary. Any later network failure will be reported at the exact step where it occurs.

## Release handling

actions/upload-artifact was an optional diagnostic convenience. The authoritative distribution remains the versioned GitHub Release, so the new workflow publishes the verified APK and its .sha256 sidecar directly through GitHub's Release REST API using scripts/publish_github_release.py. The publisher validates the sidecar before any network upload and verifies GitHub's response for both assets.

No release is marked published until APK verification succeeds and both release assets have been uploaded. A 0.5.42 APK must not be announced as available before the package workflow reports success and the Release contains the APK and checksum.
