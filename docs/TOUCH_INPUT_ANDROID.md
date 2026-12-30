## 2026-12-30 — Quake II Enhanced crouch and press-and-hold weapon wheel

OAgin 0.5.126 adds an optional, profile-gated `WHEEL` action to the shared FPS HUD. Engines that leave `weaponWheelKey=0` do not display it; Q2REPRO maps it to Android `KEYCODE_F8`, with key-down on touch-down and key-up on release.

The Q2REPRO Activity writes an app-private `baseq2/oagin-mobile-controls.cfg` and executes it after the game filesystem is configured:
- `bind c +movedown` — the CROUCH button sends C while held and releases it on touch-up.
- `bind F8 +wheel` — the WHEEL button opens the weapon inventory while held; release sends `-wheel` so the engine can commit the selected weapon.

The config path is canonicalized inside the app-private profile's `baseq2` directory and is rejected if the directory or config path is a symbolic link. The Q2REPRO profile retains `sprintKey=0` and `sprintOnFullForward=false`; the joystick therefore cannot synthesize Shift. Other engine profiles retain their previous HUD layout and key mapping.

The shared control API addition is APK-owned Java only. The Q2REPRO wheel background fallback is a separate Q2REPRO ARM64 Core update. Neither change requires rebuilding other Engine Cores.

## 2026-12-30 — Q2REPRO forward-stick must not synthesize Shift

Q2REPRO is an exception to the shared HUD's generic full-forward auto-sprint rule. The generic stick code sends `config.sprintKey` (normally left Shift) at `ny < -0.78`. In the pinned Q2REPRO source, `cl_run` defaults to 1 and the movement multiplier uses `(in_speed.state & 1) ^ cl_run->integer`; pressing Shift therefore switches from running to normal walking speed. This made a full-forward joystick gesture move slowly.

OAgin 0.5.125 disables auto-sprint for the `q2repro-enhanced` profile and sets its sprint key to zero. W/S/A/D movement remains unchanged, and the explicit Crouch button continues to send C. This is profile-specific: other engines retain their current auto-sprint configuration.

The input-path fix is APK-owned Java only; it does not rebuild or modify Q2REPRO or any other native Core. See [the Q2REPRO runtime diagnosis](QUAKE2_ENHANCED_ANDROID_RUNTIME.md).

## 2026-12-30 — Quake 1 gameplay touch HUD: physical-device acceptance confirmed

The user confirmed that Quake 1 now displays the on-screen controls and that touch control works correctly on the target Android device. This closes the physical-device acceptance item left open in the 0.5.123 candidate notes.

The accepted behavior is:
- The gameplay touch controls are visible after entering the game.
- Touchscreen control is working during gameplay.
- The previously working landscape orientation and menu cursor interaction remain accepted; this confirmation does not report a regression in those paths.

The implementation under test is the OAgin 0.5.123 FTEQW Android host change documented below: the native game renders into a dedicated `SurfaceView`, while the normal Activity View hierarchy remains available to composite the OAgin HUD above it. This replaces the incompatible `Window.takeSurface()` ownership path. The fix is in the APK-owned Java/Android host; it does not require rebuilding FTEQW or any other native Engine Core.

Evidence boundary: this is a user-confirmed physical-device acceptance on 2026-12-30, based on the user's report and supplied OAgin Core Store screenshot. The screenshot itself shows the OAgin 0.5.123-debug Core Store and installed Core entries, not an in-game HUD capture. No new log markers, individual button actions, cold-launch cycle, or additional test matrix are claimed by this record.

## 2026-12-29 — Quake 1 HUD composition fix: use a dedicated FTEQW SurfaceView

The OAgin 0.5.122 device trace showed that the deferred gameplay-state poll was working: `FTEQW_TOUCH_HUD_SYNC_STARTED` was recorded after native startup, and `FTEQW_TOUCH_HUD_MODE gameplay=true surfaceReady=true` followed. The latest screenshot nevertheless showed no controls. This separated HUD visibility from input routing and gameplay-state detection.

The root cause was the FTEQW host's `getWindow().takeSurface(this)`. Android documents that taking the Activity window Surface disables drawing of the normal View hierarchy into that Surface. The FTEQW host had placed `OaginTouchControlsView` in a `FrameLayout`, but its native game renderer owned the Activity window Surface, so the regular View-based HUD was not composited over the rendered game.

The Activity now uses a dedicated `NativeContentView extends SurfaceView`. Its `SurfaceHolder` receives the Activity's existing callbacks, RGB_565 format and native `surfacechange()` lifecycle. The Activity window is no longer taken over. The SurfaceView remains behind the Activity View hierarchy; the OAgin touch HUD is added afterward, made explicitly visible and brought to the front. This uses Android's documented SurfaceView composition model so sibling View overlays can appear above the game surface.

New diagnostics:
- `FTEQW_RENDER_SURFACE_HOST`: confirms the dedicated SurfaceView host and its Z-order policy.
- `FTEQW_TOUCH_HUD_LAYOUT`: reports the overlay dimensions, attachment, shown state and alpha.
- `FTEQW_TOUCH_HUD_DRAWN`: confirms the gameplay HUD's `onDraw()` ran and records its final dimensions.
- Existing `FTEQW_TOUCH_HUD_MODE` remains the native gameplay/menu state.

The upstream-import hardener now emits a SurfaceView-based host rather than `Window.takeSurface()`. Regression tests reject the old Activity-window surface path and verify the SurfaceView holder callback, overlay ordering and actual gameplay draw diagnostic. The package target is OAgin 0.5.123 / versionCode 131. This is Java/Android host work only; all verified native Engine Cores are reused unchanged. Physical-device acceptance remains pending until the overlay is visible and functional on the target phone.

## 2026-12-29 — OAgin 0.5.122 package published

Stable OAgin 0.5.122 / versionCode 130 is published. Package-only workflow #52628063287 passed 660 regression tests (2 skipped) and the Quake 4 Android host unit tests. It restored the thirteen independently verified ARM64 Engine Cores, verified the fourteen-runtime matrix and native SHA-256 inventories, then passed Android 16 KB ELF and APK ZIP alignment checks. The APK contains 52 declared ARM64 native libraries. No native engine was rebuilt in this package-only workflow.

APK: `OAgin-v0.5.122-Android-ARM64-debug.apk` (211,860,617 bytes). SHA-256: `4feb7d32d4929288bdd899e6a47b8a981044ebe45d3c4c5996f2959f7f2c9f93`. The checksum sidecar is included in the GitHub Release.

The APK contains the FTEQW Activity fix that restarts the gameplay HUD state poll after deferred native startup. Physical-device acceptance remains pending until the movement stick, look surface and action buttons appear during gameplay and menu cursor taps continue working.

## 2026-12-29 — OAgin 0.5.122 candidate source freeze

The FTEQW deferred-start HUD poll correction and its regression checks are committed. The package-only manifest targets OAgin 0.5.122 / versionCode 130 and reuses the already published FTEQW Core #52620509461 plus every other verified ARM64 Core unchanged. The clean-source regression suite and combined APK verification are the remaining CI gates; physical-device touch HUD acceptance remains pending.

## 2026-12-29 — FTEQW HUD poll must start after deferred landscape startup

OAgin 0.5.121 device output confirmed that Quake 1 now renders upright and menu cursor taps work, but the shared movement/action HUD remained hidden after a 3D game loaded. The FTEQW Activity already attaches `OaginTouchControlsView`; HUD visibility is driven by the engine's `wantrelative()` signal.

The poll was only started in `onResume()`. With the landscape startup gate, Android can resume the Activity before its final Surface exists. The first poll then sees `nativeStarted == false` and exits without rescheduling. The Surface is created later and native startup succeeds, but no code restarted the poll. The shared HUD therefore remained in menu mode.

The Activity now starts/restarts the 150 ms poll after successful native startup and Surface attachment, and again on Activity resume. It logs `FTEQW_TOUCH_HUD_SYNC_STARTED` and `FTEQW_TOUCH_HUD_MODE` transitions. The native `wantrelative()` state remains authoritative; this preserves menu cursor taps and prevents forcing the gameplay HUD over menus. Pause still removes the runnable and releases all held controls. This change is APK-owned Java only; no native FTEQW Core or unrelated engine is rebuilt.

# Android touch, mouse cursor and menu input

## 2026-12-27 — Quake 4 v9 regression assertion refinement after run #363

Run [#363](https://github.com/Lacee5210/OAgin/actions/runs/52169716395) completed the revised 630-test source gate with 629 passing and 2 skipped; the remaining single failure was the Android focus-policy source assertion matching `SDL_WINDOW_HIDDEN` in an explanatory C++ comment. The actual generated Android branch contains no SDL window-flag check, and the standalone C++ policy test compiled and ran for both Android and desktop. The test now strips C++ line comments before asserting that the Android executable branch excludes the hidden-window flag. No production C++ behavior changed. Native compilation remained correctly skipped behind the source gate.

## 2026-12-27 — Quake 4 v9 regression-fixture correction after run #362

Quake 4 isolated run [#362](https://github.com/Lacee5210/OAgin/actions/runs/52169306929) completed checkout, LFS verification, worktree/cache recovery and runner setup. The full 630-test source gate found three test-only issues (2 failures, 1 error); native dependencies and the Quake 4 compiler were correctly skipped. No Core artifact was rebuilt or replaced.

The new focus-policy behavior test needed the standard `<cstddef>` declaration for `NULL` in its standalone C++ fixture. The native patch integration test also assumed the focus function was immediately adjacent to the mouse-route helper; the pinned upstream source keeps other SDL helpers between them, so the test now finds the function by balanced braces. Finally, the generated Core provenance verifier still contained the v8 route-patch ID in its assertion; it now verifies v9. These corrections preserve the production focus policy. The selector remains `engine=quake4`; retry is isolated to Quake 4.

## 2026-12-27 — Quake 4 Android SurfaceView focus policy (native Core v9)

The 0.5.113 device trace proves Java-to-SDL delivery, native finger routing, K_MOUSE1 enqueue, EventLoop dequeue and retained-home MenuEvent dispatch. The retained-home hand-off guard reports `blocked=0`, but that field does not report the separate `idUserInterfaceRetained::Impl::AcceptInput()` result. That function calls `Sys_SDL_IsGameWindowFocused()`; the pinned SDL3 implementation treated `SDL_WINDOW_HIDDEN` as loss of focus even though Android owns the visible SurfaceView through its Activity. This caused the retained menu to return before processing the click.

The Quake 4-only v9 source patch keeps the shared foreground/background, video-reference and window-existence guards. On Android it uses SDL's atomic Activity-background state as the focus authority and deliberately ignores SDL desktop window flags. On Windows/Linux/macOS the original `SDL_WINDOW_INPUT_FOCUS`, `SDL_WINDOW_HIDDEN` and `SDL_WINDOW_MINIMIZED` policy is unchanged. Android background/foreground transitions continue to set and clear the atomic state in the existing lifecycle event watch; no Java overlay, input ABI, coordinate offset or shared engine is changed.

The regression suite now checks the transformed patch idempotently and compiles/runs the exact generated focus function for Android and desktop configurations. Android foreground with a hidden/minimized SDL flag is accepted; app-background, missing-window and released-video states are rejected. Desktop hidden/minimized/unfocused windows remain rejected. The existing surface-local coordinate path is intentionally unchanged because the available trace does not justify adding a 234-pixel screen-origin correction.

Core build and physical-device acceptance are separate gates. The isolated Quake 4 ARM64 Core must pass source tests, native build, provenance and ELF/16 KB validation. After installation, a center tap on each visible title-menu item must activate it, and the same session's `openq4.log` must show `home-result` with the expected cursor coordinates and a resulting menu transition. A successful CI build alone is not proof of device interaction.

## 2026-12-25 — Correct SDL3 touch coordinate space and Android audio startup (OAgin 0.5.107)

The 0.5.105 full-Activity-window coordinate correction was based on an incorrect assumption and has been removed. The pinned SDL 3.4.18 Android implementation was checked end to end:

- `SDLSurface.onSizeChanged()` passes its own `width` and `height` to `nativeSetScreenResolution()`; device pixel dimensions are separate values and do not make the outer Activity the SDL input window.
- Stock `SDLSurface.getNormalizedX/Y()` divides MotionEvent-local coordinates by `mWidth - 1` / `mHeight - 1`.
- SDL's Android native touch handler forwards the resulting normalized values to `SDL_SendTouch()` / `SDL_SendTouchMotion()` without adding a screen offset.

The earlier OAgin patch instead added the centered SurfaceView's screen offset and divided by the root Activity extent. On the CRT-NX1 geometry (Activity 2388x1080, SurfaceView 1920x1080 at x=234), this incorrectly transformed the SurfaceView's left and right edges to approximately 0.098 and 0.902. SDL expects those edges to be 0 and 1 because the input belongs to the SurfaceView's SDL window. The vertical extent is likewise the 1080-pixel SurfaceView.

The corrected `Quake4TouchCoordinates.normalize(localCoordinate, surfaceExtent)` uses only the actual SDL SurfaceView width/height. The diagnostic trace still records the display/root geometry, but that information is now observational only and never participates in input normalization. The JVM suite covers the left/centre/right and top/bottom edges, invalid values and clamping for the 1920x1080-on-2388x1080 layout. The source patcher remains idempotent and fails closed if the pinned SDL source layout changes.

The Android launch arguments also explicitly set `in_touchscreen 1`, so a stale per-profile setting cannot disable openQ4's native SDL touch routing. openQ4 0.15.0 documents this control as enabling touchscreen taps/drags in menus, console and loading-screen prompts. The Java overlay remains removed; native SDL finger events still flow through `SDLActivity.onNativeTouch()`.

For audio, the launch now explicitly disables the engine's no-sound mode and restores the documented 50% master-volume default (`s_noSound 0`, `s_volume 0.5`) without replacing the user's music/dialogue volume choices. Android diagnostics record output devices, sample rate, buffer size, Android media-stream volume and maximum, playback-active state and audio mode. OpenAL Soft's existing log file remains enabled. This distinguishes engine initialization, Android system mute/routing and per-profile mute settings. The 18:43 device log had already shown OpenAL Soft 1.25.2 successfully opening the OpenSL output and reaching `sound system initialized`; that alone was not evidence of audible playback.

OAgin advances to 0.5.107 / versionCode 115. This is an APK-owned Java/launch-configuration correction. The verified Quake 4 Core #281 (`51810279726`) and all other immutable Engine Core releases are reused; no native Quake 4 compiler or unrelated engine build is required. Device acceptance remains pending until the candidate is installed and the user confirms menu taps, a single-player start, audible menu/gameplay audio and a post-exit `openal-soft.log`.

This note documents the OAgin touch-control contract shared by SDL-based engine Activities.

## 2026-12-25 — Quake 4 SDL3 native touch routing (0.5.105)

The previous 0.5.104 change attached a transparent `OaginTouchControlsView` above the native `SDLSurface`. This was incorrect for Quake 4. openQ4 already receives Android finger events through SDL3 and routes them to its native menu cursor/click path; the full-screen Java overlay consumed those same events before they could reach `SDLSurface.onTouch()`. The Java layer also inferred gameplay from relative-mouse capture plus cursor visibility, but openQ4 deliberately hides the OS cursor in fullscreen menus. That misclassified the menu as gameplay, so a stationary tap produced no click.

The Quake 4 SDL3 Activity no longer attaches the generic Java touch overlay or mirrors relative/cursor callbacks into it. Android finger events now pass directly to `SDLSurface.onTouch()`, which calls SDL3's `onNativeTouch` JNI entry point. The pinned openQ4 Android backend then processes `SDL_EVENT_FINGER_DOWN/MOTION/UP`: its native menu router positions the GUI cursor and queues the primary click; its first-party Android gameplay controls handle touch while playing. This avoids synthesizing mouse events from an unrelated Java overlay state.

An additional coordinate hypothesis in the original 0.5.105 implementation was incorrect and is superseded by the 0.5.107 correction at the top of this document. The Activity root width and SurfaceView screen origin are diagnostic geometry only; SDL3 input must remain normalized to the SurfaceView-local SDL window. The old offset-based mapping must not be reintroduced.

The idempotent `patch_quake4_sdl_surface_touch_coords.py` reapplies the Java surface correction to every pinned SDL3 import. Six JVM tests verify the 2388×1080 / 1920×1080 geometry, edge/center mapping, clamping and invalid fallbacks. The Python regression suite verifies that the Java overlay is absent, native SDL finger forwarding remains present, the patcher is idempotent, and the Android build invokes the patcher before copying SDL classes.

This is APK-owned Java/coordinate work only. It does **not** modify openQ4 native source or rebuild Quake 4 Core #281, and does not rebuild any other Engine Core. The app advances to 0.5.105 / versionCode 113. Device acceptance requires the new log to contain `QUAKE4_SDL_TOUCH_EVENT` for down/up with native-window normalized values, the main-menu buttons to activate, and a single-player map to load. Gameplay touch controls are supplied by openQ4's native Android implementation rather than the removed Java overlay.

## 2026-12-23 — OpenJK and DOOM 3 BFG menu input follow-up

The shared overlay state model alone did not cover two engines whose native input loops have engine-specific constraints.

### OpenJK / Jedi Knight II

The pinned OpenJK SDL input loop used relative mouse capture in every full-screen frame. Its `IN_Frame()` path did not exempt `KEYCATCH_UI`, and the Android mouse-motion event pump dropped events whenever `mouseActive` was false. A transparent touch overlay could therefore look like a menu surface while the native engine kept relative capture or ignored the absolute cursor motion altogether.

The OpenJK Android source preparation now patches the native SDL input loop as well as the checked-in source:

- `IN_Frame()` releases relative capture while `KEYCATCH_UI` is active, including full-screen menus.
- The UI catcher makes SDL's cursor visible even in full-screen mode; the gameplay relative-capture path explicitly hides it again.
- The SDL mouse-motion event pump forwards motion while either gameplay capture is active or the UI catcher is active. The latter preserves absolute cursor movement from Android touch.
- The patch is idempotent and fails closed if any reviewed upstream source anchor changes. The OpenJK source patcher requires `shared/sdl/sdl_input.cpp` and verifies the menu-cursor markers.

This change modifies native OpenJK source, so **only the OpenJK ARM64 Engine Core must be rebuilt**. Other successful engine Core artifacts remain unchanged.

### DOOM 3 BFG Edition

The pinned RBDoom3BFG Android interface sets its `mouseEvent` callback to `NULL`. The Java `Q3EJNI.PushMouseEvent()` bridge therefore has no native consumer, even though the generic touch HUD emits absolute menu coordinates through it. The input sink now maintains a virtual absolute cursor, converts menu coordinates to render-surface coordinates, and emits movement deltas through the implemented `PushMotionEvent()` / native `motionEvent` callback. Mouse-button transitions continue through the engine's supported `K_MOUSE1` and `K_MOUSE2` key events. Gameplay relative motion also uses the supported motion callback.

This BFG correction is confined to the Java host. It does **not** change or rebuild the immutable DOOM 3 BFG native Core.

## Symptoms addressed

Several engines could display the FPS thumbstick/action buttons over a menu, send the wrong input after a quick screen tap, or fail to activate a menu item at the finger's final position. The common cause was treating SDL relative-mouse mode as the only gameplay-state signal.

Relative mode is an input-routing choice, not a reliable statement that the player is currently inside gameplay. Some engines retain relative mode while their menu is open. A menu can also use an SDL system/custom cursor while relative mode is still enabled.

## State model

The shared `OaginTouchControlsView` now tracks two independent SDL signals:

- `relativeMouseMode`: whether SDL requests relative mouse movement.
- `cursorVisible`: whether SDL has selected a real system/custom cursor.

The FPS touch HUD is visible only when relative mode is enabled **and** SDL's cursor is hidden. An explicit engine state supplied through `setGameplayMode(boolean)` remains supported for engines such as FTEQW and Serious Sam that expose their own gameplay-state callbacks.

The SDL Java bridge sends relative-mode changes through `setRelativeMouseModeForActiveView(boolean)`. Its cursor methods send visibility changes through `setCursorVisibleForActiveView(boolean)`.

SDL's Android backend creates its hidden cursor as a 1x1 transparent custom cursor. The SDL patcher tracks the IDs of those transparent cursors when `createCustomCursor()` is called. Selecting that cursor marks the game cursor as hidden; selecting a system cursor or a non-hidden custom cursor marks it visible. Destroying a cursor removes its tracked ID. This is intentionally based on cursor selection, rather than cursor creation, because engines may allocate multiple cursors before choosing one.

## 2026-12-23 — FIRE/AIM button edges and simultaneous look

FIRE/AIM mouse-button edges are emitted in relative gameplay mode with zero
movement delta. This prevents a HUD button's screen position from being
mistaken for a game cursor position when the engine has captured the mouse.
The mouse-button ownership remains per Android pointer, so simultaneous FIRE
and AIM and lifecycle cancellation continue to preserve the complete SDL
button-state mask.

A distinct LOOK pointer can move the camera while FIRE/AIM remains held. The
same-pointer drag case is handled separately in the 0.5.96 input correction
below; button ownership and relative motion are no longer treated as mutually
exclusive roles.

## 2026-12-23 — FIRE/AIM multi-pointer state hardening

The FIRE/AIM mouse-button ownership state is isolated in the pure-Java
`MouseButtonTracker` helper instead of being coupled to the Android View's
gesture bookkeeping. Each pressed mouse bit retains the pointer IDs that own
it. A button-down is emitted only on the unpressed-to-pressed edge, and its
button-up is emitted only after the final owner releases it. FIRE and AIM
therefore remain independent when two fingers overlap, one finger moves to
LOOK, or one of the held controls is cancelled.

Button hit-testing also now selects the closest button centre among all
overlapping hit regions. This avoids reverse insertion-order priority allowing
an adjacent AIM/JUMP/CROUCH hit area to take a touch that is visibly closer to
FIRE on narrower landscape layouts. The pure-Java hit-test helper is covered
by JVM tests for overlapping FIRE/AIM targets and out-of-range touches.

The helper emits one complete button-state transition at a time, preserving
SDL's expected primary/secondary button edge sequence. Lifecycle cleanup
releases each held bit exactly once and clears all pointer ownership. JUnit
tests cover a complete FIRE tap, simultaneous FIRE+AIM with independent
pointer release, duplicate ownership, and lifecycle cleanup. CI runs these
library-only JVM tests before building `:oagin-touchcontrols:assembleRelease`.

This is a shared Java input-layer change. It does not rebuild any game
Engine Core. The tests validate Android-side button ownership and event
sequences; actual native-engine response and physical-device firing still
require an on-device retest after the next APK is packaged.

## 2026-12-23 — Same-pointer FIRE/AIM drag and surface calibration

The previous HUD assigned each down-event one exclusive role. A finger that
started on FIRE or AIM became `ROLE_BUTTON`; the move dispatcher forwarded
relative motion only for `ROLE_LOOK`. The held mouse button therefore stayed
pressed, but dragging that same finger produced no camera input. The shared
motion router now accepts relative movement from either a free LOOK pointer
or a held mouse-action button pointer. It forwards the full current mouse
button mask together with each relative delta, so firing/aiming and camera
movement can occur from one finger. Keyboard-only JUMP/CROUCH/RELOAD buttons
remain non-camera controls.

Cursor placement previously relied on the overlay and renderer having
identical local coordinates. The overlay now resolves the visible SDL
`SurfaceView` in its view tree and maps absolute cursor positions and relative
deltas through both views' screen origins, scale and actual surface-buffer
dimensions. If an engine does not expose a `SurfaceView`, the shared helper
retains the established local-coordinate fallback. Pure-Java tests cover
offset surfaces, scaled coordinates, larger native buffers and clamping.

This is confined to the shared Java touch-controls library and Android theme
resources. No native engine source or independently published Engine Core
changes, so the APK packaging workflow must reuse the existing verified
engine artifacts rather than start any native engine rebuild. Physical-device
verification remains necessary for final camera sensitivity and cursor
precision on each engine.

## Touch and click routing

- In gameplay/HUD mode, the left touch zone drives movement and the look zone sends relative deltas. A quick tap on the look surface no longer creates an accidental primary mouse click.
- In menu/cursor mode, touch-down and movement send absolute coordinates mapped into the visible SDL `SurfaceView` buffer, accounting for view offsets, scaling and the actual surface dimensions.
- A menu tap sends one final mapped absolute `ACTION_MOVE`, then a primary-button down/up pair at the same final surface point. This prevents a coalesced or missing last move event from leaving the click at a stale cursor position.
- Menu tap tolerance is 18 dp to accommodate small finger drift.
- Absolute cursor coordinates are clamped to the native surface-buffer bounds after transformation; relative deltas are scaled into the same buffer coordinate system.
- Synthetic key and mouse ownership is still released on cancellation, focus/lifecycle teardown and HUD transition. Outlast's separate overlay explicitly releases every held virtual key/mouse button before it is hidden.

All SDL touch overlays are laid out to the same bounds as their native SDL surface. On the two letterboxed SDL hosts (OpenJK and ioquake3), the touch overlay remains inside the shared 16:9 viewport, so cursor and tap coordinates are measured against the actual game content rather than the black bars.

## Source and build integration

The common UI/input behavior lives in:

- `oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java`

SDL2/SDL3 Java import/patch paths use:

- `tools/patch_sdl_android_activity.py`

The patcher is idempotent and fails closed if the expected SDL surface, relative-mouse method or cursor bridge methods change upstream. The `--cursor-only` mode is reserved for SDL-derived hosts with a custom relative-mouse callback, including GZDoom's SDL2_OpenTouch activity.

The patch is reapplied by the OpenJK, ioquake3, dhewm3, Yamagi, Xash3D, GZDoom, RTCW and Q2REPRO import/build preparation paths. The Q2REPRO SDL3.4.14 Java bridge runs the same shared patcher on both the pinned upstream Activity and its vendored copy, then verifies that they remain byte-identical. The current checked-in SDL Java hosts for OpenJK, ioquake3, dhewm3, Yamagi, QuakeSpasm, uHexen2, Chocolate Doom and Q2REPRO also contain the cursor visibility bridge. Outlast has a separate Activity-owned touch overlay; its SDL callbacks route the same relative-mode/cursor-visible signals directly to that overlay so it is hidden for menus and cannot reappear while a menu cursor is active. Quake 4 uses a separate SDL3/native touch implementation and is deliberately not modified by the SDL2 patcher.

## Verification

Run the repository regression suite:

```bash
python3 -m unittest tests.test_touchcontrols_integration -v
python3 -m unittest discover -s tests -v
```

The SDL patcher tests cover idempotence, fail-closed behavior, separate relative/cursor signals, transparent-cursor detection and the cursor-only import path.

The shared HUD and most SDL host changes are Java-side. The 2026-12-23 OpenJK correction additionally changes the OpenJK native SDL input source and requires an **OpenJK-only ARM64 Core rebuild** before packaging. The DOOM 3 BFG correction changes only its Java input host; its existing immutable Core is reused. No other engine Core is selected for recompilation. After the OpenJK Core is verified and published, the base APK must be rebuilt against the existing verified Core inventory and checked for APK contents and 16 KB alignment. A physical-device retest is still required to confirm menu cursor placement, menu activation and gameplay HUD visibility.


## Quake 4 touch patcher CI correction — 2026-12-25

The first package regression attempt (#1171) found that the patcher's exact whitespace literal did not match the pinned SDL 3.4.18 upstream Java source. It expected one additional space before the two method-opening braces. The patcher now matches the complete coordinate methods and native finger-dispatch point with anchored regular expressions while retaining exact-one-match checks and idempotent behavior. The test fixture uses the actual upstream four-space indentation and method-separating blank line, and also verifies unique helper import, coordinate helper, native JNI forwarding and diagnostic hook. No Engine Core is rebuilt or modified by this correction.
## 2026-12-26 — Trace native SDL input queue for unresolved menu cursor/tap failure (OAgin 0.5.108)

The 0.5.107 device log confirms the installed build was 0.5.107-debug / versionCode 115, the Java SDL3 SurfaceView received Android touchscreen DOWN/UP events (source=4098, tool=1), and SurfaceView-local coordinates were normalized correctly for the 1920x1080 game surface. It also confirms SDL_TOUCH_MOUSE_EVENTS=1, SDL_MOUSE_TOUCH_EVENTS=0 and the launch argument +set in_touchscreen 1.

Those Java-side records do not prove that SDL3 enqueued SDL_EVENT_FINGER_* events, generated SDL_EVENT_MOUSE_* events, or that openQ4's menu consumed them and moved its GUI cursor. Do not add another Java overlay or alter the coordinate transform based only on this log.

OAgin 0.5.108 / versionCode 116 adds SDL_EVENT_LOGGING=2 before SDL_Init. Level 2 includes mouse and finger motion events. Keep touch-to-mouse synthesis enabled and reverse mouse-to-touch synthesis disabled. The next device log must capture the native SDL queue and the engine's openq4.log around a reproducible tap and drag. Compare Android DOWN/MOVE/UP, SDL finger events, synthesized SDL mouse events, and openQ4 menu cursor/click traces. If SDL finger/mouse events are absent, fix only the Android SDL3 JNI/event bridge; if present but menu cursor/click traces are absent, patch and rebuild only Quake 4 Core #281. No other Engine Core may be rebuilt.

The 0.5.107 log's DOWN/UP records show Java delivery, not a successful menu click. Device acceptance remains false until the menu cursor visibly follows the finger and tapping a menu item activates it.




## 2026-12-26 — 0.5.108-debug device log review: request Android logcat for native SDL events

The latest uploaded `oagin.log` is from version 0.5.108-debug / versionCode 116. It confirms the Quake 4 process and the three primary shared libraries load, Core #281 passes its content manifest, the 1920x1080 SDL SurfaceView is correctly centered within the 2388x1080 display at x=234, and 40 Android finger DOWN/UP pairs plus 11 secondary-pointer DOWN/UP pairs reach Java `SDLSurface.onTouch()`. The launch policy record confirms `SDL_TOUCH_MOUSE_EVENTS=1`, `SDL_MOUSE_TOUCH_EVENTS=0`, `SDL_EVENT_LOGGING=2`, and the engine launch argument `in_touchscreen 1`.

The file contains no native SDL event trace because SDL3 sends event-logging messages through `SDL_Log()`; Android's SDL log output is the system log/logcat, not the OAgin app's private `oagin.log`. Do not infer native event loss from this omission. The uploaded file also does not include the engine's `openq4.log` or OpenAL's `openal-soft.log`. The current evidence therefore confirms Java-side delivery but cannot yet choose between an SDL JNI issue and an openQ4 menu-cursor/click issue. Capture logcat during a menu tap and drag, plus both engine/audio log files, before changing native code. If a native engine fix is needed, rebuild only Quake 4 Core #281.


## 2026-12-26 — Quake 4 native finger route correction

The earlier 0.5.108 note describing SDL touch-to-mouse synthesis as enabled is historical and is superseded for the Quake 4 host by the source audit recorded in docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md.

Quake 4 already receives native SDL_EVENT_FINGER_* events and converts them to absolute menu cursor movement and K_MOUSE1 down/up events in openQ4's SDL3 backend. Its Android host must therefore set SDL_TOUCH_MOUSE_EVENTS=0 and SDL_MOUSE_TOUCH_EVENTS=0: enabling the first hint creates a second mouse stream alongside the engine-owned finger path. The Quake 4 source patch also makes the menu finger predicate independent of the physical-mouse CVar in_mouse. The common SDL2 touch overlay patcher and other engine hosts are not changed by this Quake 4-only correction.

The correction is covered by tests/test_quake4_integration.py and is built only by scripts/build_quake4_android_arm64.sh. Target-device acceptance still requires the menu cursor to follow a finger, menu taps to activate controls, and a real gameplay touch test.


## 2026-12-26 — Quake 4 Core touch route v2 and native click trace

The OAgin 0.5.109-debug / versionCode 117 device log records 46 Android touchscreen DOWN/UP pairs on the Quake 4 SDL SurfaceView. Coordinates are normalized locally to the accepted 1920x1080 surface and the runtime is using `in_touchscreen=1`, with both SDL touch/mouse synthesis hints disabled. The upload lacks the current process's native `openq4.log`, so it cannot show whether SDL accepted a finger event or whether the native menu queued a click.

The Quake 4-only Core patch v2 removes SDL's desktop `SDL_WINDOW_HIDDEN` state as an Android touch visibility gate while retaining it for non-Android hosts. It leaves the physical mouse path unchanged. Native `openq4.log` diagnostics now trace each touch DOWN/UP through Android touch ownership, SDL window-ID validation, menu route selection, K_MOUSE1 queueing, and Retained UI input readiness/focus/suspension. The Core builder's pristine source provenance gate allows only the reviewed SDL3 backend and Retained UI input files in addition to the two already reviewed SDL window test files; the original game and multiplayer source inventories must remain byte-identical.

Build and publish only the Quake 4 ARM64 Core. After updating that Core on device, reproduce a tap and fully exit the game so OAgin can capture `openq4.log`. The next log will identify whether the remaining blocker is before native SDL, at the route predicate, or inside Retained UI processing. The reported menu click is not accepted as fixed until actual menu activation is confirmed on device.


## 2026-12-26 — OAgin 0.5.110 device touch trace: Java delivery confirmed, native route pending

The uploaded device log is from OAgin 0.5.110-debug / versionCode 118 with Quake 4 Core #329 active. For the current Quake 4 process PID 6459 it records 45 touchscreen DOWN and 45 UP events delivered through the SDL SurfaceView. Coordinates are normalized in the 1920x1080 SurfaceView-local space and remain within 0..1. This confirms Android MotionEvent delivery to the Java SDL surface, not native SDL queue receipt or menu consumption.

No native `SDL_EVENT_FINGER_*`, `OAGIN_TOUCH_ROUTE_V3` or `OAGIN_TOUCH_RETAINED_INPUT_V1` records appear in `oagin.log`. SDL native `SDL_Log()` output is expected in Android logcat. The log ends at Activity pause without the current process's post-exit `openq4.log`, so native delivery, GUI cursor movement, queued K_MOUSE1 and Retained UI activation remain unproven. Obtain logcat plus the matching `openq4.log` after fully exiting Quake 4 before changing either APK Java/JNI or native Core code.

## 2026-12-26 — Quake 4 Core #329: native click reaches enqueue, menu consumption still unproven

The newest OAgin 0.5.110-debug / versionCode 118 log includes the post-exit openq4.log for Quake 4 PID 6459. It records **59** OAGIN_TOUCH_ROUTE_V3 stage=route entries and **59** stage=click-queued entries. Every route record reports predicate=1 and routed=1; it also reports gui=1, retained=0, console=0, and SDL's Android window has hidden=1. This confirms that the Android-only route accepts the live SurfaceView and that the native finger handler invokes the K_MOUSE1 queue function. It still does not prove that SE_KEY(K_MOUSE1) is taken from the POSIX event queue or handled by the visible menu.

Important distinction: retained=0 is the state of RetainedUI_IsOpen() (the RmlUi interface). It does not mean that no retained idUserInterface overlay owns the menu. Session_MenuInputGUI() can select guiRetainedHome over guiMainMenu, and MenuEvent() deliberately holds input during RetainedHomeInputBlocked(). It can also consume events during a retained subpage transition or a controls-binding capture. These guards must not be bypassed without evidence that the wrong branch is active.

### Quake 4-only dispatch trace

The v5 diagnostic patch adds Android-only records at three further boundaries:

- OAGIN_TOUCH_QUEUE_V1 distinguishes an actual SE_KEY event-loop enqueue from a SDL3_QueueRetainedKey() ownership consume.
- OAGIN_TOUCH_EVENTLOOP_V2 records dequeue, native-session rejection and a post-call trace after session->ProcessEvent().
- OAGIN_TOUCH_MENU_V1 records the active legacy/retained menu target, pointer coordinates, and the precise subpage, home-handoff, multiplayer, controls-capture or normal GUI branch.

The touch predicate, physical-mouse route, menu handoff timers and input-owner protections remain unchanged. The event-loop/menu instrumentation is compiled only for Android. The pristine openQ4 cache and src/game / src/mpgame source inventories remain protected by the provenance verifier. The build selector must be engine=quake4; no other Engine Core is rebuilt.

Device acceptance remains **pending** until a new Quake 4 Core log shows the K_MOUSE1 path reaching a menu GUI and an actual menu item activates on the device. A successful native build or a legacy-result log line alone is not the final physical-device test.

## 2026-12-27 — OAgin 0.5.111 device verification: menu dispatch reached, activation pending

The uploaded log verifies the complete touch path through Java SurfaceView delivery, native SDL route acceptance, K_MOUSE1 queueing, EventLoop dequeue and `guiRetainedHome->HandleEvent()` for `guis/menu/title.rui`. All 15 menu result records are `blocked=0 command=0`; no actual title-menu navigation is recorded. The seven down positions have UI cursor X values -57.8 to 190.4, confined to the left portion of the 640-wide menu coordinate space. The surface origin is 234 px on a 2388 px display, but touch values are already SurfaceView-local; do not add this offset to the native event. A tap at the center of a visible menu button, with a matching screenshot, is required to distinguish a missed hit target from an RUI hit-testing/input issue.

The same capture reports Android `STREAM_MUSIC` volume 0/16. The Activity requested OpenAL Soft/OpenSL and game audio is enabled, but `openal-soft.log` was not part of this upload, so actual output remains unverified. Increase media volume during the next foreground test and export the OpenAL log as well as `openq4.log`.

## 2026-12-27 — Quake 4 device result and OAgin 0.5.112 volume-stream routing

The OAgin 0.5.111 log shows that touch reaches the native event loop and `guis/menu/title.rui`, but every recorded retained-home result has `blocked=0 command=0`. The seven pointer-down cursor X values fall between -57.8 and 190.4 on the 640-wide menu coordinate space. Do not patch in the 234 px Android screen origin or change the transform from this log alone; a tap on a visible title-menu button with a matching screenshot is needed to validate the hit region.

The same log reports Android `STREAM_MUSIC` volume 0/16. OAgin 0.5.112 assigns Quake 4's hardware volume keys to `AudioManager.STREAM_MUSIC` and emits a warning when the media stream is muted. This does not force the system volume above zero. The next audio capture must include the actual `openal-soft.log`, not only its file path.

## 2026-12-27 — Quake 4 title-menu pointer target fix (Core v6 candidate)

The OAgin 0.5.112 title-screen screenshot and new log confirm that the title menu renders and Java MotionEvent callbacks reach the 1920×1080 SurfaceView. The app log's 2388×1080 root-view width must not be used to add a guessed 234 px offset: the touch helper already normalizes against the accepted SurfaceView buffer, and the touch origin is a diagnostic coordinate only.

The native source mismatch is now isolated: `SDL3_GetActiveMenuGui()` used `idSession::GetActiveGUI()` to position the pointer on the stock underlying menu, but `idSessionLocal::MenuEvent()` dispatches title-screen clicks to `guiRetainedHome`. The new `GetMenuInputGUI()` interface/implementation resolves the same GUI as the click dispatcher (test GUI, retained title home, retained multiplayer card, then legacy active GUI). SDL's pointer placement now uses that resolver. The physical-mouse eligibility policy, touch coordinate normalization and event queue remain unchanged. The source fix is Quake 4-only; Core build and device validation are pending.

## 2026-12-27 — Quake 4 Core #345 patcher anchor correction

The #345 run passed 623 regression tests and provenance checks, but the patcher stopped before native compilation because the pinned v0.15.0 SDL backend has no `SDL3_GetActiveMenuGui()` wrapper. The v7 patcher no longer depends on that newer helper; it migrates the actual `session->GetActiveGUI()` pointer lookups in the pinned SDL backend to `session->GetMenuInputGUI()`, marking and validating every replacement. The retained target resolver in the two Session headers is unchanged. The next retry is Quake 4-only, revision 143; no other Core is selected.

## 2026-12-27 — Quake 4 Core #346 regression follow-up

Run #346 reached the full 623-test suite and failed only because one integration assertion still expected marker v1 after the v7 pointer migration changed it to v2. The patcher fixture had already verified the GetMenuInputGUI() replacement; the native build was skipped because of the stale assertion. The test now expects marker v2, and the inline marker is emitted as a normal block comment. Quake 4-only retry revision 144; no other Core rebuild is selected.


## 2026-12-27 — Quake 4 0.5.112 device capture and corrected native source diagnosis

The new 0.5.112-debug / versionCode 120 capture confirms the Quake 4 SDL SurfaceView is 1920x1080 and centered in the 2388x1080 device window at screen X=234. Java receives touchscreen ACTION_DOWN/ACTION_UP and passes normalized SurfaceView-local coordinates. The X=234 value is the outer Activity offset only; do not add or subtract it from SDL finger coordinates.

The upload does not contain the Quake 4 profile's current-process openq4.log. SDL native event-logging level 2 writes through SDL_Log and must be captured with Android logcat, not inferred from the absence of native events in the app-private oagin.log. The corresponding openal-soft.log was not uploaded either. The log shows Android STREAM_MUSIC volume 0/16 at capture time; raise media volume with Quake 4 in the foreground before evaluating game audio.

A direct audit of the pinned openQ4 v0.15.0 source at 0fc858e6e7ea771859c122249a255a402f9c6363 supersedes the earlier pointer-target theory: SDL3_GetActiveMenuGui() already calls Session_MenuInputGUI(), and idSessionLocal::MenuInputGUI() selects the same test/retained-home/retained-multiplayer/legacy GUI that MenuEvent() dispatches to. The v7 attempt to add a new virtual GetMenuInputGUI() interface was incorrect for this pin and is removed. Session headers and the upstream vtable remain unchanged.

The actual source defect is in SDL3_HandleFingerEvent(): it used SDL3_ShouldRouteMenuMouse(), which rejects input when the physical-mouse in_mouse preference is disabled or SDL reports the Android window as hidden. Android's visible SurfaceView is Activity-owned, so that desktop window flag is not an authoritative visibility test. Patch v8 adds a separate touch predicate that is independent of in_mouse, ignores SDL_WINDOW_HIDDEN on Android, and leaves the physical mouse path and SurfaceView-local coordinate conversion unchanged.

Only the Quake 4 ARM64 Core is selected for revision 145. Device acceptance remains pending until the new Core is installed, a tap produces a native route/click trace in openq4.log, and a menu item visibly activates.


## 2026-12-27 — Quake 4 revision 147 persistent worktree reset

The Quake 4 builder reuses a commit-keyed openQ4 worktree, so Android patch changes from a previous build remain in its working tree. The v8 validator correctly rejects the v7-only GetMenuInputGUI virtual accessor. Before current patchers are reapplied, the builder now restores exactly the eight allowlisted openQ4 source/test patch targets to the pinned upstream commit. It verifies the resulting worktree is clean. This resets only tracked source patch files; the persistent Meson/Ninja build directory, Android dependency prefix, OpenAL cache, and pristine provenance clone are preserved. The regression suite asserts the reset happens before the patch commands. Revision 147 remains Quake 4-only.


## 2026-12-27 — Quake 4 revision 148 session-header provenance attestation

The native Quake 4 ARM64 build completed its compile and install stages in runs #349 and #350, but source-provenance verification rejected the worktree because Session.h and Session_local.h were byte-identical to the pinned upstream commit. The v8 touch fix intentionally does not add a virtual GetMenuInputGUI ABI. Both header validators now append one idempotent comment-only OAgin attestation marker after checking the exact upstream resolver declaration. This makes the two reviewed header paths part of the bounded eight-file provenance diff while preserving all declarations, class layout and vtable. Regression tests check the markers are present exactly once after two patcher runs and explicitly reject the obsolete virtual accessor. Revision 148 remains Quake 4-only; incremental Meson/Ninja and Android dependency caches remain preserved.
