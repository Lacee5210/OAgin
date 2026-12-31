# OAgin 0.5.129

## Jedi Knight II: Jedi Outcast Multiplayer renderer startup fix

- Patch the separately pinned JK2MV client's own `src/sdl/sdl_window.cpp` to resolve legacy OpenGL extension procedures through the app-private GL4ES library and `gl4es_GetProcAddress()` before SDL's GLES fallback.
- Patch JK2MV's own `src/renderer/tr_init.cpp` so missing `glLockArraysEXT` / `glUnlockArraysEXT` disables the optional compiled-vertex-array optimization on Android and uses the existing legacy vertex-submission path instead of aborting with `bad getprocaddress`.
- Preserve the original desktop renderer failure behavior.
- Keep the JK2MV and MVSDK source commits pinned; verify the patcher's second run is idempotent and require both new JK2MV markers in native provenance verification.
- Rebuild **only** the OpenJK Engine Core, which owns `libjk2mvmp.so` and the JK2MV modules. Reuse all other successful engine Core Releases.
- Package app version **0.5.129** / versionCode **137** only after the isolated native Core is verified.

## Validation

Automated source/bootstrap, regression, native ELF/AArch64, dependency closure, 16 KB alignment and APK provenance checks are required. The fix is not considered device-verified until the user installs the new APK and confirms the Jedi Outcast Multiplayer menu, server browser and a real server join, as well as controls, audio and pause/resume.


## Build verification — 2026-12-31

- Isolated native workflow [#499](https://github.com/Lacee5210/OAgin/actions/runs/53008205206): **success**.
- Repository source/bootstrap regressions: **673/673 passed**.
- Dedicated JK2MV patch was applied twice and passed the source idempotency checks.
- OpenJK/JK2MV ARM64 Core build, JK2MV VM/client exports, complete `DT_NEEDED` closure and runtime provenance checks: **passed**.
- New Core Release: [`oagin-engine-openjk-53008205206`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-53008205206).
- Core archive SHA-256: `75f2c92f3f7d0718c62936bbe98aa12f7044fda334519375c49185337637e9bf`.
- All other twelve Engine Core Releases are retained unchanged. The next step is a package-only 0.5.129 APK build; no native engine is to be rebuilt during that stage.

Physical-device validation remains pending until the new APK is installed and Jedi Outcast Multiplayer reaches the menu, server browser and a real multiplayer server, with controls, audio and pause/resume also checked.


## Published integration APK — 2026-12-31

- Package-only workflow [#1426](https://github.com/Lacee5210/OAgin/actions/runs/53009038406): **success**.
- Clean-source regression suite: **673 passed, 2 skipped**.
- Restored all thirteen verified Engine Core Releases; **zero native engine rebuilds** during packaging.
- Fourteen-runtime native SHA-256 inventories, ARM64/ELF/dependency closure, APK manifest and 16 KB alignment checks: **passed**.
- Jedi Outcast / Jedi Academy SP/MP host classes and multiplayer runtime packaging checks: **passed**.
- Published integration candidate: [`oagin-apk-rc-jedi-outcast-mp-53009038406`](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-53009038406).
- APK asset: `OAgin-v0.5.129-Android-ARM64-debug.apk`, 220,284,471 bytes.
- APK SHA-256: `80f1ebf41bd38eae617f5a9310b58112ee860d46bc4a06854574cf1924a780d1`.
- [Direct APK download](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53009038406/OAgin-v0.5.129-Android-ARM64-debug.apk) · [SHA-256 sidecar](https://github.com/Lacee5210/OAgin/releases/download/oagin-apk-rc-jedi-outcast-mp-53009038406/OAgin-v0.5.129-Android-ARM64-debug.apk.sha256).
- The release is a prerelease candidate; stable/latest was not modified.

The APK is built and automatically verified, but a physical phone test is still required. Device validation must include the multiplayer menu, server browser, a real multiplayer join, controls, audio, pause/resume and repeated launch.
