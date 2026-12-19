package com.oagin.doom3bfg;

import android.graphics.Color;
import android.graphics.PixelFormat;
import android.os.Bundle;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.KeyEvent;
import android.view.Gravity;
import android.graphics.Typeface;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.View;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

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

    // Q3E SIGNAL_HANDLER_BT: capture native signal frames before the process exits.
    private static final int SIGNAL_HANDLER_BACKTRACE = 2;

    private FrameLayout layout;
    private FrameLayout startupOverlay;
    private TextView startupStageText;
    private long startupOverlayStartedAt;
    private Q3EView renderView;
    private OaginTouchControlsView touchControls;
    private EditText inputAnchor;
    private Q3ECallbackObj callbacks;
    private File gameRoot;
    private File userRoot;
    private Doom3BfgCoreLoader.LoadedCore engineCore;
    private Surface latestSurface;
    private boolean nativeInitialized;
    private boolean nativeThreadStarted;
    private volatile boolean nativeGameStateObserved;
    private boolean destroyed;
    private boolean activityResumed;
    private long nativeThreadHandle;
    private long nativeThreadStartedAt;
    private final Handler diagnosticsHandler = new Handler(Looper.getMainLooper());
    private final Runnable nativeActivityHeartbeat = new Runnable() {
        @Override public void run() {
            if (destroyed || !nativeThreadStarted) return;
            Surface surface = latestSurface;
            long elapsed = nativeThreadStartedAt == 0L ? -1L
                    : Math.max(0L, SystemClock.elapsedRealtime() - nativeThreadStartedAt);
            BfgDiagnostics.info(Doom3BfgActivity.this, "BFG_NATIVE_ACTIVITY_HEARTBEAT",
                    "elapsedMs=" + elapsed + " nativeInitialized=" + nativeInitialized
                            + " nativeThreadStarted=" + nativeThreadStarted
                            + " nativeThreadHandle=" + nativeThreadHandle
                            + " surfaceValid=" + (surface != null && surface.isValid())
                            + " resumed=" + activityResumed + " windowFocus=" + hasWindowFocus()
                            + " destroyed=" + destroyed);
            diagnosticsHandler.postDelayed(this, 10_000L);
        }
    };
    private BfgDiagnostics.NativeOutputMonitor nativeOutputMonitor;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        BfgDiagnostics.info(this, "BFG_ACTIVITY_CREATED", "api=" + Build.VERSION.SDK_INT
                + " device=" + Build.MANUFACTURER + "/" + Build.MODEL);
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
        // Put a real launch surface on screen before checking the Core or starting JNI.
        layout = new FrameLayout(this);
        layout.setBackgroundColor(Color.BLACK);
        startupOverlay = createStartupOverlay();
        layout.addView(startupOverlay, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        startupOverlayStartedAt = SystemClock.elapsedRealtime();
        setMainLayout(layout);
        updateStartupStage("Verifying the installed Engine Core…");
        try {
            // Load the installed Core in this isolated process before Q3EJNI is initialized.
            engineCore = Doom3BfgCoreLoader.load(this);
            BfgDiagnostics.info(this, "BFG_CORE_LOADED", "version=" + engineCore.version
                    + " engine=" + engineCore.engineLibrary.getAbsolutePath()
                    + " nativeDir=" + engineCore.nativeLibraryDirectory.getAbsolutePath());
        } catch (Exception error) {
            BfgDiagnostics.error(this, "BFG_CORE_LOAD_FAILED", "install the DOOM 3 BFG Core from the CORES tab", error);
            fail("DOOM 3 BFG Engine Core is not installed or failed verification. Install/update it from the CORES tab.");
            return;
        }
        BfgDiagnostics.info(this, "BFG_Q3E_ACTIVITY_BOUND", "activity=" + getClass().getName());
        updateStartupStage("Preparing the graphics surface…");
        renderView = new Q3EView(this);
        renderView.setZOrderMediaOverlay(false);
        renderView.getHolder().addCallback(this);
        layout.addView(renderView, 0, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        touchControls = new OaginTouchControlsView(this, touchConfig(), new EngineInputSink());
        touchControls.setGameplayMode(false);
        layout.addView(touchControls, 1, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        inputAnchor = new EditText(this);
        inputAnchor.setSingleLine(true);
        inputAnchor.setAlpha(0f);
        inputAnchor.setFocusable(true);
        inputAnchor.setFocusableInTouchMode(true);
        FrameLayout.LayoutParams inputParams = new FrameLayout.LayoutParams(1, 1);
        layout.addView(inputAnchor, inputParams);
        startupOverlay.bringToFront();

        Q3E.gameView = renderView;
        callbacks = new Q3ECallbackObj(this);
        try {
            BfgDiagnostics.info(this, "BFG_JNI_CALLBACK_REGISTER_START", "callback=" + callbacks.getClass().getName());
            Q3EJNI.setCallbackObject(callbacks);
            BfgDiagnostics.info(this, "BFG_JNI_CALLBACK_REGISTER_COMPLETE",
                    "callbackMethods=" + callbacks.getClass().getDeclaredMethods().length);
            Q3EJNI.PreInit(0, 0, 0);
            BfgDiagnostics.info(this, "BFG_NATIVE_PREINIT_COMPLETE", "eventQueue=0 gameThread=0 stackSize=0");
            updateStartupStage("Checking the staged game resources…");
        } catch (Throwable error) {
            BfgDiagnostics.error(this, "BFG_JNI_INITIALIZATION_FAILED", "stage=callback-registration", error);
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
            BfgDiagnostics.error(this, "BFG_GAME_DATA_INVALID", "base=" + base.getAbsolutePath()
                    + " commonExists=" + common.isFile() + " readable=" + common.canRead(), null);
            fail("The staged BFG base directory or _common.resources file is missing.");
            return;
        }
        BfgDiagnostics.info(this, "BFG_GAME_DATA_READY", "gameRoot=" + gameRoot.getAbsolutePath()
                + " base=" + base.getAbsolutePath() + " primaryBytes=" + common.length()
                + " userRoot=" + userRoot.getAbsolutePath());
        updateStartupStage("Waiting for the graphics engine…");
    }

    private FrameLayout createStartupOverlay() {
        FrameLayout overlay = new FrameLayout(this);
        overlay.setBackgroundColor(Color.rgb(16, 19, 24));
        overlay.setClickable(true);
        overlay.setFocusable(true);

        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setGravity(Gravity.CENTER_HORIZONTAL);
        content.setPadding(dp(28), dp(28), dp(28), dp(28));

        ProgressBar spinner = new ProgressBar(this);
        spinner.setIndeterminate(true);
        spinner.setIndeterminateTintList(android.content.res.ColorStateList.valueOf(Color.rgb(255, 136, 0)));
        LinearLayout.LayoutParams spinnerParams = new LinearLayout.LayoutParams(dp(48), dp(48));
        spinnerParams.bottomMargin = dp(26);
        content.addView(spinner, spinnerParams);

        TextView heading = new TextView(this);
        heading.setText("DOOM 3 BFG EDITION");
        heading.setTextColor(Color.WHITE);
        heading.setTextSize(19f);
        heading.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        heading.setGravity(Gravity.CENTER);
        content.addView(heading, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        startupStageText = new TextView(this);
        startupStageText.setText("Preparing the engine…");
        startupStageText.setTextColor(Color.rgb(177, 186, 198));
        startupStageText.setTextSize(14f);
        startupStageText.setGravity(Gravity.CENTER);
        startupStageText.setPadding(0, dp(12), 0, 0);
        content.addView(startupStageText, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        FrameLayout.LayoutParams contentParams = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.CENTER);
        overlay.addView(content, contentParams);
        return overlay;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void updateStartupStage(String stage) {
        if (startupStageText == null || stage == null) return;
        runOnUiThread(() -> {
            if (startupStageText != null && startupOverlay != null) startupStageText.setText(stage);
        });
    }

    private void hideStartupOverlay(String reason) {
        runOnUiThread(() -> {
            if (startupOverlay == null) return;
            long elapsed = startupOverlayStartedAt == 0L ? -1L
                    : Math.max(0L, SystemClock.elapsedRealtime() - startupOverlayStartedAt);
            BfgDiagnostics.info(this, "BFG_STARTUP_OVERLAY_DISMISSED",
                    "reason=" + reason + " elapsedMs=" + elapsed);
            if (startupOverlay.getParent() instanceof FrameLayout) {
                ((FrameLayout) startupOverlay.getParent()).removeView(startupOverlay);
            }
            startupOverlay = null;
            startupStageText = null;
        });
    }

    /** Called by the Q3E JNI callback when the native game publishes its first state. */
    public void onNativeGameStateChanged(int state) {
        if (nativeGameStateObserved) return;
        nativeGameStateObserved = true;
        BfgDiagnostics.info(this, "BFG_FIRST_NATIVE_GAME_STATE", "state=" + state);
        hideStartupOverlay("native-game-state");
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
        BfgDiagnostics.info(this, "BFG_USER_FOLDERS_READY", "userRoot=" + root.getAbsolutePath());
    }

    @Override public void surfaceCreated(SurfaceHolder holder) {
        latestSurface = holder.getSurface();
        Q3E.surface = latestSurface;
        BfgDiagnostics.info(this, "BFG_SURFACE_CREATED", "valid=" + (latestSurface != null && latestSurface.isValid()));
    }

    @Override public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        latestSurface = holder.getSurface();
        Q3E.surface = latestSurface;
        BfgDiagnostics.info(this, "BFG_SURFACE_CHANGED", "width=" + width + " height=" + height
                + " valid=" + (latestSurface != null && latestSurface.isValid())
                + " nativeInitialized=" + nativeInitialized + " destroyed=" + destroyed);
        if (width <= 0 || height <= 0 || !latestSurface.isValid() || destroyed) return;
        updateStartupStage("Starting the renderer…");
        if (!nativeInitialized) startNativeEngine(width, height);
        else {
            try {
                Q3EJNI.SetSurface(latestSurface);
                BfgDiagnostics.info(this, "BFG_SURFACE_REBOUND", "width=" + width + " height=" + height);
            } catch (Throwable error) {
                BfgDiagnostics.error(this, "BFG_SURFACE_REBIND_FAILED", "width=" + width + " height=" + height, error);
                fail("Could not reconnect the DOOM 3 BFG render surface.");
            }
        }
    }

    @Override public void surfaceDestroyed(SurfaceHolder holder) {
        BfgDiagnostics.info(this, "BFG_SURFACE_DESTROYED", "nativeInitialized=" + nativeInitialized);
        latestSurface = null;
        Q3E.surface = null;
        if (nativeInitialized) {
            try { Q3EJNI.SetSurface(null); }
            catch (Throwable error) { BfgDiagnostics.error(this, "BFG_SURFACE_DESTROY_CALLBACK_FAILED", "", error); }
        }
    }

    private void startNativeEngine(int width, int height) {
        if (nativeInitialized || destroyed) return;
        BfgDiagnostics.info(this, "BFG_NATIVE_START_REQUESTED", "width=" + width + " height=" + height);
        try {
            ensureUserFolders();
            File engine = engineCore == null ? null : engineCore.engineLibrary;
            File nativeDirectory = engineCore == null ? null : engineCore.nativeLibraryDirectory;
            if (engine == null || !engine.isFile() || !engine.canRead()
                    || nativeDirectory == null || !nativeDirectory.isDirectory()) {
                throw new IllegalStateException("The verified DOOM 3 BFG Engine Core library directory is unavailable.");
            }
            BfgDiagnostics.info(this, "BFG_NATIVE_LIBRARY_CHECK", "path=" + engine.getAbsolutePath()
                    + " exists=" + engine.isFile() + " readable=" + engine.canRead() + " bytes=" + engine.length()
                    + " coreVersion=" + engineCore.version
                    + " nativeDir=" + nativeDirectory.getAbsolutePath());
            String command = commandLine();
            int refreshRate = 60;
            try {
                if (getDisplay() != null) refreshRate = Math.max(30, Math.round(getDisplay().getRefreshRate()));
            } catch (Exception ignored) { }
            File baseDirectory = new File(gameRoot, "base").getCanonicalFile();
            BfgDiagnostics.prepareNativeOutputFiles(this, baseDirectory);
            nativeOutputMonitor = new BfgDiagnostics.NativeOutputMonitor(this, baseDirectory);
            nativeOutputMonitor.start();
            BfgDiagnostics.info(this, "BFG_NATIVE_OUTPUT_REDIRECT_READY",
                    "stdout=" + new File(baseDirectory, "stdout.txt").getAbsolutePath()
                            + " stderr=" + new File(baseDirectory, "stderr.txt").getAbsolutePath()
                            + " enabled=true");
            BfgDiagnostics.info(this, "BFG_NATIVE_INITIALIZATION_STARTED", "width=" + width + " height=" + height
                    + " engine=" + engine.getAbsolutePath() + " base=" + baseDirectory.getAbsolutePath()
                    + " refreshRate=" + refreshRate + " signalHandler=" + SIGNAL_HANDLER_BACKTRACE);
            boolean ready = Q3EJNI.init(
                    engine.getAbsolutePath(), nativeDirectory.getAbsolutePath(),
                    width, height, gameRoot.getAbsolutePath(), "base", command,
                    latestSurface, 0x8888, 24, 0, 0x00030000,
                    true, SIGNAL_HANDLER_BACKTRACE, false, refreshRate, userRoot.getAbsolutePath(),
                    false, 0, false, 0, false);
            BfgDiagnostics.info(this, "BFG_NATIVE_INITIALIZATION_RESULT", "ready=" + ready);
            if (!ready) throw new IllegalStateException("The BFG native engine rejected its initialization request.");
            nativeInitialized = true;
            BfgDiagnostics.info(this, "BFG_NATIVE_THREAD_START_REQUESTED", "engineInitialization=ready");
            long nativeThread = Q3EJNI.StartThread();
            if (nativeThread == 0L) throw new IllegalStateException("The BFG native game thread was not created.");
            nativeThreadStarted = true;
            nativeThreadHandle = nativeThread;
            nativeThreadStartedAt = SystemClock.elapsedRealtime();
            BfgDiagnostics.info(this, "BFG_NATIVE_THREAD_STARTED", "nativeThread=" + nativeThread);
            updateStartupStage("Loading game resources…");
            diagnosticsHandler.removeCallbacks(nativeActivityHeartbeat);
            diagnosticsHandler.postDelayed(nativeActivityHeartbeat, 10_000L);
        } catch (Throwable error) {
            BfgDiagnostics.error(this, "BFG_NATIVE_START_FAILED", "", error);
            fail("Could not start DOOM 3 BFG: " + safeMessage(error));
        }
    }

    private String commandLine() {
        return "doom3bfg +set fs_basepath " + quote(gameRoot.getAbsolutePath())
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
        BfgDiagnostics.error(this, "BFG_ACTIVITY_FAILED", message, null);
        hideStartupOverlay("startup-failed");
        android.util.Log.e("OAgin-BFG", message);
        runOnUiThread(() -> {
            android.widget.Toast.makeText(this, message, android.widget.Toast.LENGTH_LONG).show();
            finish();
        });
    }

    public View getRenderView() { return renderView; }
    public View getInputAnchor() { return inputAnchor; }

    @Override protected void onPause() {
        activityResumed = false;
        BfgDiagnostics.info(this, "BFG_ACTIVITY_PAUSED", "nativeInitialized=" + nativeInitialized
                + " nativeThreadStarted=" + nativeThreadStarted + " windowFocus=" + hasWindowFocus());
        if (nativeInitialized) {
            try { Q3EJNI.OnPause(); } catch (Throwable ignored) { }
        }
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        activityResumed = true;
        BfgDiagnostics.info(this, "BFG_ACTIVITY_RESUMED", "nativeInitialized=" + nativeInitialized
                + " nativeThreadStarted=" + nativeThreadStarted + " windowFocus=" + hasWindowFocus());
        if (nativeInitialized) {
            try { Q3EJNI.OnResume(); } catch (Throwable ignored) { }
        }
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        BfgDiagnostics.info(this, "BFG_WINDOW_FOCUS_CHANGED",
                "hasFocus=" + hasFocus + " nativeInitialized=" + nativeInitialized
                        + " nativeThreadStarted=" + nativeThreadStarted);
    }

    @Override protected void onDestroy() {
        destroyed = true;
        diagnosticsHandler.removeCallbacks(nativeActivityHeartbeat);
        hideStartupOverlay("activity-destroyed");
        if (nativeThreadStarted) {
            try { Q3EJNI.NotifyExit(); } catch (Throwable ignored) { }
            try { Q3EJNI.StopThread(); } catch (Throwable ignored) { }
            nativeThreadStarted = false;
        }
        if (nativeInitialized) {
            try { Q3EJNI.shutdown(); }
            catch (Throwable error) { BfgDiagnostics.error(this, "BFG_NATIVE_SHUTDOWN_FAILED", "", error); }
            nativeInitialized = false;
        }
        if (nativeOutputMonitor != null) {
            nativeOutputMonitor.stop();
            nativeOutputMonitor = null;
        }
        BfgDiagnostics.info(this, "BFG_ACTIVITY_DESTROYED",
                "nativeThreadStopped=" + !nativeThreadStarted + " nativeThreadHandle=" + nativeThreadHandle
                        + " uptimeMs=" + (nativeThreadStartedAt == 0L ? -1L
                        : Math.max(0L, SystemClock.elapsedRealtime() - nativeThreadStartedAt)));
        if (callbacks != null) callbacks.shutdown();
        Q3E.activity = null;
        Q3E.gameView = null;
        Q3E.surface = null;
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
