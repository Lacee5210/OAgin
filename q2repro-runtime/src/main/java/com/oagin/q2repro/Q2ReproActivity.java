package com.oagin.q2repro;

import android.os.Bundle;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;
import android.view.KeyEvent;
import android.view.ViewGroup;

import com.oagin.q2repro.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** Isolated SDL3 3.4.14 host for the Q2REPRO Quake II Enhanced Core. */
public final class Q2ReproActivity extends SDLActivity {
    public static final String EXTRA_DATA_DIRECTORY = "com.oagin.q2repro.extra.DATA_DIRECTORY";
    public static final String EXTRA_USER_DIRECTORY = "com.oagin.q2repro.extra.USER_DIRECTORY";

    private static final String TAG = "OAgin.Q2Repro";
    private Q2ReproCoreLoader.LoadedCore engineCore;
    private OaginTouchControlsView touchControls;

    @Override public void loadLibraries() {
        Log.i(TAG, "Q2REPRO Core load begin; process=:q2repro pid=" + android.os.Process.myPid());
        try {
            engineCore = Q2ReproCoreLoader.load(getApplicationContext());
            Log.i(TAG, "Q2REPRO Core loaded build=" + engineCore.version
                    + " nativeDirectory=" + engineCore.nativeLibraryDirectory.getAbsolutePath());
        } catch (IOException | LinkageError error) {
            Log.e(TAG, "Q2REPRO Core load failed: " + safeMessage(error.getMessage()), error);
            throw new IllegalStateException("Q2REPRO Enhanced Core could not be loaded: "
                    + safeMessage(error.getMessage()), error);
        }
    }

    /** All four Core libraries are loaded from verified app-private absolute paths. */
    @Override protected String getMainSharedObject() {
        if (engineCore == null || engineCore.clientLibrary == null) {
            throw new IllegalStateException("Q2REPRO client library was not loaded before SDL_main.");
        }
        return engineCore.clientLibrary.getAbsolutePath();
    }

    @Override protected String[] getLibraries() {
        // loadLibraries() uses the versioned Core's absolute paths instead of APK jniLibs.
        return new String[0];
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null || engineCore == null) {
            throw new IllegalStateException("Q2REPRO launch request or verified Core is missing.");
        }
        String dataPath = getIntent().getStringExtra(EXTRA_DATA_DIRECTORY);
        String userPath = getIntent().getStringExtra(EXTRA_USER_DIRECTORY);
        try {
            File allowedRoot = new File(getFilesDir(), "oagin/runtime-staging/q2repro_quake2-enhanced");
            File data = requirePrivateDirectory(dataPath, allowedRoot);
            File user = requirePrivateDirectory(userPath, allowedRoot);
            File base = new File(data, "baseq2").getCanonicalFile();
            if (!base.isDirectory() || !base.getPath().startsWith(data.getCanonicalPath() + File.separator)) {
                throw new IOException("The staged Enhanced baseq2 directory is unavailable.");
            }
            File pak0 = new File(base, "pak0.pak").getCanonicalFile();
            if (!pak0.isFile() || Files.isSymbolicLink(pak0.toPath()) || pak0.length() <= 0L
                    || !pak0.getPath().startsWith(base.getPath() + File.separator)) {
                throw new IOException("Quake II Enhanced requires the original baseq2/pak0.pak file.");
            }

            requireDirectory(new File(user, "baseq2"));
            requireDirectory(new File(user, "logs"));
            writeMobileControlsConfig(user);
            setEnvironmentVariable("OAGIN_Q2REPRO_GAME_LIBRARY", engineCore.gameLibrary.getAbsolutePath());
            setEnvironmentVariable("HOME", user.getAbsolutePath());

            Log.i(TAG, "Q2REPRO launch args ready; basedir=" + data.getAbsolutePath()
                    + " homedir=" + user.getAbsolutePath() + " gameLibrary="
                    + engineCore.gameLibrary.getAbsolutePath() + " startupMenu=main"
                    + " rendererProfile=gles3-compatible gl_per_pixel_lighting=0");
            return new String[]{
                    "+set", "basedir", data.getAbsolutePath(),
                    "+set", "homedir", user.getAbsolutePath(),
                    "+set", "com_rerelease", "1",
                    "+set", "vid_fullscreen", "1",
                    "+set", "vid_hwgamma", "0",
                    "+set", "gl_per_pixel_lighting", "0",
                    "+exec", "oagin-mobile-controls.cfg",
                    "+pushmenu", "main"
            };
        } catch (IOException failure) {
            Log.e(TAG, "Q2REPRO private game-data staging validation failed.", failure);
            throw new IllegalStateException("Could not prepare Quake II Enhanced profile storage: "
                    + safeMessage(failure.getMessage()), failure);
        }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (mBrokenLibraries) {
            Log.e(TAG, "SDL 3.4.14 native/Java startup failed; refusing to attach controls.");
            return;
        }
        getWindow().getDecorView().setSystemUiVisibility(5894 | 512 | 1024);
        attachTouchControls();
        Log.i(TAG, "Q2REPRO Android Activity created; SDL native gameplay startup is not yet asserted.");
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

    private File requirePrivateDirectory(String path, File allowedRoot) throws IOException {
        if (path == null || path.isEmpty()) throw new IOException("A private Q2REPRO directory path is missing.");
        File candidate = new File(path).getCanonicalFile();
        File root = allowedRoot.getCanonicalFile();
        if (!candidate.isDirectory() || !candidate.getPath().startsWith(root.getPath() + File.separator)
                || Files.isSymbolicLink(candidate.toPath())) {
            throw new IOException("Q2REPRO directory is outside its allowed private storage root.");
        }
        return candidate;
    }

    private static void requireDirectory(File directory) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create Q2REPRO directory: " + directory.getName());
        }
    }

    private static void setEnvironmentVariable(String name, String value) throws IOException {
        try {
            Os.setenv(name, value, true);
        } catch (ErrnoException error) {
            throw new IOException("Could not set Q2REPRO environment variable: " + name, error);
        }
    }

    /**
     * Reassert the documented mobile controls after the user's normal config files load.
     * This file contains only the two OAgin touch-control bindings and stays app-private.
     */
    private static void writeMobileControlsConfig(File userDirectory) throws IOException {
        File baseq2 = new File(userDirectory, "baseq2");
        File canonicalUser = userDirectory.getCanonicalFile();
        File canonicalBaseq2 = baseq2.getCanonicalFile();
        if (Files.isSymbolicLink(baseq2.toPath()) || !canonicalBaseq2.isDirectory()
                || !canonicalBaseq2.getPath().startsWith(canonicalUser.getPath() + File.separator)) {
            throw new IOException("OAgin mobile controls config directory is not a private baseq2 directory.");
        }
        File config = new File(canonicalBaseq2, "oagin-mobile-controls.cfg");
        if (Files.isSymbolicLink(config.toPath())) {
            throw new IOException("OAgin mobile controls config cannot be a symbolic link.");
        }
        String contents = "# OAgin Quake II Enhanced touch controls\n"
                + "bind c +movedown\n"
                + "bind F8 +wheel\n";
        Files.write(config.toPath(), contents.getBytes(StandardCharsets.UTF_8));
        Log.i(TAG, "Q2REPRO mobile controls bindings: C=+movedown F8=+wheel");
    }

    private void attachTouchControls() {
        if (mLayout == null) return;
        OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
        config.profileId = "q2repro-enhanced";
        config.forwardKey = KeyEvent.KEYCODE_W;
        config.backwardKey = KeyEvent.KEYCODE_S;
        config.leftKey = KeyEvent.KEYCODE_A;
        config.rightKey = KeyEvent.KEYCODE_D;
        config.jumpKey = KeyEvent.KEYCODE_SPACE;
        config.crouchKey = KeyEvent.KEYCODE_C;
        config.weaponWheelKey = KeyEvent.KEYCODE_F8;
        config.useKey = KeyEvent.KEYCODE_E;
        // Q2REPRO's default cl_run=1 makes +speed switch from running to walking.
        // Do not auto-inject Shift at full forward deflection; reserve slow/crouch
        // behavior for its explicit action control.
        config.sprintKey = 0;
        config.sprintOnFullForward = false;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.fireMouseMask = 1;
        config.aimMouseMask = 2;
        config.sensitivity = 1.25f;

        touchControls = new OaginTouchControlsView(this, config, new OaginTouchControlsView.InputSink() {
            @Override public void keyDown(int keyCode) { onNativeKeyDown(keyCode); }
            @Override public void keyUp(int keyCode) { onNativeKeyUp(keyCode); }
            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                onNativeMouse(buttonState, action, x, y, relative);
            }
        });
        touchControls.setGameplayMode(false);
        Log.i(TAG, "Q2REPRO touch profile ready: forward=W backward=S strafe=A/D "
                + "crouch=C weaponWheel=F8 autoSprint=false shiftInjection=disabled");
        mLayout.addView(touchControls, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    private static String safeMessage(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown startup error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }
}
