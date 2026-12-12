package com.oagin.uhexen2;

import android.os.Bundle;
import android.view.KeyEvent;
import android.view.ViewGroup;

import com.oagin.touchcontrols.OaginTouchControlsView;
import com.oagin.uhexen2.sdl.SDLActivity;

import java.io.File;

/** SDL host for the Hammer of Thyrion Hexen II software-renderer client. */
public final class UHexen2Activity extends SDLActivity {
    public static final String EXTRA_ARGUMENTS = "com.oagin.uhexen2.extra.ARGUMENTS";
    private OaginTouchControlsView touchControls;

    @Override protected String[] getLibraries() { return new String[] {"H2SL", "uhexen2"}; }

    /** Resolve the engine by its unique SONAME when APK libraries are not extracted. */
    @Override protected String getMainSharedObject() {
        File extracted = new File(getApplicationInfo().nativeLibraryDir, "libuhexen2.so");
        return extracted.isFile() ? extracted.getAbsolutePath() : "libuhexen2.so";
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 32) return new String[0];
        String[] safe = supplied.clone();
        for (String value : safe) {
            if (value == null || value.length() > 4096 || value.indexOf('\0') >= 0) return new String[0];
        }
        return safe;
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        attachTouchControls();
    }

    @Override protected void onPause() {
        if (touchControls != null) touchControls.releaseAll();
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (touchControls != null) touchControls.releaseAll();
        touchControls = null;
        super.onDestroy();
    }

    private void attachTouchControls() {
        if (mLayout == null) return;
        OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
        config.profileId = "uhexen2";
        config.forwardKey = KeyEvent.KEYCODE_DPAD_UP;
        config.backwardKey = KeyEvent.KEYCODE_DPAD_DOWN;
        config.leftKey = KeyEvent.KEYCODE_DPAD_LEFT;
        config.rightKey = KeyEvent.KEYCODE_DPAD_RIGHT;
        config.fireKey = KeyEvent.KEYCODE_CTRL_LEFT;
        config.fireMouseMask = 0;
        config.aimMouseMask = 0;
        config.jumpKey = KeyEvent.KEYCODE_SLASH; // default.cfg: / = +jump
        config.crouchKey = KeyEvent.KEYCODE_SPACE; // default.cfg: SPACE = +crouch
        config.useKey = KeyEvent.KEYCODE_ENTER; // default.cfg: ENTER = invuse
        config.reloadKey = 0;
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.sensitivity = 1.2f;

        touchControls = new OaginTouchControlsView(this, config, new OaginTouchControlsView.InputSink() {
            @Override public void keyDown(int keyCode) { onNativeKeyDown(keyCode); }
            @Override public void keyUp(int keyCode) { onNativeKeyUp(keyCode); }
            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                onNativeMouse(buttonState, action, x, y, relative);
            }
        });
        touchControls.setGameplayMode(false);
        mLayout.addView(touchControls, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }
}
