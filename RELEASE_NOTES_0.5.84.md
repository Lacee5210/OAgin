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
