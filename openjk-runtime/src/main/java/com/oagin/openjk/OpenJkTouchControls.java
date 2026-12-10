package com.oagin.openjk;

import android.content.Context;
import android.view.KeyEvent;

import com.oagin.openjk.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

/** OpenJK mapping on the shared OAgin COD-style HUD. */
final class OpenJkTouchControls extends OaginTouchControlsView {
    OpenJkTouchControls(Context context, String gameId) {
        super(context, profile(gameId), new InputSink() {
            @Override public void keyDown(int keyCode) { SDLActivity.onNativeKeyDown(keyCode); }
            @Override public void keyUp(int keyCode) { SDLActivity.onNativeKeyUp(keyCode); }
            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                SDLActivity.onNativeMouse(buttonState, action, x, y, relative);
            }
        });
    }

    private static Config profile(String gameId) {
        boolean multiplayer = "jka-mp".equals(gameId) || "jko-mp".equals(gameId);
        Config c = new Config();
        c.profileId = "jko-mp".equals(gameId) ? "jk2mv-jko-mp" : (multiplayer ? "openjk-jka-mp" : "openjk");
        c.forwardKey = KeyEvent.KEYCODE_W;
        c.backwardKey = KeyEvent.KEYCODE_S;
        c.leftKey = KeyEvent.KEYCODE_A;
        c.rightKey = KeyEvent.KEYCODE_D;
        c.jumpKey = KeyEvent.KEYCODE_SPACE;
        c.useKey = KeyEvent.KEYCODE_F;
        c.crouchKey = KeyEvent.KEYCODE_C;
        c.reloadKey = KeyEvent.KEYCODE_Q;
        c.reloadLabel = "FORCE";
        c.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        c.menuKey = KeyEvent.KEYCODE_ESCAPE;
        c.fireMouseMask = 1;
        c.aimMouseMask = 2;
        c.sensitivity = 1.15f;
        return c;
    }
}
