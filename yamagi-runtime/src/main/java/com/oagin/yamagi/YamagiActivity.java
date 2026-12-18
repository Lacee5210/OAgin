package com.oagin.yamagi;

import android.os.Bundle;
import android.view.KeyEvent;
import android.view.ViewGroup;

import com.oagin.touchcontrols.OaginTouchControlsView;
import com.oagin.yamagi.sdl.SDLActivity;

import java.io.File;
import java.io.IOException;

/** Isolated SDL host for the Yamagi Quake II GLES3 runtime. */
public final class YamagiActivity extends SDLActivity {
    private OaginTouchControlsView touchControls;
    private YamagiCoreLoader.LoadedCore engineCore;

    /**
     * SDLActivity calls this before nativeGetVersion()/SDL_main. Load the
     * independently installed Core by absolute path instead of APK jniLibs.
     */
    @Override public void loadLibraries() {
        try {
            engineCore = YamagiCoreLoader.load(getApplicationContext());
        } catch (IOException error) {
            throw new IllegalStateException("Yamagi Engine Core could not be loaded: "
                    + error.getMessage(), error);
        }
    }

    @Override protected String[] getLibraries() {
        return new String[] {"YQ2S", "ref_gles3", "game", "yquake2"};
    }

    @Override protected String getMainSharedObject() {
        if (engineCore == null || engineCore.engineLibrary == null) {
            throw new IllegalStateException("Yamagi Engine Core was not loaded before SDL_main.");
        }
        return engineCore.engineLibrary.getAbsolutePath();
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra("com.oagin.yamagi.extra.ARGUMENTS");
        String dataPath = getIntent().getStringExtra("com.oagin.yamagi.extra.DATA_DIRECTORY");
        String userPath = getIntent().getStringExtra("com.oagin.yamagi.extra.USER_DIRECTORY");
        if (engineCore == null || supplied == null || supplied.length > 20
                || !isPrivateDirectory(dataPath) || !isPrivateDirectory(userPath)) return new String[0];
        String[] result = new String[supplied.length + 4];
        for (int i = 0; i < supplied.length; i++) {
            String arg = supplied[i];
            if (arg == null || arg.length() > 4096 || arg.indexOf('\0') >= 0) return new String[0];
            result[i] = arg;
        }
        result[supplied.length] = "-oagin-libdir";
        result[supplied.length + 1] = engineCore.nativeLibraryDirectory.getAbsolutePath();
        result[supplied.length + 2] = "-oagin-homedir";
        result[supplied.length + 3] = userPath;
        return result;
    }

    private boolean isPrivateDirectory(String path) {
        if (path == null || path.isEmpty()) return false;
        try {
            File root = getFilesDir().getCanonicalFile();
            File candidate = new File(path).getCanonicalFile();
            return candidate.getPath().startsWith(root.getPath() + File.separator) && candidate.isDirectory();
        } catch (Exception e) { return false; }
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
        config.profileId = "yamagi-quake2";
        config.forwardKey = KeyEvent.KEYCODE_W;
        config.backwardKey = KeyEvent.KEYCODE_S;
        config.leftKey = KeyEvent.KEYCODE_A; // strafe left
        config.rightKey = KeyEvent.KEYCODE_D; // strafe right
        config.jumpKey = KeyEvent.KEYCODE_SPACE;
        config.crouchKey = KeyEvent.KEYCODE_C;
        config.reloadKey = KeyEvent.KEYCODE_RIGHT_BRACKET;
        config.useKey = KeyEvent.KEYCODE_E;
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.fireMouseMask = 1;
        config.aimMouseMask = 2;
        config.reloadLabel = "NEXT";
        config.sensitivity = 1.25f;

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
