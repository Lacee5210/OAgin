# OAgin 0.5.54 — BFG runtime readiness and GZDoom SDL class loading

> VersionCode 62 / versionName 0.5.54. Development test candidate only; the package and regression workflows must pass before publishing the APK.

## DOOM 3 BFG

- Correct the inverted commercial-game-data readiness condition. The manifest value `commercialGameDataBundled=false` is the required safe state and must allow user-owned game data to be imported into OAgin's private storage. A `true` or missing value remains fail-closed.
- Add JVM regression tests for `false`, `true` and missing metadata.
- The complete `base/` importer, `.resources` validation, rollback, private data directories, isolated Activity and existing ARM64 native artefacts are unchanged.

## GZDoom

- Extend the final DEX verifier to reject `org.libsdl.app2012` references in raw DEX strings, including reflective `Class.forName()` strings which are not DEX `type_id` descriptors.
- Verify the packaged APK's merged AndroidManifest using `aapt dump xmltree`; reject the old `org.libsdl.app2012.SDLActivity` and require `com.msa.freedoom.Game`.
- Add a synthetic DEX regression fixture with the old class name stored as a string but not as a type descriptor.

## Build isolation

- This is a package-only workflow. It restores the existing BFG #130 and Quake 4 #120 artefacts and the previously verified engine matrix; it must not invoke any native engine compiler.
- The 0.5.53 APK remains the previous test candidate. This 0.5.54 candidate must be installed and checked on the actual device before declaring the BFG launch or GZDoom SDL issue resolved.

## Remaining device checks

- BFG: import the complete user-owned `base/` directory, confirm the Game Library offers the launch action, start the game, and verify renderer/audio/touch/keyboard/pause/resume/save-load.
- GZDoom: launch the same game profile that previously produced `Didn't find class org.libsdl.app2012.SDLActivity`; capture `GZDOOM_ACTIVITY_PREFLIGHT` and `oagin.log` if it still fails.
- Keep both device-smoke attestations false until the real phone test is recorded.

## 2026-12-15 CI / APK result

- Python regression run #600: 383 passed, 2 optional OpenJK source-archive tests skipped.
- Android package-only run #528: SUCCESS. BFG host/data verifier, Gradle BFG launch-plan tests, 13/13 ARM64 native artefact matrix, DEX class hierarchy and raw-string scan, merged AndroidManifest SDL check and 16 KB APK checks all passed.
- Test Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-0.5.54-49546451131
- APK: `OAgin-v0.5.54-Android-ARM64-debug.apk`; SHA-256: `5f5e75bd803794be9de082fe97769e79cbbd7be42c64b4820460c45c193e1a32`.
- Quake 4 #120 and BFG #130 native bundles and the other engine artefacts were restored from their immutable Releases; no engine was rebuilt.
- Real-device BFG import/gameplay and GZDoom startup are still pending. This is a non-latest prerelease, not stable.
