# OAgin 0.5.44 — OpenJK per-profile diagnostics and in-app log export

## User request

Add a durable diagnostic log for the Jedi/OpenJK launch process in the same private profile directory that contains the imported game data, so launch failures can be reported without connecting the Android device over USB.

## Log layout

For each OpenJK game/profile:

    files/oagin/runtime-staging/openjk_<gameId>/<profileId>/
    ├── game-incoming/
    │   ├── oagin-process.log
    │   ├── oagin-process.log.lock
    │   ├── oagin-process.log.1       (created after the current log reaches 2 MiB)
    │   └── base/
    │       ├── assets0.pk3
    │       └── ...
    └── openjk-home/<gameId>/base/qconsole.log

- `oagin-process.log` records timestamped events from the OAgin app process and the isolated `:openjk` Android process, including each imported file's relative path, byte size and SHA-256 digest.
- Writers coordinate through a file lock. The current log is capped at 2 MiB and one previous log is retained.
- OpenJK's native `logfile 2` option enables flush-after-each-print output in `qconsole.log`.
- Logging is kept outside `base/`; it does not overwrite or alter imported commercial game data.
- The Settings page provides **EXPORT OPENJK LOG**. The user selects a game profile and saves one combined `.log` file through Android's document picker. The export includes the current and rotated OAgin logs plus the native OpenJK console log. No USB/ADB connection is required.

## Recorded operations

- Library scan start/end and Jedi Outcast / Jedi Academy detection results.
- OpenJK launch preflight, profile/session resolution, first-import versus existing-base reuse decision.
- Selected source files, import start/completion/failure and safe rollback outcome.
- Launch-plan/PK3 validation stage, Android Activity hand-off and errors with stack traces.
- OpenJK launch-gate validation/rejection and SDL library selection, native library-load state, environment, overlay and Activity lifecycle.
- Native console output through OpenJK's built-in qconsole logging.

## Build policy

This is Java/Android diagnostics work plus launch arguments. No native game engine source or native runtime artefact is changed or rebuilt. The existing individually verified ARM64 runtime artefacts must be reused by the package workflow.

## Validation status

Automated source-contract tests passed: **292 Python tests, 2 skipped**, plus shell syntax checks in PR workflow [49112194603](https://github.com/Lacee5210/OAgin/actions/runs/49112194603). The package workflow [49112194602](https://github.com/Lacee5210/OAgin/actions/runs/49112194602) is now restoring the previously verified engine artefacts and will run the Gradle/JVM log tests, assemble the APK and verify the ARM64 package. No native engine is rebuilt. No device launch or gameplay validation is claimed at this point.

---

# OAgin 0.5.43 — Restore Jedi folder detection and persistent base data

## User-reported launch regression

The 0.5.40–0.5.42 importer identified Jedi titles from Product ID data inside PK3 files and staged into a newly cleared private directory on every Play attempt. This did not preserve the earlier 0.5.39 folder-based detection contract and also needlessly re-copied the complete game data at launch.

## Restored Jedi title-folder contract

- Jedi Outcast is identified from a recognized Outcast / Jedi Knight II / JK2 parent folder.
- Jedi Academy is identified from a recognized Jedi Academy / JKA parent folder.
- Both titles require the primary archive at base/assets0.pk3, directly beneath the game's base/ directory.
- PK3 contents are no longer opened to identify the title. The native OpenJK launch plan still validates the archive structure and required package before SDL/native startup.
- If the title folder is not visible in the selected SAF tree (for example, only base/ or the individual PK3 was selected), the game remains AMBIGUOUS and the UI asks for the complete Jedi title folder.
- Jedi Outcast Multiplayer remains catalogue-only because the packaged OpenJK Android runtime has no JK2 multiplayer client.

## Persistent profile data layout

The private directory for each OpenJK game/profile is:

    files/oagin/runtime-staging/openjk_<gameId>/<profileId>/game-incoming/base/

- The app creates game-incoming/ and base/ when they do not exist.
- On the first import for that profile, the full source base/ subtree (including nested folders) is copied into the private base/ directory.
- On later Play attempts, an existing private base/ directory is reused. The app does not clear it, overwrite files, or copy the SAF source again.
- An existing but incomplete base/ is not silently replaced. The launch validator reports missing or invalid required packages instead of destroying user data.
- A failed first import may remove only the empty directories it created. It never removes a previously existing game-data directory.

## Engine build policy

This is an app-side Java/storage correction. The OpenJK C/C++ source, its prebuilt ARM64 libraries and the other ten runtime artefacts are unchanged. The package workflow restores the existing checksum-verified engine artefacts; it does not rebuild any native engine.

## Validation status

- Python regression suite: **290 passed, 2 skipped** on main workflow [49108982728](https://github.com/Lacee5210/OAgin/actions/runs/49108982728).
- Android package workflow [49108982718](https://github.com/Lacee5210/OAgin/actions/runs/49108982718): **passed**. Gradle `:app:testDebugUnitTest` and `:app:assembleDebug` completed successfully, including the Jedi folder/staging/profile-store/launch-plan JVM tests.
- All eleven independently built ARM64 engine artefacts passed the runtime manifest, ELF/dependency, SHA-256 and 16 KB alignment audit. The workflow reuses these verified artefacts; it does not rebuild the native game engines.
- APK native-library verification, 16 KB ZIP alignment and publication passed.
- Published release: [OAgin 0.5.43](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.43).
- APK: [OAgin-v0.5.43-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.43/OAgin-v0.5.43-Android-ARM64-debug.apk), 483,598,193 bytes; SHA-256: `469c9ffef64c51f1dd706a51f7bf4bdef2ae2ee73a2667b8d78ba02e63ce9600`.
- Physical-device launch/gameplay validation is still pending. A successful Gradle build, APK audit or release publication does not prove that Outcast or Academy reaches gameplay on the target Android device.

---

# OAgin 0.5.42 — Restore complete Jedi game-data staging

- Published successfully: [OAgin 0.5.42 GitHub Release](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.42).
- Package workflow [49102976959](https://github.com/Lacee5210/OAgin/actions/runs/49102976959) completed successfully.
- The full Python regression workflow passed 289 tests; Gradle assembly, native provenance, all eleven runtime manifests, APK content checks and 16 KB alignment checks passed.
- APK: [OAgin-v0.5.42-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.42/OAgin-v0.5.42-Android-ARM64-debug.apk), 483,598,193 bytes.
- SHA-256: 52bdf75855a9feb9604b5dab3c072a8d9007d6b7962a40ece0ada7f92dfb0f74.
- Device gameplay still required separate physical Android testing; the APK checks do not prove that native OpenJK reaches gameplay.

---

