# OAgin Engine Cores — modular runtime distribution

## Goal

Move native engine binaries out of the base OAgin APK and distribute them as independent, versioned ARM64 Engine Cores, following the general model used by RetroArch cores:

- The base application owns the library, profiles, storage, touch/UI, Core Store and stable Android host contract.
- Each engine has a separate GitHub Release and a separate versioned Core archive.
- A user can download or update one engine without rebuilding the application or the other engines.
- A failed Core update must leave the previous installed Core intact.
- A new engine can be added without an APK update once it implements the published OAgin Core Host API and the app already supports that API version.

## Implementation state — first Core Store phase

This branch adds the Core Store and native package lifecycle foundation:

- GitHub Release discovery for tags of the form oagin-engine-<engine-id>-<build-number>.
- Exact archive names: OAgin-ARM64-<engine-id>-<build-number>.tar.gz and matching .sha256 sidecar.
- Private repository access with an optional user-supplied, read-only fine-grained GitHub token. The token is AES-GCM encrypted by an Android Keystore key; it is not embedded in the APK or logged.
- A Core Store tab for repository configuration, checking available releases and downloading/updating a Core.
- A transactional app-private installer under files/oagin/engine-cores/<engine-id>/<build-number>/.
- SHA-256 validation, a strict TAR extractor, AArch64 ELF checks, 16 KB PT_LOAD alignment checks, manifest checks and native dependency ordering.
- An atomic active-version pointer and retention of a previous version for rollback.
- A process loader that re-hashes native libraries before loading them and refuses an in-process replacement of a loaded version.

**Current boundary:** the generic Core Store installs and verifies native packages, and the first GZDoom Activity host bridge is now wired to select an installed GZDoom Core inside the dedicated `:GzdoomGame` process. The bridge re-checks the installed provenance manifest, every native library SHA-256 value, ELF64/AArch64 identity and 16 KB PT_LOAD alignment before loading; if no GZDoom Core is installed, the existing APK-bundled loader remains the fallback. The other engine adapters have not yet been migrated. The GZDoom native libraries are still present in the APK at this stage, and the support PK3/SF2 assets remain APK assets. Therefore this work does not yet claim a smaller APK or device-confirmed Core playback. Keep the existing bundled path until the downloaded-Core path has passed the same physical-device gameplay and lifecycle tests.

## Release contract

Every distributable Core Release uses:

- Tag: oagin-engine-<engine-id>-<numeric-build>
- Archive: OAgin-ARM64-<engine-id>-<numeric-build>.tar.gz
- Checksum: the archive filename with .sha256 appended.
- A single oagin-*-runtime.json provenance manifest in the archive.
- The exact native library inventory and SHA-256 values recorded in that manifest.
- nativeBuildCompleted=true, nativeBuildAbi=arm64-v8a (or the current legacy nativeAbi field), native16kAligned=true, and the explicit commercialGameDataBundled=false flag.

The GitHub Release API asset URLs must belong to the configured owner/repository; only HTTPS api.github.com/repos/<owner>/<repo>/releases/assets/<id> URLs are accepted. Redirects to GitHub's HTTPS object storage are followed without forwarding the private token.

## Installation layout

    files/
    └── oagin/
        └── engine-cores/
            ├── gzdoom/
            │   ├── active-core.json
            │   ├── 49753493713/
            │   │   ├── installed-core.json
            │   │   └── payload/
            │   └── <new-build>/
            ├── doom3bfg/
            └── quake4/

The installer stages an archive in a hidden .installing-<build> directory, checks its sidecar SHA-256, rejects archive traversal and link/device entries, extracts into a private payload, validates the manifest and every declared native library, then renames the complete version directory into place. Only after that succeeds does it atomically update active-core.json. A failed download, checksum, extraction or ELF check leaves the previous active pointer unchanged.

A Core update does not unload or replace libraries already mapped into the running Android process. If the current process has loaded an older version or a shared SONAME with a different hash, the loader refuses to switch it. The user must restart OAgin to activate the updated Core.

## Private GitHub repository access

The default Core source is Lacee5210/OAgin. Public repositories need no token. For the private repository, the user supplies a fine-grained GitHub token scoped to that repository with **Contents: Read-only** permission. The token is stored encrypted with AES-GCM using a key held by Android Keystore. It is not stored in plain SharedPreferences, included in a diagnostic log or forwarded to redirected asset hosts.

An installation distributed to users outside the GitHub repository collaborators must use an access model appropriate to that distribution. Do not embed a maintainer's personal token in the APK. A public Core feed or a dedicated authenticated download service is the cleaner long-term option for broad distribution.

## Launch/runtime migration plan

A native .so download alone is not a complete engine plugin. Existing OAgin engines have distinct Java Activities, SDL/JNI namespaces, launch argument contracts, resources, touch controls and process/lifecycle behavior. Those host pieces must be migrated deliberately.

The migration is per-engine:

1. Keep the existing engine module and APK-bundled libraries working.
2. Ensure the Core Release contains the exact native inventory and provenance manifest.
3. Add a Core-aware status gate and load the Core from app-private storage in that engine's adapter.
4. Verify its custom Activity/JNI host and support assets still resolve when native libraries are external to the APK.
5. Test launch, pause/resume, touch/gamepad, audio, save/load, repeated launch and update/rollback on the target device.
6. Only then remove that engine's native .so files from the base APK dependency path and record the per-engine migration as complete.

The first candidate should be an engine with a known-good device baseline, with GZDoom a practical initial migration target. DOOM 3 BFG and Quake 4 must be migrated independently; they must not be coupled to a GZDoom Core update.

## Stable host API for future engines

To meet the full “add an engine without rebuilding OAgin” goal, future Cores need a versioned, stable binary host ABI. The intended contract is a small C ABI entry point such as oagin_engine_core_get_api(host_api_version), returning:

- Engine ID and Core API version.
- Supported game IDs and required data-layout identifiers.
- An opaque engine instance create/destroy pair.
- Surface create/change/destroy callbacks.
- Input events for touch, keyboard and gamepad.
- Pause/resume/stop callbacks and log output.
- A launch request containing an app-private game-data path and structured arguments.

The host API must not give a Core unrestricted SAF URIs or the GitHub token. The base app stages content into a profile-private directory and passes only the resulting path and user-selected launch options. Core ABI compatibility must be explicit; an incompatible Core is rejected before loading.

This stable host ABI and migration of the existing engine adapters are the next development phase. Until it is implemented, a genuinely new engine that needs new Java classes, a unique Activity, manifest declarations or a new Android permission still requires an OAgin APK update. Do not advertise arbitrary third-party .so packages as plug-and-play yet.
