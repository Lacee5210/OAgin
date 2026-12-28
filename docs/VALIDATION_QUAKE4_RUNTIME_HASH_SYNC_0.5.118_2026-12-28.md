# Quake 4 APK/Core SHA-256 pairing — OAgin 0.5.118

Date: 2026-12-28
Previous stable APK: OAgin 0.5.117 / versionCode 125
New package target: OAgin 0.5.118 / versionCode 126
Quake 4 native Core: isolated build #391 / workflow run 52384125038
Core Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-52384125038
Package mode: engine=package (no native engine build)

## Why the version is advanced

The 0.5.117 artifact manifest still selected Core #369 / run 52303574005. The newer independently released Core #391 / run 52384125038 has a different native-library SHA-256 inventory. Core Store discovery selects the highest numeric Quake 4 Core tag, so leaving the APK on #369 would allow a newer Core to be installed beside older APK-owned Quake 4 libraries and correctly trigger the fail-closed hash guard.

The package manifest now selects Quake 4 run 52384125038 and increments its manifest revision to 57. The other twelve engine Core run IDs are unchanged. The package workflow must validate all thirteen previously successful engine runs, restore their releases, unify the shared C++ runtime, attest native hashes, build OAgin 0.5.118 and verify the APK/ZIP 16 KiB alignment. It must not invoke any native engine compiler.

## Verified Core #391

- Upstream: openQ4 v0.15.0, commit 0fc858e6e7ea771859c122249a255a402f9c6363.
- Android NDK: 30.0.16248370.
- Native archive: OAgin-ARM64-quake4-52384125038.tar.gz (769,047,114 bytes), plus the matching SHA-256 sidecar.
- Exact seven-library ARM64 inventory, ELF64/AArch64, SONAMEs, dependency closure, SDL_main and 16 KiB PT_LOAD alignment: passed.
- Regression: 642 tests passed, 2 skipped; the Android display-settings, SDL3 strict/multi-display and GLES supersampling checks passed.
- Pristine provenance: 21 reviewed Android patch files; all 732 SP/MP game source files unchanged.

## Runtime acceptance boundary

The display policy is now coherent: Android's Activity owns the physical Surface/fullscreen mode; the PC-only physical-resolution/window-size/multi-display controls are unavailable on Android. Resolution Scale adjusts the 3D scene render target, not the physical Android display mode.

After installing 0.5.118 and updating the Quake 4 Core, Runtime Info must show the matching run/hash inventory before graphics testing. Physical-device checks still required: main menu and touch, aspect ratio/texture proportions, Resolution Scale presets, Balanced/MSAA recovery, gameplay, audio and pause/resume. The separate renderer draw-path SIGSEGV investigation documented in VALIDATION_QUAKE4_BALANCED_GRAPHICS_2026-12-28.md remains distinct and unresolved; do not claim that a successful build or the display-menu fix proves that crash is fixed.
