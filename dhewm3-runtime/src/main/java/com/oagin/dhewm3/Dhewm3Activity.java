package com.oagin.dhewm3;

import android.os.Bundle;
import android.view.KeyEvent;
import android.view.ViewGroup;

import com.oagin.dhewm3.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;
import java.util.HashSet;
import java.util.Set;

/** SDL host for dhewm3. Networking is compiled out; this Activity exposes offline play only. */
public final class Dhewm3Activity extends SDLActivity {
    private OaginTouchControlsView touchControls;

    private boolean isRoe() {
        return getIntent() != null && "doom3-roe".equals(getIntent().getStringExtra(Dhewm3GameContract.EXTRA_GAME_ID));
    }

    @Override protected String[] getLibraries() {
        return new String[] {"D3SL", isRoe() ? "dhewm3roe" : "dhewm3"};
    }

    @Override protected String getMainSharedObject() {
        String library = isRoe() ? "libdhewm3roe.so" : "libdhewm3.so";
        File extracted = new File(getApplicationInfo().nativeLibraryDir, library);
        return extracted.isFile() ? extracted.getAbsolutePath() : library;
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(Dhewm3GameContract.EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 32) return new String[0];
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
        config.profileId = isRoe() ? "dhewm3-roe" : "dhewm3";
        config.forwardKey = KeyEvent.KEYCODE_W;
        config.backwardKey = KeyEvent.KEYCODE_S;
        config.leftKey = KeyEvent.KEYCODE_A;
        config.rightKey = KeyEvent.KEYCODE_D;
        config.jumpKey = KeyEvent.KEYCODE_SPACE;
        config.crouchKey = KeyEvent.KEYCODE_C;
        config.reloadKey = KeyEvent.KEYCODE_R;
        config.useKey = KeyEvent.KEYCODE_E;
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.fireMouseMask = 1;
        config.aimMouseMask = 2;
        config.sensitivity = 1.1f;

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

    /** Constants duplicated here to keep the Android runtime module independent from the app module. */
    private static final class Dhewm3GameContract {
        static final String EXTRA_GAME_ID = "com.oagin.dhewm3.extra.GAME_ID";
        static final String EXTRA_ARGUMENTS = "com.oagin.dhewm3.extra.ARGUMENTS";
    }
}
