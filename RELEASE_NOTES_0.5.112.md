# OAgin 0.5.112

- Keeps the Quake 4 APK-owned native libraries paired with the independently installed Quake 4 Core #341 / run 52003219231.
- Routes Android hardware volume keys to `AudioManager.STREAM_MUSIC` while the Quake 4 Activity is foregrounded.
- Logs a clear warning when Android media volume is zero. OAgin does not change the user's system volume automatically.
- Keeps the Quake 4 native hash check, ELF/dependency verification and 16 KB alignment gates fail-closed.
- Package-only update: no Quake 4, DOOM 3 BFG, RTCW or other native engine is recompiled.
- App version: 0.5.112 / versionCode 120.
- The title-menu hit/activation, OpenAL playback and single-player gameplay still require physical-device retesting.
