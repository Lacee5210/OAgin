# OAgin 0.5.114

- Improves Quake 4 touch diagnostics by capturing the current process's `openq4.log` and `openal-soft.log` tails into `oagin.log` after SDL pauses or destroys.
- Captures only the validated app-private Quake 4 profile logs, rejects symbolic links and paths outside the profile, and applies byte/line limits.
- Clarifies `QUAKE4_SDL_TOUCH_EVENT` geometry: root-view dimensions are no longer mislabeled as SDL native window dimensions.
- Package-only application update. Quake 4 Core #355 and the other twelve verified Engine Cores are reused unchanged; no engine is rebuilt.
- App version: 0.5.114 / versionCode 122.
- This update improves evidence collection; physical-device title-menu activation is still not claimed until native route, queue, EventLoop and MenuEvent traces show the click being consumed.
