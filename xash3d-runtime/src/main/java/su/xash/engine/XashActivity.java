package su.xash.engine;

import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.ViewGroup;

import com.oagin.touchcontrols.OaginTouchControlsView;
import org.libsdl.app.SDLActivity;

import java.io.File;

/**
 * Minimal OAgin-owned SDL entry point for the upstream Xash3D FWGS engine.
 * The SDL Java sources are imported from the exact Xash3D checkout during the
 * native build. Engine arguments intentionally use only OAgin-validated values.
 */
public final class XashActivity extends SDLActivity {
    private static final String DEFAULT_GAME = "valve";
    private static final int MAX_ARGUMENTS = 64;
    private static final int MAX_ARGUMENT_LENGTH = 256;
    private OaginTouchControlsView touchControls;

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        attachTouchControls();
    }

    @Override protected String[] getLibraries() {
        return new String[] { "XSH2", "xash" };
    }

    @Override protected String[] getArguments() {
        Intent intent = getIntent();
        String gameDirectory = safeGameDirectory(intent == null ? null : intent.getStringExtra("gamedir"));

        File defaultBase = new File(getFilesDir(), "xash3d");
        String baseDirectory = nonEmpty(intent == null ? null : intent.getStringExtra("basedir"), defaultBase.getAbsolutePath());
        File crashDirectory = new File(getFilesDir(), "xash3d-crashes");
        File gameLibraryDirectory = new File(getFilesDir(), "gamelibs");
        if (!crashDirectory.isDirectory() && !crashDirectory.mkdirs()) {
            throw new IllegalStateException("Cannot create Xash3D crash directory.");
        }
        if (!gameLibraryDirectory.isDirectory() && !gameLibraryDirectory.mkdirs()) {
            throw new IllegalStateException("Cannot create Xash3D game-library directory.");
        }

        nativeSetenv("XASH3D_GAME", gameDirectory);
        nativeSetenv("XASH3D_BASEDIR", baseDirectory);
        nativeSetenv("XASH3D_CRASH_DIR", crashDirectory.getAbsolutePath());
        nativeSetenv("XASH3D_RODIR", gameLibraryDirectory.getAbsolutePath());

        String gameLibraryDir = intent == null ? null : intent.getStringExtra("gamelibdir");
        if (gameLibraryDir != null && !gameLibraryDir.trim().isEmpty()) nativeSetenv("XASH3D_GAMELIBDIR", gameLibraryDir);
        String extrasPak = intent == null ? null : intent.getStringExtra("pakfile");
        if (extrasPak != null && !extrasPak.trim().isEmpty()) nativeSetenv("XASH3D_EXTRAS_PAK2", extrasPak);
        if (intent != null) applyEnvironmentPairs(intent.getStringArrayExtra("env"));

        String argumentString = intent == null ? null : intent.getStringExtra("argv");
        if (argumentString == null || argumentString.trim().isEmpty()) argumentString = "-console -log";
        return splitArguments(argumentString);
    }

    private void attachTouchControls() {
        if (mLayout == null) return;
        OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
        config.profileId = "xash3d-goldsrc";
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

    @Override protected void onPause() {
        if (touchControls != null) touchControls.releaseAll();
        super.onPause();
    }

    @Override public void onDestroy() {
        if (touchControls != null) touchControls.releaseAll();
        touchControls = null;
        super.onDestroy();
        // Upstream Xash currently relies on process teardown to reset engine globals.
        // This Activity runs in its own :xash3d process, so OAgin's UI process survives.
        System.exit(0);
    }

    private static String safeGameDirectory(String value) {
        String result = nonEmpty(value, DEFAULT_GAME);
        if (!result.matches("[A-Za-z0-9_-]{1,32}")) throw new IllegalArgumentException("Invalid Xash3D game directory.");
        return result;
    }

    private static String nonEmpty(String value, String fallback) {
        return value == null || value.trim().isEmpty() ? fallback : value.trim();
    }

    private static String[] splitArguments(String value) {
        String trimmed = value.trim();
        String[] parts = trimmed.split("\\s+");
        if (parts.length > MAX_ARGUMENTS) throw new IllegalArgumentException("Too many Xash3D launch arguments.");
        for (String part : parts) {
            if (part.isEmpty() || part.length() > MAX_ARGUMENT_LENGTH || part.indexOf('\0') >= 0) {
                throw new IllegalArgumentException("Invalid Xash3D launch argument.");
            }
        }
        return parts;
    }

    private static void applyEnvironmentPairs(String[] pairs) {
        if (pairs == null) return;
        if ((pairs.length & 1) != 0 || pairs.length > 32) throw new IllegalArgumentException("Invalid Xash3D environment extras.");
        for (int i = 0; i < pairs.length; i += 2) {
            String key = pairs[i];
            String value = pairs[i + 1];
            if (key == null || !key.matches("XASH3D_[A-Z0-9_]{1,48}")
                    || "XASH3D_GAME".equals(key) || "XASH3D_BASEDIR".equals(key)
                    || "XASH3D_CRASH_DIR".equals(key) || "XASH3D_RODIR".equals(key)
                    || "XASH3D_GAMELIBDIR".equals(key) || "XASH3D_EXTRAS_PAK2".equals(key)
                    || value == null || value.length() > 1024 || value.indexOf('\0') >= 0) {
                throw new IllegalArgumentException("Unsafe Xash3D environment extra.");
            }
            nativeSetenv(key, value);
        }
    }
}
