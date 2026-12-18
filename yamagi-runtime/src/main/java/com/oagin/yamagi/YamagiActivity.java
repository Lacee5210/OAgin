package com.oagin.yamagi;

import android.os.Bundle;
import android.view.KeyEvent;
import android.view.ViewGroup;

import com.oagin.touchcontrols.OaginTouchControlsView;
import com.oagin.yamagi.sdl.SDLActivity;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

/** Isolated SDL host that loads the verified Yamagi native libraries from the installed Engine Core. */
public final class YamagiActivity extends SDLActivity {
    private static final String EXTRA_NATIVE_DIRECTORY = "com.oagin.yamagi.extra.NATIVE_LIBRARY_DIRECTORY";
    private static final String EXTRA_NATIVE_ORDER = "com.oagin.yamagi.extra.NATIVE_LIBRARY_ORDER";

    private OaginTouchControlsView touchControls;
    private String coreNativeLibraryDirectory;

    @Override protected String[] getLibraries() {
        return new String[] {"YQ2S", "ref_gles3", "game", "yquake2"};
    }

    /**
     * SDL's normal System.loadLibrary path resolves APK-bundled .so files only.
     * Yamagi's native inventory is a separately installed Core, so load each
     * verified absolute path in the dependency order recorded by the Core installer.
     */
    @Override public void loadLibraries() {
        String suppliedDirectory = getIntent() == null ? null : getIntent().getStringExtra(EXTRA_NATIVE_DIRECTORY);
        String[] order = getIntent() == null ? null : getIntent().getStringArrayExtra(EXTRA_NATIVE_ORDER);
        if (suppliedDirectory == null || suppliedDirectory.trim().isEmpty()) {
            throw new UnsatisfiedLinkError("The installed Yamagi Core native-library directory was not supplied.");
        }
        String[] expectedLoadOrder = {
                "libYQ2S.so", "libref_gles3.so", "libgame.so", "libyquake2.so"
        };
        if (!Arrays.equals(order, expectedLoadOrder)) {
            throw new UnsatisfiedLinkError("The Yamagi Core native-library order does not match the reviewed Android host contract.");
        }

        try {
            File engineRoot = new File(getFilesDir(), "oagin/engine-cores/yamagi").getCanonicalFile();
            File directory = new File(suppliedDirectory).getCanonicalFile();
            if (!directory.isDirectory()
                    || !directory.getPath().startsWith(engineRoot.getPath() + File.separator)) {
                throw new IOException("Yamagi Core library directory is outside the private installed Core root.");
            }

            Set<String> expected = new HashSet<>(Arrays.asList(
                    "libYQ2S.so", "libyquake2.so", "libref_gles3.so", "libgame.so"));
            for (String name : order) {
                if (name == null || !expected.remove(name)) {
                    throw new IOException("Yamagi Core load order contains an unknown or duplicate library.");
                }
                File libraryCandidate = new File(directory, name);
                if (Files.isSymbolicLink(libraryCandidate.toPath())) {
                    throw new IOException("Yamagi Core libraries cannot be symbolic links.");
                }
                File library = libraryCandidate.getCanonicalFile();
                if (!directory.equals(library.getParentFile())
                        || !library.isFile() || !library.canRead()) {
                    throw new IOException("Yamagi Core library is missing or outside its verified directory: " + name);
                }
                System.load(library.getAbsolutePath());
            }
            if (!expected.isEmpty()) throw new IOException("Yamagi Core load order omits required libraries.");
            coreNativeLibraryDirectory = directory.getAbsolutePath();
        } catch (IOException | SecurityException failure) {
            throw new UnsatisfiedLinkError("Could not load the installed Yamagi Core: " + failure.getMessage());
        }
    }

    @Override protected String getMainSharedObject() {
        if (coreNativeLibraryDirectory == null) {
            throw new IllegalStateException("Yamagi Core libraries must be loaded before starting SDL_main.");
        }
        return new File(coreNativeLibraryDirectory, "libyquake2.so").getAbsolutePath();
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null || coreNativeLibraryDirectory == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra("com.oagin.yamagi.extra.ARGUMENTS");
        String dataPath = getIntent().getStringExtra("com.oagin.yamagi.extra.DATA_DIRECTORY");
        String userPath = getIntent().getStringExtra("com.oagin.yamagi.extra.USER_DIRECTORY");
        if (supplied == null || supplied.length > 20 || !isPrivateDirectory(dataPath) || !isPrivateDirectory(userPath)) return new String[0];
        String[] result = new String[supplied.length + 4];
        for (int i = 0; i < supplied.length; i++) {
            String arg = supplied[i];
            if (arg == null || arg.length() > 4096 || arg.indexOf('\0') >= 0) return new String[0];
            result[i] = arg;
        }
        result[supplied.length] = "-oagin-libdir";
        result[supplied.length + 1] = coreNativeLibraryDirectory;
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
        // This Activity owns the isolated :yamagi process. Exit after the final SDL
        // teardown so a later Core update can load its new SONAMEs in a fresh process.
        android.os.Process.killProcess(android.os.Process.myPid());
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
