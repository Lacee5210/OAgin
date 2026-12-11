package com.oagin.ioquake3;

import android.content.Context;
import android.view.KeyEvent;

import com.oagin.ioquake3.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

/** ioquake3/OpenArena mapping on the shared OAgin COD-style HUD. */
final class Ioquake3TouchControls extends OaginTouchControlsView {
    Ioquake3TouchControls(Context context) {
        super(context, profile(), new InputSink() {
            @Override public void keyDown(int keyCode) { SDLActivity.onNativeKeyDown(keyCode); }
            @Override public void keyUp(int keyCode) { SDLActivity.onNativeKeyUp(keyCode); }
            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                SDLActivity.onNativeMouse(buttonState, action, x, y, relative);
            }
            @Override public boolean genericMotion(android.view.View view, android.view.MotionEvent event) {
                return SDLActivity.onNativeGenericMotionEvent(view, event);
            }
            @Override public boolean mouseTouch(android.view.View view, android.view.MotionEvent event) {
                return SDLActivity.onNativeMouseTouchEvent(event);
            }
        });
    }

    private static Config profile() {
        Config c = new Config();
        c.profileId = "ioquake3-openarena";
        c.forwardKey = KeyEvent.KEYCODE_W;
        c.backwardKey = KeyEvent.KEYCODE_S;
        c.leftKey = KeyEvent.KEYCODE_A;
        c.rightKey = KeyEvent.KEYCODE_D;
        c.jumpKey = KeyEvent.KEYCODE_SPACE;
        c.useKey = KeyEvent.KEYCODE_E;
        c.crouchKey = KeyEvent.KEYCODE_C;
        c.reloadKey = KeyEvent.KEYCODE_RIGHT_BRACKET;
        c.reloadLabel = "NEXT";
        c.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        c.menuKey = KeyEvent.KEYCODE_ESCAPE;
        c.fireMouseMask = 1;
        c.aimMouseMask = 2;
        c.sensitivity = 1.35f;
        return c;
    }
}
