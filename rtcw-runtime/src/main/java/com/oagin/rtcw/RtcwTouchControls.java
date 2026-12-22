package com.oagin.rtcw;

import android.content.Context;
import android.view.KeyEvent;

import com.oagin.rtcw.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

/** Initial OAgin FPS touch mapping for the RTCW single-player campaign. */
final class RtcwTouchControls extends OaginTouchControlsView {
    RtcwTouchControls(Context context) {
        super(context, profile(), new InputSink() {
            @Override public void keyDown(int keyCode) { SDLActivity.onNativeKeyDown(keyCode); }
            @Override public void keyUp(int keyCode) { SDLActivity.onNativeKeyUp(keyCode); }
            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                SDLActivity.onNativeMouse(buttonState, action, x, y, relative);
            }
        });
    }

    private static Config profile() {
        Config config = new Config();
        config.profileId = "rtcw";
        config.forwardKey = KeyEvent.KEYCODE_W;
        config.backwardKey = KeyEvent.KEYCODE_S;
        config.leftKey = KeyEvent.KEYCODE_A;
        config.rightKey = KeyEvent.KEYCODE_D;
        config.jumpKey = KeyEvent.KEYCODE_SPACE;
        config.useKey = KeyEvent.KEYCODE_F;
        config.crouchKey = KeyEvent.KEYCODE_C;
        config.reloadKey = KeyEvent.KEYCODE_R;
        config.reloadLabel = "RELOAD";
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.fireMouseMask = 1;
        config.aimMouseMask = 2;
        config.sensitivity = 1.15f;
        return config;
    }
}