package com.oagin.ioquake3;

import android.content.Context;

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
        });
    }

    private static Config profile() {
        Config c = new Config();
        c.profileId = "ioquake3-openarena";
        c.forwardKey = 'w';
        c.backwardKey = 's';
        c.leftKey = 'a';
        c.rightKey = 'd';
        c.jumpKey = 32;
        c.useKey = 'e';
        c.crouchKey = 'c';
        c.reloadKey = ']';
        c.reloadLabel = "NEXT";
        c.sprintKey = 1073742049; // SDLK_LSHIFT
        c.menuKey = 27; // SDLK_ESCAPE
        c.fireMouseMask = 1;
        c.aimMouseMask = 2;
        c.sensitivity = 1.35f;
        return c;
    }
}
