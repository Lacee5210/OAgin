package com.oagin.quakespasm;

import android.os.Bundle;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.ViewGroup;

import com.oagin.quakespasm.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;

/** SDL host for QuakeSpasm; GL4ES is linked statically into the engine library. */
public final class QuakeSpasmActivity extends SDLActivity {
    public static final String EXTRA_ARGUMENTS = "com.oagin.quakespasm.extra.ARGUMENTS";
    private OaginTouchControlsView touchControls;

    @Override protected String[] getLibraries() { return new String[] {"QS2S", "quakespasm"}; }

    @Override protected String getMainSharedObject() {
        File extracted = new File(getApplicationInfo().nativeLibraryDir, "libquakespasm.so");
        return extracted.isFile() ? extracted.getAbsolutePath() : "libquakespasm.so";
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 16) return new String[0];
        String[] safe = supplied.clone();
        for (String arg : safe) {
            if (arg == null || arg.length() > 4096 || arg.indexOf('\0') >= 0) return new String[0];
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
        config.profileId = "quakespasm";
        config.forwardKey = KeyEvent.KEYCODE_DPAD_UP;
        config.backwardKey = KeyEvent.KEYCODE_DPAD_DOWN;
        config.leftKey = KeyEvent.KEYCODE_DPAD_LEFT;
        config.rightKey = KeyEvent.KEYCODE_DPAD_RIGHT;
        config.fireKey = KeyEvent.KEYCODE_CTRL_LEFT;
        config.fireMouseMask = 0;
        config.aimMouseMask = 0;
        config.jumpKey = KeyEvent.KEYCODE_SPACE; // +jump
        config.crouchKey = KeyEvent.KEYCODE_C;
        config.useKey = KeyEvent.KEYCODE_E;
        config.reloadKey = KeyEvent.KEYCODE_TAB;
        config.reloadLabel = "MAP";
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.sensitivity = 1.3f;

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
