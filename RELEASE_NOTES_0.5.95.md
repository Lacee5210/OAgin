# OAgin 0.5.95

## Android FIRE/AIM touch controls

- Keep synthetic FIRE/AIM button transitions in relative gameplay mode and send zero movement deltas, preventing HUD finger coordinates from repositioning a captured gameplay pointer.
- Track mouse-button ownership per Android pointer so simultaneous FIRE/AIM touches, duplicate ownership, cancellation and lifecycle cleanup produce correct button edges.
- Resolve overlapping action-button hit regions by selecting the closest button centre, preventing adjacent AIM/JUMP/CROUCH areas from stealing a touch closer to FIRE.
- Preserve absolute pointer movement and click coordinates while an engine is in menu/cursor mode.
- Keep this change in the shared Java touch-controls library; no native Engine Core source or binary is modified.

## Validation

- GitHub Actions run [#51355121441](https://github.com/Lacee5210/OAgin/actions/runs/51355121441) passed all 571 Python regressions, shared touch-controls JVM tests, the isolated touch-controls Release build, Android app JVM tests/Java compilation and shell syntax checks.
- Physical-device verification is still required for actual FIRE/AIM response while moving and looking, including engine-specific input paths that do not use the shared touch HUD.
