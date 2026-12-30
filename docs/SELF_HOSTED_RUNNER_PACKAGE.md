## 2026-12-30 — self-hosted runner idle, package job remains unassigned

### Observed GitHub job state

Package workflow [#1397 / run 52701750313](https://github.com/Lacee5210/OAgin/actions/runs/52701750313), attempt 2, has a concrete `Assemble and verify combined ARM64 APK` job that has remained queued since 2026-12-30 07:35:11 UTC. Its Actions Jobs API record reports:
- requested labels: `self-hosted`, `Linux`, `X64`;
- `runner_id=0`, empty `runner_name`, `runner_group_id=0`, empty `runner_group_name`;
- therefore GitHub has not assigned this job to a runner; the APK job has not started.

This is not a missing-job/run record: the job exists, but it has no runner assignment.

### Previous known-good runner routing

Package workflow [#1389 / run 52696452237](https://github.com/Lacee5210/OAgin/actions/runs/52696452237) completed successfully using runner ID 22, `Ghostware-laptop`, group ID 1 (`Default`), with the exact same requested labels: `self-hosted`, `Linux`, `X64`.

Isolated workflow #433 also assigned a job to runner ID 22 successfully. Isolated workflow #434 assigned its `select-engines` job to the same runner ID 22, but its setup failed while downloading `actions/checkout@v4`: `No route to host (codeload.github.com:443)`. Package workflow #1397 attempt 1 separately failed at direct Git checkout with `Failed to connect to github.com:443`. These are confirmed outbound connectivity failures on the runner host, distinct from the current no-assignment queue state.

### Diagnosis

The package workflow's `runs-on: [self-hosted, Linux, X64]` selector matches the labels used successfully by runner ID 22 in #1389. There is no evidence for changing the workflow labels or rebuilding any Engine Core.

The current queued job has no runner assignment despite the user reporting the runner as Idle. GitHub's runner documentation defines Idle as connected and ready; it also states that routing considers both labels and runner groups. The present evidence is consistent with either:
1. the UI's Idle runner is not the same currently eligible runner registration (verify that it is `Ghostware-laptop`, runner ID 22, in `Default`, with all three required labels); or
2. the runner listener / GitHub job-assignment state is stale or out of sync.

The repository integration can inspect job records and logs but does not expose the privileged repository runner-inventory endpoint, so it cannot independently verify the live runner registration's current labels/status. GitHub Status reported no public incident for 2026-12-30 at the time checked; this does not rule out a repository/runner-specific scheduling issue. A similar unanswered GitHub Community report describes runner 2.338.2 showing online/idle while a queued job remains unassigned, but it is corroborating anecdotal evidence, not proof of the cause here.

### Required checks before another package retry

On the runner host, collect the `_diag/Runner_*.log` entries around 07:35 UTC (08:35 Budapest) and confirm whether the listener is still polling for jobs. Also inspect the corresponding `Worker_*.log` for the failed #1397/#434 attempts. Do this before restarting the service so the listener state is not lost.

Run the official connectivity diagnostic from the runner root:
```bash
./config.sh --check --url https://github.com/Lacee5210/OAgin --pat "$OAGIN_RUNNER_CHECK_PAT"
```
The token must have the GitHub-documented workflow permissions; do not paste it into chat or logs. Check outbound access to `github.com:443`, `api.github.com:443`, and `codeload.github.com:443` as the earlier jobs failed on the first and third hosts.

If the logs show a stale/non-polling listener and the connectivity checks pass, restart only the Actions runner service (not the machine) and confirm that GitHub shows the same runner ID 22 as Idle/eligible. Then retry only the failed APK packaging job.

### Engine/build isolation

The current package selector remains `engine=package`. No native Engine Core rebuild is selected or required. Do not retry native engine builds to solve a runner dispatch/network issue.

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

The self-hosted runner must provide the already configured Android SDK/NDK packages, sdkmanager, Git, Git LFS, Python 3.12+, base64, bash, and a cached Temurin JDK 21 under RUNNER_TOOL_CACHE (or the runner's _work/_tool directory). The APK packager resolves the SDK only when `cmdline-tools/latest/bin/sdkmanager` is executable, checking `ANDROID_SDK_ROOT`, `ANDROID_HOME`, `$HOME/Android/Sdk`, and then the system-wide `/usr/local/lib/android/sdk` root. If no usable installation exists, it downloads the pinned Linux Command-line Tools archive `commandlinetools-linux-15859902_latest.zip` from Google's official repository, verifies its published SHA-256 (`4e4c464f145a7512b57d088ac6c278c03c9eea610886b35a5e0804e74eedf583`), and installs it under the selected SDK root before using `sdkmanager` to restore the required platforms, Build-Tools, CMake and per-project NDK revisions. This removes reliance on an SDK directory surviving on the self-hosted runner. It also needs network access to github.com for Git/LFS and GitHub REST/Release endpoints, plus the upstream SDK/source endpoints still used by the build.

This workflow removes the observed dependency on downloading action archives from codeload.github.com; it does not claim that every external source host is unnecessary. Any later network failure will be reported at the exact step where it occurs.

## Disk budget and package-only cleanup

Package run [#449 / 49379628231](https://github.com/Lacee5210/OAgin/actions/runs/49379628231) completed engine restoration, the 13-runtime ARM64 audit, native SHA-256 attestation and Gradle task setup, then failed at `:app:compressDebugAssets`: Gradle could not pack its task output because the self-hosted filesystem ran out of space. The host had 9.9 GiB free at job start (98% used) and only 70 MiB free at the end.

Before Gradle, `scripts/cleanup_arm64_packaging_workspace.py` now removes only generated package scratch that has already been consumed: the external `third_party/GZDoom-Android-2026` checkout, `.cache/openjk` download scratch, and `previous-engine-runtimes` after its verified Xash3D payload has been copied. It refuses tracked paths, symlinks and paths outside the checkout, then requires at least 4 GiB free before starting Gradle.

The cleanup deliberately preserves Android SDK/NDK packages, Gradle dependency and wrapper caches, tracked OpenJK source, all per-engine CMake/Ninja build caches (including Quake 4 and BFG), and every verified `jniLibs/arm64-v8a` payload. The Gradle command uses `--no-build-cache` so the large compressed-assets output is not duplicated into the Gradle task-output cache; dependency and wrapper caches remain enabled.


## Direct Linux runner maintenance

The one-purpose workflow `.github/workflows/linux-runner-cleanup.yml` runs only on the `[self-hosted, Linux, X64]` runner, on changes to that workflow file on `main`, or by an explicit manual `workflow_dispatch`. Because a self-hosted workspace persists between jobs and this workflow does not download third-party checkout actions, it first authenticates to GitHub, fetches the exact `GITHUB_SHA`, and checks out that commit before validating tracked project markers. It deliberately does not run `git clean`: the same workspace contains untracked persistent build caches that must survive maintenance. It reports the size of each allowlisted candidate and runs the existing allowlist-only cleanup helper with a zero free-space floor. The cleanup helper measures each candidate again immediately before deletion, verifies the path remains inside the checkout, refuses symlinks and tracked files, and prints the reclaimed working-set candidates. This is a maintenance action only: it does not invoke Gradle, rebuild native engines, create an APK, or publish a Release.

The helper removes only untracked, non-symlink package scratch paths after their inputs have been consumed: `third_party/GZDoom-Android-2026`, `.cache/openjk`, and `previous-engine-runtimes`. It uses `git ls-files` to refuse paths containing tracked files, and it rejects symlinks and paths that escape the checkout. The Android SDK/NDK, Gradle dependency and wrapper caches, tracked OpenJK source, Quake 4 and BFG CMake/Ninja build caches, and verified ARM64 native libraries remain preserved. The packaging workflow separately retains its 4 GiB minimum-free-space gate.

The December 14, 2026 maintenance run exposed two CI assumptions: the persistent runner checkout could be older than the commit that triggered the workflow, and a regression test searched for the literal text `git ls-files` even though the helper correctly passed `git` and `ls-files` as separate subprocess arguments. The workflow now synchronizes to the triggering commit without deleting untracked caches, and the test checks the actual subcommand token.

The December 15, 2026 package attempt passed the full 373-test suite and restored all twelve isolated engine Release artifacts, but stopped before Gradle because the runner no longer had an Android SDK at either previously supported root. The packager now checks every supported root and, when none contains `sdkmanager`, installs the pinned Google Linux Command-line Tools archive after checking its published SHA-256. The resolver and its bootstrap checksum are covered by regression tests.
## Release handling

actions/upload-artifact was an optional diagnostic convenience. The authoritative distribution remains the versioned GitHub Release, so the new workflow publishes the verified APK and its .sha256 sidecar directly through GitHub's Release REST API using scripts/publish_github_release.py. The publisher validates the sidecar before any network upload and verifies GitHub's response for both assets.

No release is marked published until APK verification succeeds and both release assets have been uploaded. A 0.5.42 APK must not be announced as available before the package workflow reports success and the Release contains the APK and checksum.

## Quake 4 runner disk recovery — 2026-12-25

Quake 4 isolated build #280 passed the complete source/regression gate, host dependencies and Android NDK setup. The builder then correctly refused to add or repair the openQ4 worktree because the runner had only 776 MiB free, below its 3 GiB safety floor. This is a runner capacity issue, not a C++ compiler failure.

The runner maintenance workflow now supports an explicit manual dispatch as well as its existing workflow-file-change trigger. It reports the size of exactly the three pre-existing package-only scratch paths — `third_party/GZDoom-Android-2026`, `.cache/openjk`, and `previous-engine-runtimes` — and deletes only those paths when each is untracked, non-symlinked and contained within the OAgin checkout. It does not run `git clean` and does not touch the Quake 4 or other engine Ninja/Meson/CMake caches, SDK/NDK, Gradle dependency/wrapper caches, or verified native libraries.

After the allowlist-only maintenance, the filesystem must be remeasured; the Quake 4 build is not retried until at least 3 GiB free and 30,000 inodes are available.

### Quake 4 low-space incident follow-up

Runner maintenance run [#3](https://github.com/Lacee5210/OAgin/actions/runs/51809759798) succeeded but found all three allowlisted package scratch paths absent; it removed nothing and measured 0.88 GiB free afterward. A read-only disk inventory was added for `_work`, `_temp`, user `.cache`, Gradle and Android SDK directories, plus OAgin `.cache` and `.tmp`. The inventory does not delete or prune any of these paths. Any further cleanup must be selected from that report and must preserve every per-engine native build cache and the SDK/NDK.

### Regenerable Python cache maintenance

The runner inventory on 2026-12-25 found 7.7 GiB under the user's `~/.cache/pip`. The Linux cleanup workflow now purges only pip's HTTP/download and wheel cache after verifying that `python3 -m pip cache dir` resolves exactly to `~/.cache/pip`, the directory is not a symlink, and no active pip install/download/wheel process is running. Pip can repopulate these entries from package indexes; Python environments, installed packages, source trees, ccache, Hugging Face model data, yay build trees, Gradle caches, Android SDK/NDK and per-engine native build caches are not touched.

### Pip-cache purge runtime note

Run #5 initially stopped before cache inspection because the runner's system Python does not provide the `pip` module. The maintenance step now creates a run-ID-specific temporary virtual environment with `python3 -m venv` (using the Python installation's bundled `ensurepip`) and runs only `pip cache dir` / `pip cache purge` through that environment. The temporary venv is removed on exit; the system Python and installed packages are not modified.

### 2026-12-25 runner cleanup #6 — measured result

The maintenance run [#6](https://github.com/Lacee5210/OAgin/actions/runs/51810128981) cleared 1,117 entries (8,244.7 MB) from the exact `~/.cache/pip` directory, taking it from 7.7 GiB to 32 KiB. Available free space increased from 0.88 GiB to 8.57 GiB. The SDK/NDK, Gradle cache, OAgin openQ4 source cache, native engine caches, ccache and all other user caches were preserved. The three package-only scratch paths were absent and nothing was removed from them.

## 2026-12-27 — runner cleanup detailed inventory run

The existing safe maintenance workflow is triggered from this change. Its read-only inventory now expands the 32 GB HOME/.cache/yay directory to two levels and lists its top-level entries, and reports detailed sizes/timestamps under RUNNER_TEMP plus two-level size breakdowns of the Actions _actions and _tool directories. No new deletion candidates have been authorized from these areas yet. The workflow retains its existing allowlist-only pip cache purge and validated package-scratch cleanup; no `git clean`, SDK/NDK pruning, Gradle cache pruning, model-cache deletion or native engine build-cache deletion is added. `.oagin-build-engine-matrix` selects `package` solely to prevent the Android engine matrix from starting a compiler while this maintenance run executes; the package workflow is skipped by `[skip-package-run]`.

## 2026-12-27 — runner cleanup #7 result and follow-up inventory

Maintenance run [#7](https://github.com/Lacee5210/OAgin/actions/runs/52112772998) completed successfully. Its inventory measured about 3.1 GB free at start, found no leftover package scratch (`third_party/GZDoom-Android-2026`, `.cache/openjk`, `previous-engine-runtimes`) and found no pip cache; it therefore removed no additional files. The 32 GB `~/.cache/yay` is dominated by four large application cache trees: OrcaSlicer (9.8 GB), Android Studio (8.5 GB), LM Studio (8.1 GB), and Visual Studio Code (2.2 GB). These may contain source snapshots and build products for installed applications, so they are not yet authorized for deletion. The follow-up inventory now inspects their internal directory/file composition and pacman installed-package state, and uses the correct `_work` sibling root for Actions `_actions` and `_tool` caches. All of these checks are read-only; any further deletion will be restricted to proven regenerable build outputs, not installed applications, user model data, SDK/NDK or per-engine build caches.

## 2026-12-27 — runner cleanup #8 inventory pipeline correction

Runner cleanup [#8](https://github.com/Lacee5210/OAgin/actions/runs/52112905613) completed its source sync, then the expanded AUR inventory exited early because `head` closed a pipe under `set -o pipefail`. No cleanup/purge stages ran and no files were deleted. The listing now uses `sed -n` so `find` and `sort` consume the complete input without SIGPIPE. The next run will also read the actual `_work/_actions` and `_work/_tool` sibling directories, then report installed-package versions before any AUR build-cache pruning.

## 2026-12-27 — runner cleanup #9 inventory guard correction

Runner cleanup [#9](https://github.com/Lacee5210/OAgin/actions/runs/52113004318) also stopped in the read-only inventory stage; no purge or deletion step ran. The previous listing walked every regular file and still failed on a source-tree traversal error under `pipefail`. The updated inventory lists only files over 100 MiB, tolerates read-only `find` errors, prints PKGBUILD/.SRCINFO package identity, and queries the installed pacman package version. This is diagnostic only and keeps all AUR source/build directories untouched until package/version/source-reference checks establish a safe stale-file candidate.

## 2026-12-27 — targeted AUR build-cache cleanup

Runner cleanup #10 confirmed the four large AUR cache trees. OrcaSlicer 2.5.3 is not installed; its `src/OrcaSlicer-2.5.3/deps/build` subtree is an ignored, generated dependency build directory and is over 14 days old. Android Studio 2026.2.2.11-1, LM Studio 0.4.30-2 and Visual Studio Code 1.149.0-1 are installed at the exact current PKGBUILD versions; several older archived source/package files from earlier releases are still cached beside the current files. A dedicated helper now removes only that exact OrcaSlicer generated dependency build subtree and a fixed allowlist of obsolete versioned archives, after confirming no active yay/makepkg/pacman/cmake/ninja process, canonical HOME/.cache/yay containment, clean AUR recipe Git checkouts, matching installed/current package versions, source-file non-reference in PKGBUILD/.SRCINFO, and a 14-day minimum age. It leaves the installed applications, their current package/source downloads, AUR recipes and Git history, OrcaSlicer source files, Hugging Face model cache, Android SDK/NDK, Gradle caches, all engine build caches and verified runtime payloads intact. Unit tests cover path containment, symlink rejection, metadata protection and version parsing.

## 2026-12-27 — AUR source-cache validation rule correction

Runner cleanup #11 stopped before deletion because AUR `src/` trees are normal untracked build-input directories, not tracked recipe edits. The helper now rejects all modified tracked files, but permits untracked paths only under `src/`, exact stale artifact names from its allowlist, or source basenames explicitly referenced by current PKGBUILD/.SRCINFO. Unknown untracked files still block cleanup. The OrcaSlicer target must also be under `src/`, contain no tracked files, belong to the clean `orca-slicer` AUR checkout, be older than 14 days, and the package must remain uninstalled. No files were removed by #11.

## 2026-12-27 — targeted runner cleanup retry

Run #11 stopped before deletion because normal AUR `src/` download/extraction files were mistakenly treated as unexpected untracked files. No data was removed. The helper now accepts only untracked paths rooted under `src/`, the fixed old-package artifact allowlist, or source basenames referenced by the clean current PKGBUILD/.SRCINFO; modified tracked recipes and unknown untracked files still block cleanup. The Linux maintenance workflow is now triggered by changes to the helper and its unit test as well as by changes to the workflow file itself. Its regression invocation uses unittest discovery to avoid relying on tests being an importable Python package. Revision 151 retains `engine=package`, so no native engine build is selected.

## 2026-12-27 — AUR source-path encoding correction

Runner cleanup #12 passed all five helper unit tests but conservatively refused the AUR cleanup because Git quoted non-ASCII paths in the OrcaSlicer source tree (for example file names containing Hungarian/German accented characters), making valid `src/` paths appear to start with a quote. No files were deleted. The untracked-path inventory now invokes `git ls-files` with `core.quotePath=false`, so it receives real UTF-8 paths before applying the allowlist. Unknown paths remain blocked; this does not widen the deletion allowlist.

## 2026-12-27 — targeted AUR pruning partial result and VS Code allowlist refinement

Runner cleanup #13 removed the generated OrcaSlicer `deps/build` directory (7.50 GiB), its obsolete 2.4.2 source archive (125.2 MiB), four superseded Android Studio archives (5,690.2 MiB), and six superseded LM Studio archives (6,087.7 MiB). The helper then stopped safely at VS Code because its inventory contained an old 1.130.0 RPM and the currently installed 1.149.0 yay package archive. The current 1.149.0 package tarball is now explicitly preserved; only the 1.130.0 RPM has been added to the old-artifact deletion allowlist. The already-removed entries total approximately 19.1 GiB by the logged `du` measurements; final filesystem free space still needs to be measured after the remaining VS Code and validation stages complete. No Android SDK/NDK, Gradle, Hugging Face model, engine build cache, current application package or verified Core was deleted.



## 2026-12-27 — runner cleanup #14 completed successfully

Runner maintenance [#14](https://github.com/Lacee5210/OAgin/actions/runs/52113826602) completed every step successfully. The root filesystem increased from 3.1 GiB free before cleanup to 24 GiB free afterward (about 20.9 GiB additional free space; 95% used instead of 100%).

Verified removals from the validated AUR cache:
- OrcaSlicer was not installed. Removed only its generated `src/OrcaSlicer-2.5.3/deps/build` directory (7.50 GiB) and obsolete 2.4.2 source archive (125.2 MiB); retained the 2.5.3 source tree and current 2.5.3 source archive.
- Android Studio: removed four superseded 2026.1 / Quail archives (about 5.55 GiB); retained installed 2026.2.2.11-1 and its current package/source artifacts.
- LM Studio: removed six superseded 0.4.19 / 0.4.20 / 0.4.24 AppImage/package archives (about 5.95 GiB); retained installed 0.4.30-2 and its current artifacts.
- Visual Studio Code: removed six superseded 1.125 / 1.128 / 1.130 / 1.137 RPM/package archives (about 1.54 GiB); retained installed 1.149.0-1 and the current 1.149.0 package archive.

The runner helper logged approximately 19.1 GiB of AUR cleanup in the first partial pass and a further 1.54 GiB in the successful final pass; the filesystem reports the cumulative increase as about 20.9 GiB. The earlier failed attempts #8, #9, #11 and #12 stopped before some cleanup stages or stopped after partial, explicitly logged removals; the successful #14 run revalidated the allowlists and confirmed the final disk state.

Preserved throughout: Android SDK/NDK (9.2 GiB), Gradle caches (2.2 GiB), Temurin JDK 17/21, Hugging Face model cache (3.1 GiB), Google cache (3.0 GiB), JetBrains cache (1.7 GiB), ccache, openQ4 provenance/source cache (4.5 GiB), Quake 4 Meson/Ninja build cache (5.7 GiB), all other per-engine build caches, diagnostics and verified native Core payloads. Pip cache and the three package-only scratch candidates were already absent. No `git clean`, package uninstall, engine compiler, Gradle task or Release publisher was invoked.

The engine matrix remained `engine=package`; the associated ARM64 workflow selected the package-only handoff. Its native `build-engine`, Release publish and APK assembly jobs were skipped. Quake 4 and all other engines therefore were not rebuilt or altered by this cleanup.
