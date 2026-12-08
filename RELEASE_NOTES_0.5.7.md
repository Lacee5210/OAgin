# OAgin 0.5.7 — OpenJK Jedi Knight integration groundwork

This release adds OpenJK as a concrete OAgin engine adapter for Jedi Knight II: Jedi Outcast and Jedi Knight: Jedi Academy single-player. Both games now have dedicated profile routing, private game-data staging, PK3 structural validation and an ARM64 runtime readiness gate.

## Changes

- Replaced the OpenJK metadata-only engine descriptor with `OpenJkRuntimeAdapter`.
- Added a separate `:openjk-runtime` Android library module and an isolated OpenJK Activity contract.
- Added game-specific launch planning for Jedi Outcast SP and Jedi Academy SP.
- Stage the complete `base/` game directory into the private profile session; validate `assets0.pk3` and every additional `assetsN.pk3` package found.
- Reject unsafe PK3 entry paths, duplicate case-insensitive paths, incomplete data roots and archive-only mod loading.
- Added OpenJK native runtime provenance checks for ARM64 ELF, source commit, library SHA-256, 16 KB alignment and Android SDL host completion.
- Added source-readiness, native-library and final-APK verification scripts.
- Added the OpenJK Android port review and explicit remaining blockers documentation.

## Important runtime boundary

The supplied OpenJK source ZIP is a desktop source snapshot, not a complete Android port. It contains no Android manifest/Activity/JNI layer and no SDL2 source tree. The Android native engine has not been built, so OpenJK intentionally remains launch-blocked. This release does not claim Jedi Outcast or Jedi Academy are playable on Android yet.

Commercial Jedi game data is not bundled. Users must import game files they are entitled to use.
