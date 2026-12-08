# OAgin 0.3.0

## New

- Added a pre-launch profile audit in the Mod Manager.
- Added blocker, warning and information severities.
- Checks selected game / engine mapping and whether a native runtime is actually bundled.
- Checks game-data scan state, enabled add-on source references, duplicate source URIs, supported extensions and stored inspection state.
- Checks that a stored add-on extension matches the actual filename extension.
- Disabled add-ons no longer block the active profile audit.
- Added a platform-independent filename extension helper so core validation can be JVM-tested without Android classes.
- Added a focused review of the UZDoom Android runtime candidate and its integration boundary.

## Project version

- `versionCode`: 5
- `versionName`: `0.3.0`
- Minimum Android: 10 / API 29
- Compile / target SDK: 36

## Validation

- 18 local JVM regression tests passed (10 catalog + 8 launch-readiness tests).
- Android manifest and resource XML parse successfully.
- Gradle wrapper bootstrap shell syntax and GitHub Actions YAML parse successfully.
- Full Android Gradle build was not run: Android SDK is not installed in the build workspace.
- No APK is included. No native game runtime is integrated yet.
