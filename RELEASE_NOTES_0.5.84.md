# OAgin 0.5.84 — Universal Core launch progress

## Added
- Full-screen OAgin launch-preparation screen for all sixteen launchable built-in and ABI v1 Core routes.
- Game title and engine identity are shown while source data is validated, staged and handed to the engine Activity.
- File copy progress reports the current relative path and cumulative bytes copied on cache misses, with throttled UI updates.
- The existing shared per-profile stage cache remains enabled for all fourteen common-cache routes; OpenJK and Outlast keep their verified engine-specific reuse paths and now report first-import progress.

## Performance and behavior
- Unchanged staged files continue to be reused after source metadata and staged-file validation succeeds.
- A first launch or invalidated cache still performs the required private staging copy; the full-screen progress surface keeps the user informed during that work.
- No native engine process is kept alive in the background. The overlay closes after Android accepts the Java Activity hand-off, not when a renderer's first frame or gameplay is confirmed.

## Compatibility
- Application-only update: versionCode 92 / versionName 0.5.84.
- Reuses the existing verified thirteen-engine ARM64 artifact matrix. No native engine was rebuilt for this update.

## CI verification
The package-only workflow completed successfully. It passed 528 Python tests (2 skipped), Android app JVM unit tests, the Core Host SDK ABI v1 example, the complete thirteen-engine ARM64 provenance/native-hash checks and all APK/native 16 KB alignment checks. The APK was prepared with SHA-256 `3b39893331fdb051d1fa3370484296c39776e88a1d51e241504919de4ee35206`. Feature-branch publication was skipped by design; stable download publication is pending the main-branch workflow. Physical-device launch testing remains necessary.
