# OAgin public Engine Core repository

## Intended repository

- Repository: `Lacee5210/OAgin-Core-Store`
- Visibility: **Public**
- Contents policy: Core Release assets only, plus a short root `README.md`.
- No application sources, engine source trees, unfinished builds, game data, APKs, or development artifacts.
- Native build jobs remain in the private `Lacee5210/OAgin` repository. Publishing or migrating Core assets never starts an engine build.

The public destination repository was created by the owner on 2026-12-17 and is configured with `main` as its default branch. Its root README documents the release-only policy. The Android app's default Core source has now been changed to this public repository; public Core Releases are the only accepted source for the default feed.

## Pinned completed Core inventory

Each entry below was independently checked against the GitHub Actions run and the exact `Build <engine> (ARM64)` job. All five runs reported `completed / success`. Each source Release is non-draft and contains exactly one TAR.GZ archive plus its SHA-256 sidecar.

| Engine | Build / source run | Source Release (UTC) | Archive size | Archive SHA-256 |
|---|---:|---|---:|---|
| GZDoom | `49753493713` | 2026-12-16 08:38 | 8,270,878 B | `70c550c074b0e4300cd6781a3f89067f7a816c100bc803ca25cc9c1192b8290b` |
| Quake 4 | `49219816681` | 2026-12-14 05:45 | 769,058,152 B | `a179c50a51f27621ea58513c6902600df1da783e8f839a261d8852fbee2e43f6` |
| DOOM 3 BFG | `49367346653` | 2026-12-14 19:10 | 34,339,809 B | `a1c36b44db0a73f4b708405bcf1c864d2edd16368baf2777efc8131ab3ec041e` |
| OpenJK | `49140667702` | 2026-12-13 17:36 | 42,350,561 B | `b4678207a689d3e0040557a568a69bdc8494effa8bad940bd1406fc5d32e52d0` |
| FTEQW | `49090407738` | 2026-12-13 09:04 | 8,739,191 B | `dcaa18e5e895e5de3d6d67066d7055f9ef7ba168b42a477bf3756e4f72620c24` |

Only the newest verified release for each engine is included. Older duplicate releases are intentionally excluded. An engine without a published source Core Release and successful independent ARM64 build job is not eligible. Future engines must be added explicitly to `COMPLETED_CORES` only after their own build and release verification succeeds.

## One-time destination setup

Create `Lacee5210/OAgin-Core-Store` as a **Public** GitHub repository and initialize it with a `README.md`. Do not add source code, workflow files, engine source directories, or build outputs.

Create a fine-grained GitHub token restricted to that destination repository with:

- Repository access: only `OAgin-Engine-Cores`.
- Repository permissions: `Contents: Read and write` and `Metadata: Read-only`.

Add the token to the private `Lacee5210/OAgin` repository as the Actions secret:

`OAGIN_ENGINE_CORES_PUBLISH_TOKEN`

The token is used only by the manual publishing workflow and is never placed in the Android application, source files, release archives, or diagnostic logs. The source workflow uses its own short-lived `GITHUB_TOKEN` to read verified source Releases.

## Migration workflow

Run **Actions → Publish verified OAgin Engine Cores to public repository** from the Core Store feature branch and select the explicit confirmation input.

The transfer script:

1. Rechecks every source Actions run and its exact successful ARM64 engine job.
2. Requires the source Release tag and exact archive/sidecar filenames.
3. Downloads one engine at a time to temporary storage.
4. Verifies the GitHub source-asset digest, sidecar SHA-256, TAR member paths and the single runtime provenance manifest.
5. Requires completed native build, `arm64-v8a`, 16 KB alignment, exact native-library inventory and hashes, and `commercialGameDataBundled=false`.
6. Creates a final (non-draft, non-prerelease) Release with the original build tag and uploads the original archive and checksum unchanged.
7. Re-reads the public Release and verifies both asset names, sizes and GitHub SHA-256 digests before continuing.
8. Deletes its temporary local copy before processing the next Core.

The workflow is idempotent for matching assets. It refuses to overwrite a conflicting asset, an unrelated release tag, or unexpected root files. It does not rebuild or modify any engine binary.

## Core Store cutover

The Android app must continue to use its currently configured source until the destination repository is confirmed public and all five releases pass a second public, unauthenticated read check. Only then change `GitHubCoreRepository.DEFAULT_REPOSITORY` to `Lacee5210/OAgin-Core-Store`, update the regression tests, and produce a package-only APK. Do not embed a maintainer token in the APK.

## Current status — 2026-12-17

- Source build verification: five of five Core builds confirmed successful.
- Migration script, manual workflow, and regression tests: prepared on `feature/modular-engine-cores-library-scan-cache`.
- Destination GitHub repository: **created and public**; root contains only the release-policy README.
- Initial inventory: five completed Core Releases pinned and source build jobs independently rechecked.
- Destination write credential: use `OAGIN_ENGINE_CORES_PUBLISH_TOKEN` Actions secret if configured, otherwise the existing `OAGIN_RELEASE_TOKEN` fallback; the workflow checks credentials before transfer.
- Public Core asset transfer: pending the guarded publishing workflow run.
- Android Core Store default source: `Lacee5210/OAgin-Core-Store`; users need no GitHub token to read public Releases.
