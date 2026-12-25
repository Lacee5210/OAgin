# OAgin 0.5.107

## Quake 4 Android input and sound

- Corrected the Quake 4 SDL3 touch coordinate mapping. Finger coordinates are normalized against the 1920x1080 SDL SurfaceView, not the wider 2388x1080 Android Activity root. The root-view screen offset is retained in diagnostics only.
- Kept the native openQ4 touchscreen path explicitly enabled with `in_touchscreen 1`.
- Prevented stale Quake 4 profile settings from silently disabling all audio by starting with `s_noSound 0` and the documented 50% master volume (`s_volume 0.5`). User music/dialogue levels remain intact.
- Added Android media-stream volume, maximum volume, playback-active and audio-mode fields to Quake 4 diagnostics. OpenAL Soft file logging remains enabled.

## Build and validation scope

This is an APK-owned Java/launch-configuration change. It reuses Quake 4 Core #281 (run/build `51810279726`) and the other already verified Core releases. No native Quake 4 or unrelated Engine Core is rebuilt.

Automated source, JVM and APK verification are required. Touch activation and audible output remain device-acceptance checks; they are not claimed from CI alone.
