package com.oagin.yamagi;

import android.os.Bundle;
import android.util.Log;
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
    private static volatile boolean oaginLoggerInitialized;
    private static final String TAG = "OAgin.Yamagi";

    /**
     * SDLActivity calls this before nativeGetVersion()/SDL_main. Load the
     * independently installed Core by absolute path instead of APK jniLibs.
     */
    @Override public void loadLibraries() {
        logOagin("INFO", "YAMAGI_CORE_LOAD_BEGIN",
                "process=:yamagi pid=" + android.os.Process.myPid(), null);
        try {
            engineCore = YamagiCoreLoader.load(getApplicationContext());
            logOagin("INFO", "YAMAGI_CORE_LOAD_COMPLETE",
                    "build=" + engineCore.version
                            + " nativeDirectory=" + engineCore.nativeLibraryDirectory.getAbsolutePath(),
                    null);
        } catch (IOException error) {
            logOagin("ERROR", "YAMAGI_CORE_LOAD_FAILED",
                    "message=" + safeLogMessage(error.getMessage()), error);
            throw new IllegalStateException("Yamagi Engine Core could not be loaded: "
                    + error.getMessage(), error);
        } catch (LinkageError error) {
            logOagin("ERROR", "YAMAGI_CORE_LINKAGE_FAILED",
                    "message=" + safeLogMessage(error.getMessage()), error);
            throw error;
        }
    }

    @Override protected String[] getLibraries() {
        return new String[] {"YQ2S", "ref_gles3", "game", "yquake2"};
    }

    @Override protected String getMainSharedObject() {
        if (engineCore == null || engineCore.engineLibrary == null) {
            logOagin("ERROR", "YAMAGI_MAIN_LIBRARY_MISSING",
                    "SDL requested the main shared object before the Core was loaded.", null);
            throw new IllegalStateException("Yamagi Engine Core was not loaded before SDL_main.");
        }
        String path = engineCore.engineLibrary.getAbsolutePath();
        logOagin("INFO", "YAMAGI_NATIVE_MAIN_LIBRARY_SELECTED", "path=" + path, null);
        return path;
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra("com.oagin.yamagi.extra.ARGUMENTS");
        String dataPath = getIntent().getStringExtra("com.oagin.yamagi.extra.DATA_DIRECTORY");
        String userPath = getIntent().getStringExtra("com.oagin.yamagi.extra.USER_DIRECTORY");
        if (engineCore == null || supplied == null || supplied.length > 20
                || !isPrivateDirectory(dataPath) || !isPrivateDirectory(userPath)) {
            logOagin("ERROR", "YAMAGI_ARGUMENTS_REJECTED",
                    "coreLoaded=" + (engineCore != null)
                            + " argumentsPresent=" + (supplied != null)
                            + " argumentCount=" + (supplied == null ? -1 : supplied.length)
                            + " dataDirectoryValid=" + isPrivateDirectory(dataPath)
                            + " userDirectoryValid=" + isPrivateDirectory(userPath),
                    null);
            return new String[0];
        }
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
        logOagin("INFO", "YAMAGI_NATIVE_MAIN_ARGUMENTS_READY",
                "gameArgumentCount=" + supplied.length + " dataDirectory=" + dataPath
                        + " userDirectory=" + userPath, null);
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
        logOagin("INFO", "YAMAGI_ACTIVITY_CREATE_BEGIN",
                "taskId=" + getTaskId() + " process=:yamagi", null);
        super.onCreate(savedInstanceState);
        if (mBrokenLibraries) {
            logOagin("ERROR", "YAMAGI_SDL_INITIALIZATION_FAILED",
                    "SDLActivity marked the native libraries or SDL JNI setup as broken.", null);
            return;
        }
        attachTouchControls();
        logOagin("INFO", "YAMAGI_ACTIVITY_CREATE_COMPLETE",
                "surfaceCreated=" + (mSurface != null) + " layoutCreated=" + (mLayout != null),
                null);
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

    private void logOagin(String level, String event, String details, Throwable failure) {
        try {
            Class<?> logger = Class.forName("com.oagin.app.storage.OAginLogger", true,
                    getApplicationContext().getClassLoader());
            if (!oaginLoggerInitialized) {
                synchronized (YamagiActivity.class) {
                    if (!oaginLoggerInitialized) {
                        logger.getMethod("initialize", android.content.Context.class)
                                .invoke(null, getApplicationContext());
                        oaginLoggerInitialized = true;
                    }
                }
            }
            if (failure != null) {
                logger.getMethod("error", String.class, String.class, Throwable.class)
                        .invoke(null, event, details, failure);
            } else if ("WARN".equals(level)) {
                logger.getMethod("warn", String.class, String.class)
                        .invoke(null, event, details);
            } else {
                logger.getMethod("info", String.class, String.class)
                        .invoke(null, event, details);
            }
        } catch (Throwable bridgeFailure) {
            Log.e(TAG, "Could not write an OAgin Yamagi diagnostic event: " + event, bridgeFailure);
            if (failure != null) Log.e(TAG, details, failure);
            else Log.i(TAG, event + " " + details);
        }
    }

    private static String safeLogMessage(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown";
        String clean = message.replace('\\n', ' ').replace('\\r', ' ').replace('\\t', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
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
