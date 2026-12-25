# Android touch, mouse cursor and menu input

This note documents the OAgin touch-control contract shared by SDL-based engine Activities.

## 2026-12-25 — Quake 4 SDL3 Activity menu and gameplay touch input

The Quake 4 SDL3 host previously created only the native `SDLSurface`. Its Java Activity did not attach the shared `OaginTouchControlsView`, so the Quake 4 menu had no OAgin-provided absolute cursor + click route. SDL's raw Android finger events were forwarded to native SDL, but openQ4's menu still required mouse-style UI input.

The Quake 4 SDL3 Activity now adds the shared touch view as a full-size sibling above the native SurfaceView inside the same centered 16:9 viewport. It maps:
- menu taps to a final absolute mouse position followed by a primary mouse down/up pair;
- gameplay look to relative mouse deltas;
- movement and virtual action buttons to Android key down/up events;
- FIRE/AIM to mouse-button edges, preserving independent pointer ownership.

The InputSink routes directly through SDL3's existing `onNativeMouse`, `onNativeKeyDown` and `onNativeKeyUp` JNI entry points. The overlay starts in menu mode so the first menu tap works even before openQ4 requests relative capture.

SDL3's Java host now reports successful relative-mouse-mode changes and cursor visibility changes back to the shared touch view. Transparent custom cursors are identified by their pixel alpha and treated as hidden; selected system or visible custom cursors switch the overlay back to menu mode. On Activity pause, OAgin releases every held virtual key and mouse button.

The Quake 4 Android builder reapplies this Java-only patch to the pinned SDL3 import before copying the SDL Activity into the APK module. The patcher is idempotent and fails closed if any reviewed SDL3 source anchor changes. The package workflow runs both `:quake4-runtime:testDebugUnitTest` and `:oagin-touchcontrols:testDebugUnitTest` before restoring Core artifacts.

This is an APK-owned Java/input correction. It does **not** change the openQ4 native source, the Quake 4 Core, or any other engine Core. Quake 4 Core #281 remains the verified immutable artifact. Device acceptance still requires tapping through the main menu, entering a single-player map, and verifying the gameplay joystick, look, FIRE/AIM, JUMP and USE controls on the HONOR CRT-NX1.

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
