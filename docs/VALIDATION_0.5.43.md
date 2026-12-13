# OAgin 0.5.43 — Validation record

Date: 2026-12-13

## Scope

- Restore folder-based Jedi title identification (Outcast / Jedi Knight II / JK2 and Jedi Academy / JKA).
- Require base/assets0.pk3 directly beneath the recognized Jedi installation.
- Create persistent private game-incoming/base/ directories on first import.
- Reuse existing profile-private base/ files without clearing, overwriting or recopying them on later launches.
- Preserve the existing OpenJK SP/MP library selection and keep unsupported Jedi Outcast MP non-launchable.
- Reuse the previously verified native runtime artefacts. No individual engine rebuild is part of this app-side correction.

## Automated coverage added

- Jedi folder-name recognition and title ambiguity cases.
- Required direct base/assets0.pk3 location.
- Complete base-subtree import selection and path safety.
- Automatic private directory creation.
- Existing base data remains byte-for-byte unchanged when the layout is resolved again.
- Failed-first-import cleanup is restricted to empty directories created by the current attempt.
- Launch source contract asserts that OpenJK does not clear game-incoming/.

## CI

Pending. The Python regression workflow and action-free Android package workflow will validate the change on the feature PR and main branch. APK checks do not prove device gameplay.

## Device validation

Pending. The user cannot attach the Android device over USB; therefore this record does not claim that Outcast or Academy reached a playable menu or level on the target device.
