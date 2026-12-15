package com.oagin.doom3bfg;

import android.graphics.Color;
import android.graphics.PixelFormat;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.View;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.FrameLayout;

import com.oagin.doom3bfg.runtime.keycode.KeyCodesD3BFG;
import com.oagin.doom3bfg.runtime.Q3E;
import com.oagin.doom3bfg.runtime.Q3ECallbackObj;
import com.oagin.doom3bfg.runtime.Q3EJNI;
import com.oagin.doom3bfg.runtime.Q3EMain;
import com.oagin.doom3bfg.runtime.Q3EView;
import com.oagin.doom3bfg.runtime.sdl.SDLActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;

public final class Doom3BfgActivity extends Q3EMain implements SurfaceHolder.Callback {
    public static final String EXTRA_GAME_ROOT = "com.oagin.doom3bfg.GAME_ROOT";
    public static final String EXTRA_USER_ROOT = "com.oagin.doom3bfg.USER_ROOT";

    private FrameLayout layout;
    private Q3EView renderView;
    private OaginTouchControlsView touchControls;
    private EditText inputAnchor;
    private Q3ECallbackObj callbacks;
    private File gameRoot;
    private File userRoot;
    private Surface latestSurface;
    private boolean nativeInitialized;
    private boolean nativeThreadStarted;
    private boolean destroyed;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        Doom3BfgDiagnostics.initialize(this);
        Doom3BfgDiagnostics.info(this, "BFG_ACTIVITY_CREATED", "api=" + android.os.Build.VERSION.SDK_INT
                + " device=" + android.os.Build.MANUFACTURER + "/" + android.os.Build.MODEL);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setFormat(PixelFormat.RGBA_8888);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);

        Q3E.activity = this;
        Doom3BfgDiagnostics.info(this, "BFG_Q3E_ACTIVITY_BOUND", "activity=" + getClass().getName());
        layout = new FrameLayout(this);
        layout.setBackgroundColor(Color.BLACK);
        renderView = new Q3EView(this);
        renderView.setZOrderMediaOverlay(false);
        renderView.getHolder().addCallback(this);
        layout.addView(renderView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        touchControls = new OaginTouchControlsView(this, touchConfig(), new EngineInputSink());
        touchControls.setGameplayMode(false);
        layout.addView(touchControls, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        inputAnchor = new EditText(this);
        inputAnchor.setSingleLine(true);
        inputAnchor.setAlpha(0f);
        inputAnchor.setFocusable(true);
        inputAnchor.setFocusableInTouchMode(true);
        FrameLayout.LayoutParams inputParams = new FrameLayout.LayoutParams(1, 1);
        layout.addView(inputAnchor, inputParams);
        setMainLayout(layout);

        Q3E.gameView = renderView;
        callbacks = new Q3ECallbackObj(this);
        try {
            Doom3BfgDiagnostics.info(this, "BFG_JNI_CALLBACK_REGISTER_START", "callback=" + callbacks.getClass().getName());
            Q3EJNI.setCallbackObject(callbacks);
            Doom3BfgDiagnostics.info(this, "BFG_JNI_CALLBACK_REGISTER_COMPLETE", "callbackMethods=19");
            Q3EJNI.PreInit(0, 0, 0);
            Doom3BfgDiagnostics.info(this, "BFG_NATIVE_PREINIT_COMPLETE", "eventQueue=0 gameThread=0 stackSize=0");
        } catch (Throwable error) {
            fail("The DOOM 3 BFG JNI loader could not initialize: " + error.getClass().getSimpleName());
            return;
        }

        gameRoot = canonicalExtra(EXTRA_GAME_ROOT);
        userRoot = canonicalExtra(EXTRA_USER_ROOT);
        if (gameRoot == null || userRoot == null) {
            fail("The staged DOOM 3 BFG game-data or user-data directory is missing.");
            return;
        }
        File base = new File(gameRoot, "base");
        File common = new File(base, "_common.resources");
        if (!base.isDirectory() || !common.isFile() || !common.canRead()) {
            fail("The staged BFG base directory or _common.resources file is missing.");
            return;
        }
        Doom3BfgDiagnostics.info(this, "BFG_GAME_DATA_READY", "gameRoot=" + gameRoot.getAbsolutePath()
                + " base=" + new File(gameRoot, "base").getAbsolutePath() + " primaryBytes=" + common.length()
                + " userRoot=" + userRoot.getAbsolutePath());
    }

    private OaginTouchControlsView.Config touchConfig() {
        OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
        config.profileId = "doom3bfg";
        config.reloadLabel = "RELOAD";
        config.fireKey = 0;
        config.fireMouseMask = 1;
        config.aimMouseMask = 2;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        return config;
    }

    private File canonicalExtra(String key) {
        String path = getIntent() == null ? null : getIntent().getStringExtra(key);
        if (path == null || path.isEmpty()) return null;
        try {
            return new File(path).getCanonicalFile();
        } catch (Exception error) {
            return null;
        }
    }

    private void ensureUserFolders() throws Exception {
        File root = userRoot.getCanonicalFile();
        if (!root.exists() && !root.mkdirs() && !root.isDirectory()) throw new IllegalStateException("Could not create BFG user-data folder.");
        for (String name : new String[]{"base", "savegames", "screenshots", "logs"}) {
            File directory = new File(root, name).getCanonicalFile();
            if (!directory.toPath().startsWith(root.toPath())) throw new IllegalStateException("BFG user-data path escaped its root.");
            if (!directory.exists() && !directory.mkdirs() && !directory.isDirectory()) throw new IllegalStateException("Could not create BFG user-data subfolder: " + name);
            if (!directory.isDirectory() || !directory.canWrite()) throw new IllegalStateException("BFG user-data subfolder is not writable: " + name);
        }
    }

    @Override public void surfaceCreated(SurfaceHolder holder) {
        latestSurface = holder.getSurface();
        Q3E.surface = latestSurface;
        Doom3BfgDiagnostics.info(this, "BFG_SURFACE_CREATED", "valid=" + (latestSurface != null && latestSurface.isValid()));
    }

    @Override public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        latestSurface = holder.getSurface();
        Q3E.surface = latestSurface;
        boolean valid = latestSurface != null && latestSurface.isValid();
        Doom3BfgDiagnostics.info(this, "BFG_SURFACE_CHANGED", "width=" + width + " height=" + height
                + " valid=" + valid + " nativeInitialized=" + nativeInitialized + " destroyed=" + destroyed);
        if (width <= 0 || height <= 0 || !valid || destroyed) return;
        if (!nativeInitialized) {
            startNativeEngine(width, height);
        } else {
            try {
                Q3EJNI.SetSurface(latestSurface);
                Doom3BfgDiagnostics.info(this, "BFG_NATIVE_SURFACE_UPDATED", "width=" + width + " height=" + height);
            } catch (Throwable error) {
                Doom3BfgDiagnostics.error(this, "BFG_NATIVE_SURFACE_UPDATE_FAILED", "width=" + width + " height=" + height, error);
                fail("Could not update the DOOM 3 BFG render surface: " + safeMessage(error));
            }
        }
    }

    @Override public void surfaceDestroyed(SurfaceHolder holder) {
        Doom3BfgDiagnostics.info(this, "BFG_SURFACE_DESTROYED", "nativeInitialized=" + nativeInitialized);
        latestSurface = null;
        Q3E.surface = null;
        if (nativeInitialized) {
            try {
                Q3EJNI.SetSurface(null);
                Doom3BfgDiagnostics.info(this, "BFG_NATIVE_SURFACE_DETACHED", "result=success");
            } catch (Throwable error) {
                Doom3BfgDiagnostics.error(this, "BFG_NATIVE_SURFACE_DETACH_FAILED", "surface=null", error);
            }
        }
    }

    private void startNativeEngine(int width, int height) {
        if (nativeInitialized || destroyed) return;
        Doom3BfgDiagnostics.info(this, "BFG_NATIVE_START_REQUESTED", "width=" + width + " height=" + height);
        try {
            ensureUserFolders();
            Doom3BfgDiagnostics.info(this, "BFG_USER_FOLDERS_READY", "userRoot=" + userRoot.getAbsolutePath());
            File engine = new File(getApplicationInfo().nativeLibraryDir, "libRBDoom3BFG.so");
            Doom3BfgDiagnostics.info(this, "BFG_NATIVE_LIBRARY_CHECK", "path=" + engine.getAbsolutePath()
                    + " exists=" + engine.isFile() + " readable=" + engine.canRead()
                    + " bytes=" + (engine.isFile() ? engine.length() : -1));
            if (!engine.isFile() || !engine.canRead()) throw new IllegalStateException("libRBDoom3BFG.so is missing from this APK.");
            String command = commandLine();
            int refreshRate = 60;
            try {
                // Activity.getDisplay() is API 30+; the app supports Android 10 / API 29.
                android.view.Display display = getWindowManager().getDefaultDisplay();
                if (display != null) refreshRate = Math.max(30, Math.round(display.getRefreshRate()));
            } catch (RuntimeException ignored) { }
            Doom3BfgDiagnostics.info(this, "BFG_NATIVE_INITIALIZATION_STARTED", "width=" + width + " height=" + height
                    + " engine=" + engine.getAbsolutePath() + " gameRoot=" + gameRoot.getAbsolutePath()
                    + " base=" + new File(gameRoot, "base").getAbsolutePath() + " userRoot=" + userRoot.getAbsolutePath()
                    + " refreshRate=" + refreshRate);
            boolean ready = Q3EJNI.init(
                    engine.getAbsolutePath(), getApplicationInfo().nativeLibraryDir,
                    width, height, gameRoot.getAbsolutePath(), "base", command,
                    latestSurface, 0x8888, 24, 0, 0x00030000,
                    true, 0, false, refreshRate, userRoot.getAbsolutePath(),
                    false, 0, false, 0, false);
            Doom3BfgDiagnostics.info(this, "BFG_NATIVE_INITIALIZATION_RESULT", "ready=" + ready);
            if (!ready) throw new IllegalStateException("The BFG native engine rejected its initialization request.");
            nativeInitialized = true;
            Doom3BfgDiagnostics.info(this, "BFG_NATIVE_THREAD_START_REQUESTED", "engineInitialization=ready");
            long nativeThread = Q3EJNI.StartThread();
            if (nativeThread == 0L) throw new IllegalStateException("The BFG native main thread was not created.");
            nativeThreadStarted = true;
            Doom3BfgDiagnostics.info(this, "BFG_NATIVE_THREAD_STARTED", "nativeThread=" + nativeThread);
        } catch (Throwable error) {
            Doom3BfgDiagnostics.error(this, "BFG_NATIVE_START_FAILED", "width=" + width + " height=" + height, error);
            fail("Could not start DOOM 3 BFG: " + safeMessage(error));
        }
    }

    private String commandLine() {
        return "+set fs_basepath " + quote(gameRoot.getAbsolutePath())
                + " +set fs_savepath " + quote(userRoot.getAbsolutePath())
                + " +set fs_cdpath " + quote(gameRoot.getAbsolutePath())
                + " +set fs_game base"
                + " +set net_serverDedicated 0 +set net_port 0 +set com_allowConsole 1";
    }

    private static String quote(String value) {
        return "\"" + value.replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
    }

    private String safeMessage(Throwable error) {
        String message = error.getMessage();
        if (message == null || message.trim().isEmpty()) message = error.getClass().getSimpleName();
        return message.replace('\n', ' ').replace('\r', ' ');
    }

    private void fail(String message) {
        android.util.Log.e("OAgin-BFG", message);
        Doom3BfgDiagnostics.error(this, "BFG_LAUNCH_FAILURE", message, new IllegalStateException(message));
        runOnUiThread(() -> {
            android.widget.Toast.makeText(this, message, android.widget.Toast.LENGTH_LONG).show();
            finish();
        });
    }

    public View getRenderView() { return renderView; }
    public View getInputAnchor() { return inputAnchor; }

    @Override protected void onPause() {
        Doom3BfgDiagnostics.info(this, "BFG_ACTIVITY_PAUSED", "nativeInitialized=" + nativeInitialized);
        if (nativeInitialized) {
            try {
                Q3EJNI.OnPause();
                Doom3BfgDiagnostics.info(this, "BFG_NATIVE_PAUSE_CALLBACK", "result=success");
            } catch (Throwable error) {
                Doom3BfgDiagnostics.error(this, "BFG_NATIVE_PAUSE_FAILED", "onPause", error);
            }
        }
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        Doom3BfgDiagnostics.info(this, "BFG_ACTIVITY_RESUMED", "nativeInitialized=" + nativeInitialized);
        if (nativeInitialized) {
            try {
                Q3EJNI.OnResume();
                Doom3BfgDiagnostics.info(this, "BFG_NATIVE_RESUME_CALLBACK", "result=success");
            } catch (Throwable error) {
                Doom3BfgDiagnostics.error(this, "BFG_NATIVE_RESUME_FAILED", "onResume", error);
            }
        }
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
    }

    @Override protected void onDestroy() {
        Doom3BfgDiagnostics.info(this, "BFG_ACTIVITY_DESTROYING", "nativeInitialized=" + nativeInitialized
                + " nativeThreadStarted=" + nativeThreadStarted);
        destroyed = true;
        if (nativeThreadStarted) {
            try { Q3EJNI.NotifyExit(); } catch (Throwable ignored) { }
            try { Q3EJNI.StopThread(); } catch (Throwable ignored) { }
            nativeThreadStarted = false;
        }
        if (nativeInitialized) {
            try { Q3EJNI.shutdown(); } catch (Throwable ignored) { }
            nativeInitialized = false;
        }
        if (callbacks != null) callbacks.shutdown();
        Q3E.activity = null;
        Q3E.gameView = null;
        Q3E.surface = null;
        Doom3BfgDiagnostics.info(this, "BFG_ACTIVITY_DESTROYED", "cleanup=complete");
        super.onDestroy();
    }

    @Override public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (nativeInitialized) {
            int mapped = mapKey(keyCode);
            if (mapped != 0) {
                Q3EJNI.PushKeyEvent(1, mapped, event == null ? 0 : Math.max(0, event.getUnicodeChar()));
                return true;
            }
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override public boolean onKeyUp(int keyCode, KeyEvent event) {
        if (nativeInitialized) {
            int mapped = mapKey(keyCode);
            if (mapped != 0) {
                Q3EJNI.PushKeyEvent(0, mapped, 0);
                return true;
            }
        }
        return super.onKeyUp(keyCode, event);
    }

    private static int mapKey(int keyCode) {
        switch (keyCode) {
            case KeyEvent.KEYCODE_ESCAPE: case KeyEvent.KEYCODE_BACK: return KeyCodesD3BFG.K_ESCAPE;
            case KeyEvent.KEYCODE_W: return KeyCodesD3BFG.K_W;
            case KeyEvent.KEYCODE_A: return KeyCodesD3BFG.K_A;
            case KeyEvent.KEYCODE_S: return KeyCodesD3BFG.K_S;
            case KeyEvent.KEYCODE_D: return KeyCodesD3BFG.K_D;
            case KeyEvent.KEYCODE_E: return KeyCodesD3BFG.K_E;
            case KeyEvent.KEYCODE_R: return KeyCodesD3BFG.K_R;
            case KeyEvent.KEYCODE_C: return KeyCodesD3BFG.K_C;
            case KeyEvent.KEYCODE_SPACE: return KeyCodesD3BFG.K_SPACE;
            case KeyEvent.KEYCODE_SHIFT_LEFT: case KeyEvent.KEYCODE_SHIFT_RIGHT: return KeyCodesD3BFG.K_SHIFT;
            case KeyEvent.KEYCODE_ENTER: return KeyCodesD3BFG.K_ENTER;
            case KeyEvent.KEYCODE_TAB: return KeyCodesD3BFG.K_TAB;
            default: return 0;
        }
    }

    private final class EngineInputSink implements OaginTouchControlsView.InputSink {
        private int mouseButtons;

        @Override public void keyDown(int keyCode) {
            if (nativeInitialized) {
                int mapped = mapKey(keyCode);
                if (mapped != 0) Q3EJNI.PushKeyEvent(1, mapped, 0);
            }
        }

        @Override public void keyUp(int keyCode) {
            if (nativeInitialized) {
                int mapped = mapKey(keyCode);
                if (mapped != 0) Q3EJNI.PushKeyEvent(0, mapped, 0);
            }
        }

        @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
            if (!nativeInitialized) return;
            int changed = mouseButtons ^ buttonState;
            if ((changed & 1) != 0) Q3EJNI.PushKeyEvent((buttonState & 1) != 0 ? 1 : 0, KeyCodesD3BFG.K_MOUSE1, 0);
            if ((changed & 2) != 0) Q3EJNI.PushKeyEvent((buttonState & 2) != 0 ? 1 : 0, KeyCodesD3BFG.K_MOUSE2, 0);
            mouseButtons = buttonState;
            Q3EJNI.PushMouseEvent(x, y, relative ? 1 : 0);
        }

        @Override public void movement(float x, float y) {
            if (nativeInitialized) Q3EJNI.PushAnalogEvent(1, x, y);
        }

        @Override public void lookTouch(int action, float x, float y, float dx, float dy) { }
    }
}
