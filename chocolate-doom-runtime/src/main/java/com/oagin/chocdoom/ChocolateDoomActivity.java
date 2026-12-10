package com.oagin.chocdoom;

import android.os.Bundle;
import android.view.ViewGroup;

import com.oagin.chocdoom.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;

/** SDL entry Activity shared by the four Chocolate Doom game frontends. */
public final class ChocolateDoomActivity extends SDLActivity {
    public static final String EXTRA_ENGINE = "com.oagin.chocdoom.extra.ENGINE";
    public static final String EXTRA_ARGUMENTS = "com.oagin.chocdoom.extra.ARGUMENTS";

    private static final String[] VALID_ENGINES = {"cdoom", "cheretic", "chexen", "cstrife"};
    private OaginTouchControlsView touchControls;

    @Override protected String[] getLibraries() {
        String engine = getIntent() == null ? "" : getIntent().getStringExtra(EXTRA_ENGINE);
        if (!isAllowedEngine(engine)) engine = "cdoom";
        return new String[] {"CDSL", engine};
    }

    @Override protected String getMainSharedObject() {
        String[] libraries = getLibraries();
        if (libraries.length < 2) throw new IllegalStateException("Chocolate Doom SDL host has no game frontend library.");
        String soname = System.mapLibraryName(libraries[libraries.length - 1]);
        File extracted = new File(getApplicationInfo().nativeLibraryDir, soname);
        return extracted.isFile() ? extracted.getAbsolutePath() : soname;
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 96) return new String[0];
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

    private static boolean isAllowedEngine(String name) {
        if (name == null) return false;
        for (String candidate : VALID_ENGINES) if (candidate.equals(name)) return true;
        return false;
    }

    private void attachTouchControls() {
        if (mLayout == null) return;
        OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
        config.profileId = "chocolate-doom";
        config.forwardKey = 1073741906; // SDL up
        config.backwardKey = 1073741905; // SDL down
        config.leftKey = 1073741904; // SDL left
        config.rightKey = 1073741903; // SDL right
        config.fireKey = 1073742048; // SDL left control
        config.fireMouseMask = 0;
        config.aimMouseMask = 0;
        config.jumpKey = 0;
        config.crouchKey = 0;
        config.useKey = 32; // space = use/open doors
        config.reloadKey = 9;
        config.reloadLabel = "MAP";
        config.sprintKey = 1073742049;
        config.menuKey = 27;
        config.sensitivity = 1.0f;

        touchControls = new OaginTouchControlsView(this, config, new OaginTouchControlsView.InputSink() {
            @Override public void keyDown(int keyCode) { onNativeKeyDown(keyCode); }
            @Override public void keyUp(int keyCode) { onNativeKeyUp(keyCode); }
            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                onNativeMouse(buttonState, action, x, y, relative);
            }
        });
        mLayout.addView(touchControls, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }
}
