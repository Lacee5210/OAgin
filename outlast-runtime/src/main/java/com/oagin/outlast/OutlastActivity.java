package com.oagin.outlast;

import android.content.Intent;
import android.content.res.AssetManager;
import android.os.Bundle;
import android.util.DisplayMetrics;
import android.util.Log;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.widget.RelativeLayout;

import com.oagin.outlast.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;
import java.io.RandomAccessFile;

/** OAgin-owned SDL entry Activity for the pinned Outlast compatibility runtime. */
public final class OutlastActivity extends SDLActivity {
    public static final String EXTRA_GAME_DIRECTORY = "com.oagin.outlast.extra.GAME_DIRECTORY";
    public static final String EXTRA_USER_DIRECTORY = "com.oagin.outlast.extra.USER_DIRECTORY";

    private static final String TAG = "OAgin.Outlast";
    private static final int SC_W = 26;
    private static final int SC_A = 4;
    private static final int SC_S = 22;
    private static final int SC_D = 7;
    private static final int SC_E = 8;
    private static final int SC_F = 9;
    private static final int SC_R = 21;
    private static final int SC_SPACE = 44;
    private static final int SC_LSHIFT = 225;
    private static final int SC_LCTRL = 224;
    private static final int SC_ESC = 41;

    private static native void nativeSetAssetManager(AssetManager manager);
    private static native void nativeInjectKey(int scancode, boolean down);
    private static native void nativeInjectMouseRel(int dx, int dy);
    private static native void nativeInjectMouseButton(int button, boolean down);

    private File gameDirectory;
    private File userDirectory;
    private int renderWidth = 1280;
    private int renderHeight = 720;
    private OaginTouchControlsView touchControls;
    private int previousMouseMask;
    private float lastAbsoluteX;
    private float lastAbsoluteY;
    private boolean hasAbsolutePointer;

    @Override protected String[] getLibraries() {
        return new String[] { "SDL2", "main" };
    }

    /** Load the verified Core from app-private storage before SDL performs JNI setup. */
    @Override public void loadLibraries() {
        try {
            OutlastCoreLoader.load(this);
        } catch (java.io.IOException failure) {
            UnsatisfiedLinkError error = new UnsatisfiedLinkError(
                    "Outlast Engine Core is missing, incompatible or failed SHA-256 verification: "
                            + (failure.getMessage() == null ? failure.getClass().getSimpleName() : failure.getMessage()));
            error.initCause(failure);
            throw error;
        }
    }

    @Override protected String[] getArguments() {
        if (gameDirectory == null || userDirectory == null) return new String[0];
        return new String[] { gameDirectory.getAbsolutePath(), userDirectory.getAbsolutePath() };
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        Intent intent = getIntent();
        String gamePath = intent == null ? null : intent.getStringExtra(EXTRA_GAME_DIRECTORY);
        String userPath = intent == null ? null : intent.getStringExtra(EXTRA_USER_DIRECTORY);
        try {
            gameDirectory = requirePrivateDirectory(gamePath, "game");
            userDirectory = requirePrivateDirectory(userPath, "user");
            requireOutlastInstallation(gameDirectory);
            if (!userDirectory.exists() && !userDirectory.mkdirs()) {
                throw new IllegalStateException("Could not create the private Outlast user directory.");
            }
        } catch (Exception failure) {
            Log.e(TAG, "Blocked unsafe or incomplete game launch.", failure);
            finish();
            return;
        }

        super.onCreate(savedInstanceState);
        if (mBrokenLibraries || mLayout == null || mSurface == null) {
            Log.e(TAG, "SDL2 native libraries or SDL Activity host could not be initialized.");
            return;
        }

        DisplayMetrics metrics = new DisplayMetrics();
        getWindowManager().getDefaultDisplay().getRealMetrics(metrics);
        int displayWidth = Math.max(metrics.widthPixels, metrics.heightPixels);
        int displayHeight = Math.max(1, Math.min(metrics.widthPixels, metrics.heightPixels));
        renderHeight = Math.min(720, Math.max(540, displayHeight));
        renderWidth = Math.max(320, ((int) Math.round(renderHeight * (double) displayWidth / displayHeight)) & ~1);
        nativeSetAssetManager(getAssets());
        nativeSetenv("OL_WIDTH", String.valueOf(renderWidth));
        nativeSetenv("OL_HEIGHT", String.valueOf(renderHeight));

        mLayout.setBackgroundColor(android.graphics.Color.BLACK);
        mLayout.addOnLayoutChangeListener((view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) ->
                applySurfaceLayout(right - left, bottom - top));
        applySurfaceLayout(displayWidth, displayHeight);
        installOaginTouchControls();
        Log.i(TAG, "SDL handoff prepared; game=" + gameDirectory + " user=" + userDirectory
                + " render=" + renderWidth + "x" + renderHeight);
    }

    private File requirePrivateDirectory(String path, String label) throws Exception {
        if (path == null || path.trim().isEmpty()) throw new IllegalStateException("Missing private " + label + " path.");
        File candidate = new File(path).getCanonicalFile();
        String privateRoot = getFilesDir().getCanonicalPath() + File.separator;
        if (!candidate.getPath().startsWith(privateRoot)) {
            throw new SecurityException("Outlast " + label + " path is outside OAgin private storage.");
        }
        if (!candidate.exists() && !candidate.mkdirs()) {
            throw new IllegalStateException("Could not create private Outlast " + label + " directory.");
        }
        if (!candidate.isDirectory()) throw new IllegalStateException("Outlast " + label + " path is not a directory.");
        return candidate;
    }

    private static void requireOutlastInstallation(File root) throws Exception {
        if (!new File(root, "Engine").isDirectory() || !new File(root, "OLGame").isDirectory()) {
            throw new IllegalStateException("The complete Linux Outlast Engine/ and OLGame/ directories are required.");
        }
        File executable = new File(root, "Binaries/Linux/OLGame.x86_64");
        try (RandomAccessFile file = new RandomAccessFile(executable, "r")) {
            if (file.length() < 64 || file.readUnsignedByte() != 0x7f
                    || file.readUnsignedByte() != 'E' || file.readUnsignedByte() != 'L'
                    || file.readUnsignedByte() != 'F' || file.readUnsignedByte() != 2
                    || file.readUnsignedByte() != 1) {
                throw new IllegalStateException("Outlast input must be a Linux ELF64 little-endian executable.");
            }
            file.seek(18);
            int machine = file.readUnsignedByte() | (file.readUnsignedByte() << 8);
            if (machine != 62) throw new IllegalStateException("Outlast input must target Linux x86-64 (EM_X86_64).");
        }
    }

    private void applySurfaceLayout(int containerWidth, int containerHeight) {
        if (mSurface == null || renderWidth <= 0 || renderHeight <= 0 || containerWidth <= 0 || containerHeight <= 0) return;
        double targetAspect = (double) renderWidth / renderHeight;
        double displayAspect = (double) containerWidth / containerHeight;
        int viewWidth;
        int viewHeight;
        if (displayAspect > targetAspect) {
            viewHeight = containerHeight;
            viewWidth = Math.max(1, (int) Math.round(containerHeight * targetAspect));
        } else {
            viewWidth = containerWidth;
            viewHeight = Math.max(1, (int) Math.round(containerWidth / targetAspect));
        }
        RelativeLayout.LayoutParams params = new RelativeLayout.LayoutParams(viewWidth, viewHeight);
        params.addRule(RelativeLayout.CENTER_IN_PARENT, RelativeLayout.TRUE);
        mSurface.setLayoutParams(params);
        mSurface.getHolder().setFixedSize(renderWidth, renderHeight);
    }

    private void installOaginTouchControls() {
        if (!(mLayout instanceof RelativeLayout)) {
            Log.w(TAG, "SDL root is not RelativeLayout; shared touch HUD was not attached.");
            return;
        }
        OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
        config.profileId = "outlast";
        config.forwardKey = KeyEvent.KEYCODE_W;
        config.backwardKey = KeyEvent.KEYCODE_S;
        config.leftKey = KeyEvent.KEYCODE_A;
        config.rightKey = KeyEvent.KEYCODE_D;
        config.jumpKey = KeyEvent.KEYCODE_SPACE;
        config.crouchKey = KeyEvent.KEYCODE_CTRL_LEFT;
        config.reloadKey = KeyEvent.KEYCODE_R;
        config.reloadLabel = "BATTERY";
        config.useKey = KeyEvent.KEYCODE_E;
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.fireKey = KeyEvent.KEYCODE_F;
        config.fireLabel = "NIGHT VISION";
        config.fireMouseMask = 0;
        config.aimMouseMask = 2;
        config.sensitivity = 1.25f;
        config.scale = 0.92f;
        touchControls = new OaginTouchControlsView(this, config, new OaginTouchControlsView.InputSink() {
            @Override public void keyDown(int keyCode) { injectKey(keyCode, true); }
            @Override public void keyUp(int keyCode) { injectKey(keyCode, false); }
            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                injectMouse(buttonState, x, y, relative);
            }
            @Override public void lookTouch(int action, float x, float y, float dx, float dy) { }
        });
        RelativeLayout.LayoutParams params = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        mLayout.addView(touchControls, params);
        touchControls.bringToFront();
        touchControls.setGameplayMode(true);
    }

    private void injectKey(int androidKeyCode, boolean down) {
        int scancode = toSdlScancode(androidKeyCode);
        if (scancode < 0) return;
        try { nativeInjectKey(scancode, down); }
        catch (UnsatisfiedLinkError error) { Log.e(TAG, "Outlast key bridge unavailable.", error); }
    }

    private static int toSdlScancode(int keyCode) {
        switch (keyCode) {
            case KeyEvent.KEYCODE_W: return SC_W;
            case KeyEvent.KEYCODE_A: return SC_A;
            case KeyEvent.KEYCODE_S: return SC_S;
            case KeyEvent.KEYCODE_D: return SC_D;
            case KeyEvent.KEYCODE_E: return SC_E;
            case KeyEvent.KEYCODE_F: return SC_F;
            case KeyEvent.KEYCODE_R: return SC_R;
            case KeyEvent.KEYCODE_SPACE: return SC_SPACE;
            case KeyEvent.KEYCODE_SHIFT_LEFT: return SC_LSHIFT;
            case KeyEvent.KEYCODE_CTRL_LEFT: return SC_LCTRL;
            case KeyEvent.KEYCODE_ESCAPE: return SC_ESC;
            default: return -1;
        }
    }

    private void injectMouse(int buttonMask, float x, float y, boolean relative) {
        float dx = x;
        float dy = y;
        if (!relative) {
            if (hasAbsolutePointer) {
                dx = x - lastAbsoluteX;
                dy = y - lastAbsoluteY;
            } else {
                dx = x - (touchControls == null ? 0f : touchControls.getWidth() * 0.5f);
                dy = y - (touchControls == null ? 0f : touchControls.getHeight() * 0.5f);
                hasAbsolutePointer = true;
            }
            lastAbsoluteX = x;
            lastAbsoluteY = y;
        }
        if (Math.abs(dx) >= 1f || Math.abs(dy) >= 1f) {
            try { nativeInjectMouseRel(Math.round(dx), Math.round(dy)); }
            catch (UnsatisfiedLinkError error) { Log.e(TAG, "Outlast mouse bridge unavailable.", error); }
        }
        int released = previousMouseMask & ~buttonMask;
        int pressed = buttonMask & ~previousMouseMask;
        for (int bit = 1; bit <= 8; bit <<= 1) {
            if ((released & bit) != 0) injectMouseButton(sdlMouseButton(bit), false);
            if ((pressed & bit) != 0) injectMouseButton(sdlMouseButton(bit), true);
        }
        previousMouseMask = buttonMask;
    }

    private static int sdlMouseButton(int maskBit) {
        switch (maskBit) {
            case 1: return 1;
            case 2: return 3;
            case 4: return 2;
            case 8: return 4;
            default: return 5;
        }
    }

    private void injectMouseButton(int button, boolean down) {
        try { nativeInjectMouseButton(button, down); }
        catch (UnsatisfiedLinkError error) { Log.e(TAG, "Outlast mouse-button bridge unavailable.", error); }
    }

    @Override protected void onPause() {
        if (touchControls != null) touchControls.setGameplayMode(false);
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        if (touchControls != null && !mBrokenLibraries) touchControls.setGameplayMode(true);
    }

    @Override protected void onDestroy() {
        if (touchControls != null) touchControls.setGameplayMode(false);
        touchControls = null;
        previousMouseMask = 0;
        hasAbsolutePointer = false;
        super.onDestroy();
    }
}
