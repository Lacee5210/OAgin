# Quake 4 touchscreen follow-up — OAgin 0.5.113 / 2026-12-27

## Captured device evidence

The supplied `oagin.log` belongs to OAgin 0.5.113-debug / versionCode 121 on HONOR CRT-NX1, Quake 4 process PID 5598, and installed Quake 4 Core run 52116028234 (#355). The Core content manifest verified successfully; `OQ4Cxx`, `SDL3` and `quake4` loaded successfully; the 1920×1080 SurfaceView passed the 16:9 surface contract at screen origin (234,0). SDL reports an Android orientation/window size of 2388×1080.

The log contains 44 `ACTION_DOWN` and 44 `ACTION_UP` records for the native SDL SurfaceView. Representative title-menu taps include SurfaceView-local (645,522), (700,567) and (696,690); these are delivered to `SDLActivity.onNativeTouch()` as normalized surface-local values. This proves Android MotionEvent delivery and Java-to-SDL JNI invocation, but not that SDL emitted `SDL_EVENT_FINGER_*`, that openQ4 routed the menu pointer, or that `K_MOUSE1` reached the menu consumer.

The capture ends with `QUAKE4_ACTIVITY_PAUSING` at 16:13:38.990 +0100. It does not contain `OAGIN_TOUCH_ROUTE_V3`, `OAGIN_TOUCH_QUEUE_V1`, `OAGIN_TOUCH_EVENTLOOP_V2`, `OAGIN_TOUCH_MENU_V1`, nor the current launch's `openq4.log`. The `openq4.log` and `openal-soft.log` are separate files under the profile's `user-data/logs/` directory; the previous app exporter only copied the engine log after Android reported process exit. The process was paused but not shown to have exited, so the native trace was omitted from this export.

The Java field previously named `nativeWindow=2388x1080` was populated from `getRootView().getWidth()/getHeight()`, not from SDL. This label is corrected to `rootView` and an explicit `surfaceOffsetInRoot`. The independent native `QUAKE4_SDL_ORIENTATION_REQUEST window=2388x1080` record is the SDL Activity callback's window size. No touch-coordinate offset or normalization change is made: the current log does not prove a coordinate mapping error, and changing the transform without the native route/GUI cursor trace could regress valid SDL window-to-drawable scaling.

Android `STREAM_MUSIC` was 0/16 at capture time. That remains an audio mute condition, separate from the menu input issue.

## OAgin 0.5.114 diagnostics correction

OAgin 0.5.114 registers the validated app-private Quake 4 profile `user-data/logs/` directory and, after SDL pauses or destroys, copies bounded tails of `openq4.log` and `openal-soft.log` into the user-exported `oagin.log`. The capture rejects symlink files/directories and canonical paths outside the selected Quake 4 profile. It is limited to 192 KiB and 180 lines per file. This makes the native v8 touch-route, click queue, EventLoop and MenuEvent traces available from the next paused/exported session without requiring the user to locate internal profile folders.

This is APK-owned Java diagnostics only. It does not change `android-touch-menu-event-consumer-v8`, the pinned openQ4 native source, the touch normalization, or any Core ABI. OAgin 0.5.114 / versionCode 122 reuses Quake 4 Core #355 and every other verified Engine Core; the package selector remains `engine=package`. Do not rebuild Quake 4 or any other engine until the new native trace shows the first failing stage.

## Next decision

After installing 0.5.114, make one deliberate tap at the center of the visible `EGYJÁTÉKOS` menu row, then press Home or otherwise pause Quake 4 and export `oagin.log`. Check the captured stages in order: `OAGIN_TOUCH_ROUTE_V3 stage=route`, `click-queued`, `OAGIN_TOUCH_QUEUE_V1`, `OAGIN_TOUCH_EVENTLOOP_V2`, `OAGIN_TOUCH_MENU_V1 stage=home-dispatch/home-result`, or the retained-input diagnostic. The first missing stage identifies the subsystem to fix. If a click reaches `home-result` with `command=0`, investigate hit-testing and cursor coordinates; if the route is rejected, fix the SDL touch predicate/event bridge; if the event stops at EventLoop/Session ownership, fix only that delivery boundary.


## 2026-12-27 — OAgin 0.5.115 openQ4 log path correction

The 0.5.114 device export showed native Android touch callbacks arriving at coordinates corresponding to the visible title rows, and OpenAL's log tail was successfully captured. `openq4.log` was unavailable because the collector expected `user-data/logs/openq4.log`. Upstream openQ4 documentation states that `logFileName logs/openq4.log` resolves beneath `fs_savepath/baseoq4/`; with OAgin's `fs_savepath=user-data`, the correct path is `user-data/baseoq4/logs/openq4.log`. The app already passes `logFile 2` and `logFileName logs/openq4.log` to the engine.

OAgin 0.5.115 / versionCode 123 changes the collector to read `baseoq4/logs/openq4.log` and `logs/openal-soft.log` independently beneath the validated Quake 4 profile. It rejects symlink path components and profile escapes. It does not change SDL touch normalization, the v8 native pointer route, Quake 4 Core #355 or any native build inputs. The package-only manifest keeps Core run 52116028234 and all twelve other Core IDs; no engine is rebuilt. After installation, one tap on `EGYJÁTÉKOS` followed by pausing the Activity should include the native route/queue/EventLoop/MenuEvent stages in the exported `oagin.log`.


## 2026-12-27 — Quake 4 Android SurfaceView focus policy (native Core v9)

The 0.5.113 device trace proves Java-to-SDL delivery, native finger routing, K_MOUSE1 enqueue, EventLoop dequeue and retained-home MenuEvent dispatch. The retained-home hand-off guard reports `blocked=0`, but that field does not report the separate `idUserInterfaceRetained::Impl::AcceptInput()` result. That function calls `Sys_SDL_IsGameWindowFocused()`; the pinned SDL3 implementation treated `SDL_WINDOW_HIDDEN` as loss of focus even though Android owns the visible SurfaceView through its Activity. This caused the retained menu to return before processing the click.

The Quake 4-only v9 source patch keeps the shared foreground/background, video-reference and window-existence guards. On Android it uses SDL's atomic Activity-background state as the focus authority and deliberately ignores SDL desktop window flags. On Windows/Linux/macOS the original `SDL_WINDOW_INPUT_FOCUS`, `SDL_WINDOW_HIDDEN` and `SDL_WINDOW_MINIMIZED` policy is unchanged. Android background/foreground transitions continue to set and clear the atomic state in the existing lifecycle event watch; no Java overlay, input ABI, coordinate offset or shared engine is changed.

The regression suite now checks the transformed patch idempotently and compiles/runs the exact generated focus function for Android and desktop configurations. Android foreground with a hidden/minimized SDL flag is accepted; app-background, missing-window and released-video states are rejected. Desktop hidden/minimized/unfocused windows remain rejected. The existing surface-local coordinate path is intentionally unchanged because the available trace does not justify adding a 234-pixel screen-origin correction.

Core build and physical-device acceptance are separate gates. The isolated Quake 4 ARM64 Core must pass source tests, native build, provenance and ELF/16 KB validation. After installation, a center tap on each visible title-menu item must activate it, and the same session's `openq4.log` must show `home-result` with the expected cursor coordinates and a resulting menu transition. A successful CI build alone is not proof of device interaction.
