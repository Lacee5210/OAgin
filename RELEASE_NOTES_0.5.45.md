# OAgin 0.5.45 — GZDoom SDL Activity launch fix

- Fixes the GZDoom Android Activity class relationship check: `com.msa.freedoom.Game` must extend OAgin's relocated `com.oagin.gzdoom.sdl2012.SDLActivity`.
- Fails the GZDoom source import before Gradle if the old `org.libsdl.app2012` superclass reference remains.
- Extends APK verification to inspect DEX `class_defs` and verify the direct Game/SDL Activity hierarchy rather than checking class-name presence alone.
- Rejects stale upstream SDL package type references in the compiled DEX and duplicate class definitions across DEX files.
- Makes runtime readiness check the direct Activity superclass and adds the `GZDOOM_ACTIVITY_PREFLIGHT` record to `oagin.log`.
- Updates consumer ProGuard rules for the relocated SDL/JNI Activity packages.
- Preserves the existing separately built ARM64 engine artifacts; no native engine rebuild is required.
- Increments application version to `0.5.45` / versionCode `53`.

The Jedi Outcast Multiplayer catalogue-only status remains unchanged because the JK2 multiplayer engine is not integrated. It is separate from this GZDoom Activity fix.

See [validation record](docs/VALIDATION_0.5.45.md) and [build status](BUILD_STATUS.md).
