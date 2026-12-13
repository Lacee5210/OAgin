# OAgin 0.5.44 — OpenJK diagnostics validation

## Scope

This change adds persistent, per-profile diagnostics for the Jedi/OpenJK workflow. The log lives beside the imported game-data directory, outside `base/`. A shared file-locking writer is used by the app process and the isolated `:openjk` process. OpenJK's native console logging is requested with `+set logfile 2`.

The implementation does not change or rebuild native engine libraries. The existing individually verified ARM64 runtime artefacts are expected to be reused by the Android package workflow.

## Automated checks added

- `OpenJkProcessLogTest`: timestamped append, newline sanitization, exception stack trace, 2 MiB rotation, concurrent writer record preservation and null-path handling.
- `OpenJkLaunchPlanTest`: confirms `logfile 2` is part of the OpenJK argument vector.
- `tests/test_openjk_integration.py`: checks the shared log path contract, adapter extra, launch gate, SDL lifecycle markers, native qconsole path, Settings export path, scan/import coverage and locked export snapshots.
- `.github/workflows/android-arm64-package-verified.yml`: selects `OpenJkProcessLogTest` in the Java unit-test step.

## Expected storage

- `game-incoming/oagin-process.log`: OAgin scan/import/launch and Android process lifecycle; each first-import file has its relative path, byte size and SHA-256 recorded.
- `game-incoming/oagin-process.log.1`: one rotated backup after 2 MiB.
- `openjk-home/<gameId>/base/qconsole.log`: OpenJK native engine console output.

**User export:** Settings → EXPORT OPENJK LOG → choose profile → Android Save dialog. The resulting single `.log` file combines the OAgin process log(s) with the native qconsole output. No USB/ADB connection is required.

## Verification status

- Repository source changes and static assertions: added.
- Python regression suite: **292 tests passed, 2 skipped** in PR workflow run [49112950779](https://github.com/Lacee5210/OAgin/actions/runs/49112950779).
- Shell script syntax checks: passed in the same workflow.
- Gradle/JVM unit tests: pending the ARM64 package workflow.
- Android ARM64 APK packaging and package verification: in progress in workflow [49112194602](https://github.com/Lacee5210/OAgin/actions/runs/49112194602).
- Physical-device install, game launch, native gameplay and crash-capture validation: pending; no device verification is claimed.

A native failure before OpenJK's filesystem/console logger initializes may not produce `qconsole.log`, but the OAgin process file still records the last validated Android-side startup stage.
