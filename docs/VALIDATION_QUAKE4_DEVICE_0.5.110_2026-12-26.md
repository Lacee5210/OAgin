# Quake 4 OAgin 0.5.110 device validation — 2026-12-26

## Test environment

- Device: HONOR CRT-NX1, Android SDK 35 (Android 15).
- App: OAgin 0.5.110-debug, versionCode 118.
- Active Quake 4 Engine Core: build 51957578002 (isolated native build #329).
- Core archive SHA-256 recorded by the installer: `51ec43f5f7d221e467d6a42a31f6f3d8d03a40e4a4bde1420f3a8279be08ef8b`.
- Stable APK: [OAgin v0.5.110](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.110).
- APK asset SHA-256 reported by GitHub: `5c351b3519869219e99854ece7970e3770edcda9e8440c0d3296e853488d3211`.

## Package CI

Package-only workflow [#1224](https://github.com/Lacee5210/OAgin/actions/runs/51962208853) completed successfully on 2026-12-26. Artifact selection, all thirteen Core Release restores, the full fourteen-engine ARM64 matrix, native-library SHA-256 attestation, Quake 4 host unit tests, APK assembly, APK verification and 16 KB alignment all passed. The separate isolated-engine workflow selected the package-only handoff; its native build and engine publication jobs were skipped. No Engine Core was rebuilt for OAgin 0.5.110.

## Device results from the uploaded `oagin.log`

1. The app update was downloaded and verified at 212,277,889 bytes, Android PackageInstaller completed the installation, and the next app start identifies itself as `0.5.110-debug` / versionCode `118`.
2. The active Quake 4 Core path is `files/oagin/engine-cores/quake4/51957578002/payload/...`. `QUAKE4_CORE_CONTENT_VERIFY_OK` completed in 1,843 ms.
3. The app loaded `OQ4Cxx`, `SDL3` and `quake4` from the APK's `nativeLibraryDir` successfully in 38 ms.
4. The launch reached `QUAKE4_SDL_MAIN_ENTER`, accepted the 1920x1080 SurfaceView on the 2388x1080 display (SurfaceView origin x=234), and prepared the single-player argument set.
5. The current process (PID 6459) recorded 45 touchscreen DOWN and 45 UP callbacks at the Java SDL SurfaceView between 16:18:42 and 16:19:06 local time. Their normalized coordinates are SurfaceView-local and within the expected 0..1 range.
6. The supplied log ends with `QUAKE4_ACTIVITY_PAUSING finishing=false`; it does not contain a post-exit engine-log capture for PID 6459.

The successful Core-content check and native-library load, together with the fact that the game launch was no longer blocked, indicate that the previous `libquake4.so` APK/Core SHA-256 readiness blocker is resolved for this installed 0.5.110 / Core #329 pair. The app-private log does not print the complete seven-library expected/actual hash list, so this conclusion is based on the successful runtime path and the package's completed hash attestation rather than a raw per-file device hash dump.

## Touchscreen acceptance — partial

Java-side delivery is confirmed: 45 DOWN / 45 UP events reached `SDLSurface.onTouch()` for PID 6459. The log contains no `OAGIN_TOUCH_ROUTE_V3`, `OAGIN_TOUCH_RETAINED_INPUT_V1` or native SDL finger/mouse event records. This is not proof that SDL did not receive the events: the native SDL `SDL_Log()` stream is sent to Android logcat, not the app-private `oagin.log`.

Native menu acceptance is therefore still open. No cursor movement or successful menu activation can be claimed from this file alone.

## Renderer finding — older process only

The captured post-exit engine log belongs to PID 25136, OAgin 0.5.109-debug, and the earlier Quake 4 Core path/build 51932001523. It reports:

- `selected=ModernGL41 requested=auto bridge=none modernExecutor=no defaultVisible=ARB2`;
- the modern tier is available but execution is routed through an ARB2 compatibility bridge;
- no ARB2 bridge exists on the GLES profile, and the standalone modern executor does not own every render pass;
- the GLES3 shader library reports 20/20 programs compiled.

This is a concrete renderer-selection warning in the *older* 0.5.109 / Core #319 session. It must not be attributed to the newly installed Core #329 until a fresh PID 6459 `openq4.log` is captured. Current #329 rendering has not yet been independently confirmed.

## Audio acceptance — pending

The 0.5.110 host logged Android output devices, a 48 kHz output rate and media-stream volume 13/16. The recorded `musicActive=false` value is only a device-state snapshot before the engine's full audio initialization; it does not establish playback or audibility. The current session has no captured `openal-soft.log`, so audio remains unverified.

## Next device evidence needed

After a short reproduction with one menu tap, one drag and a brief wait for any audio:

1. Fully exit Quake 4 using its in-game exit path or close the Activity so the app captures the current PID's `openq4.log`.
2. Export `openq4.log` and `openal-soft.log` from the same profile.
3. Capture Android logcat for the same launch and interaction, including SDL3 `SDL_EVENT_FINGER_*` / `SDL_EVENT_MOUSE_*` and `OAGIN_TOUCH_ROUTE_V3` records.

Use these decision gates:
- Java DOWN/UP exists but SDL finger events are absent from logcat: inspect the SDL3 JNI/event bridge in the APK-owned Java host; do not rebuild an Engine Core until native delivery is proven.
- SDL finger events exist but no menu cursor or click trace appears: inspect the Quake 4-only native finger route and Retained UI consumer; rebuild only Quake 4 Core if source evidence identifies a native defect.
- Native click reaches Retained UI but does not activate a control: fix the specific Retained UI readiness/focus/dispatch condition.
- Audio initialization fails in `openal-soft.log`: follow that exact OpenAL/Android output error; do not infer audio failure from `musicActive=false` alone.

No other Engine Core should be rebuilt for this diagnosis.
