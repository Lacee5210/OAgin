# Quake II Enhanced Android rendering compatibility — validation record

Date: 2026-12-30  
Engine: Q2REPRO / Quake II Enhanced  
App target: OAgin 0.5.124 / versionCode 132  
Scope: Android launch configuration only; existing native Engine Core reused

## User-reported symptoms

Three supplied gameplay screenshots show repeated GLES fragment-shader compiler errors:

```
S0001: Type Mismatch in arithmetic operation between 'float' and 'int'
Error compiling fragment shader
```

The screenshots also show large black or missing world surfaces while some elements (weapon, skybox portions, crosshair and OAgin touch controls) still render. The failure is therefore in the graphics/shader path rather than the touch overlay.

## Diagnostic evidence boundary

The uploaded `oagin.log` belongs to a Quake 4 launch (`engineId=quake4` / `gameId=quake4`) and does not contain Q2REPRO shader output. It is not treated as evidence for the Quake II renderer.

Q2REPRO's upstream README identifies `gl_per_pixel_lighting` as enabled by default, dependent on `gl_shaders`, and work in progress. The experimental per-pixel-lighting shader path is therefore the first targeted compatibility suspect. The exact failing GLSL source line is not yet proven by the supplied evidence.

## Source change

The Q2REPRO Android Activity adds `+set gl_per_pixel_lighting 0` to the launch arguments before `+pushmenu main`. This turns off only the WIP per-pixel-lighting feature on Android. The GLES 3.0 context and standard GLSL shader renderer remain enabled; the implementation deliberately does not set `gl_shaders 0` or switch to GLES1.

A startup log message identifies the selected compatibility profile. The Q2REPRO integration tests assert the CVar is included, ordered before the menu command and that the Android launch arguments do not disable `gl_shaders`.

## Build isolation

- App version: 0.5.124 / versionCode 132.
- Build mode: `engine=package`.
- Q2REPRO Core: reused unchanged; no native Q2REPRO compile.
- Other Engine Cores: reused unchanged; no other native engine compile.
- Only the APK-owned Java Activity/launch policy and documentation/tests change.

## Device acceptance checklist

Pending installation of OAgin 0.5.124 on the target device:

- [ ] The repeated S0001 float/int fragment-shader errors no longer appear.
- [ ] World walls, floors, doors and level props render instead of black voids.
- [ ] Skybox, weapon/world models, crosshair and HUD continue to render.
- [ ] Camera rotation and player movement do not make world geometry disappear.
- [ ] Fire, aim, use, reload, crouch, jump and movement touch controls still work.
- [ ] Menu interaction and pause/resume remain functional.
- [ ] Export a fresh Q2REPRO-specific `oagin.log` and native engine log.

A CI/package success is not a substitute for these physical-device checks. If errors persist, the next change must target the exact pinned upstream GLSL expression with a Q2REPRO-specific log; do not disable further renderer subsystems without evidence.
