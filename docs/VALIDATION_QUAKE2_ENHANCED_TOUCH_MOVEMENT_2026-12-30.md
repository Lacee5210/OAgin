# Quake II Enhanced Android touch movement — validation record

Date: 2026-12-30  
Engine: Q2REPRO / Quake II Enhanced  
App target: OAgin 0.5.125 / versionCode 133  
Scope: APK-owned Q2REPRO Android touch profile; no native Core changes

## User-reported issue

After the world renderer became visually correct, the user reported that pushing the left virtual stick straight forward made the player crouch or adopt a crouch-like stance and move unusually slowly. The supplied screenshot shows the left stick pushed to its upper/full-forward region; the separate on-screen CROUCH button is not visually highlighted.

## Root cause established from source

The generic OaginTouchControlsView.updateStick() sends the configured forward key while ny < -STICK_DEAD_ZONE. It also sends the configured sprint key when ny < -0.78f and sprintOnFullForward is enabled. The generic default is:
- sprintOnFullForward = true
- sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT

That means a fully-forward joystick gesture emits W and Shift.

In the pinned Q2REPRO source revision d9b759715e798cdba37200998607152480231850, src/client/input.c initializes cl_run to 1. Its movement speed code uses:

```c
if ((in_speed.state & 1) ^ cl_run->integer) {
    Vector2Scale(move, 2, move);
}
```

With cl_run=1, holding the +speed key (Shift in the normal Q2 keyboard configuration) switches the movement multiplier from run to normal walking speed. This confirms why the shared generic "auto-sprint" key is wrong for this engine's default run policy. It is the only additional key emitted by the full-forward stick condition; W remains the forward key. The source evidence directly proves the slow-walk cause. The exact visual crouch pose may additionally depend on the target user's Quake II Enhanced key binding, so it remains subject to device retest.

## Implemented correction

In Q2ReproActivity.attachTouchControls(), only for profile q2repro-enhanced:
- config.forwardKey = KEYCODE_W remains unchanged.
- config.crouchKey = KEYCODE_C remains unchanged.
- config.sprintOnFullForward = false disables the generic auto-Shift threshold.
- config.sprintKey = 0 makes accidental sprint-key injection impossible for this profile.
- A startup log marker reports autoSprint=false shiftInjection=disabled.

No shared touch-control behavior changes. All other engine profiles retain their current settings. The Android touch Crouch button remains a separate C-key action.

## Build isolation

- App version: 0.5.125 / versionCode 133.
- Build mode: engine=package.
- Q2REPRO ARM64 Core: reused unchanged.
- All other Engine Cores: reused unchanged.
- Native engine compilation: none selected.

## Device acceptance checklist

Pending installation of OAgin 0.5.125:
- [ ] Push the left stick fully forward: the player moves forward at the configured normal run speed, with no unwanted slow-walk.
- [ ] The player does not enter a crouch/crouch-like pose from forward movement alone.
- [ ] The separate CROUCH button still crouches while held and releases correctly.
- [ ] W/A/S/D movement and diagonal movement remain correct.
- [ ] Jump, use, reload, fire and aim remain functional.
- [ ] OAgin log contains Q2REPRO touch profile ready with autoSprint=false shiftInjection=disabled.

The source-level tests do not replace this physical-device acceptance. If the character still crouches after Shift injection is disabled, capture a fresh Q2REPRO oagin.log and inspect the target user's active remaster bindings before changing the Crouch key mapping.
