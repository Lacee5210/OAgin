# OAgin 0.5.44

## OpenJK diagnostics and log export

- Creates a per-profile `oagin-process.log` beside `game-incoming/base/` for Jedi Outcast and Jedi Academy.
- Records library scans, title detection, first import/reuse decisions, each imported file's relative path/size/SHA-256, game-data staging, PK3 validation, Android launch hand-off, launch failures and stack traces.
- Shares the same log between the app process and the isolated OpenJK process using an inter-process file lock.
- Rotates the current process log at 2 MiB and retains one previous log.
- Enables OpenJK native `qconsole.log` output with `+set logfile 2`, flushing each console print.
- Adds **Settings → EXPORT OPENJK LOG**, which saves a combined diagnostic file through Android's document picker. USB/ADB is not required.
- Stores diagnostics outside the imported `base/` directory, preserving original game files.

## Build and validation

This is app/runtime Java diagnostics work. No native game engine source or native runtime artefact is changed or rebuilt; previously verified engine artefacts are reused.

The PR's Python regression suite passed (292 tests, 2 skipped). The Android package workflow is restoring the existing engine artefacts and will run the JVM tests and APK verification. Physical-device launch/gameplay testing is a separate step and is not implied by a successful APK build.
