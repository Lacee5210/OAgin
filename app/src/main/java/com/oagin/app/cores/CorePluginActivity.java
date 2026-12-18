package com.oagin.app.cores;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.pm.ActivityInfo;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;

import org.json.JSONObject;
import com.oagin.app.storage.OAginLogger;

import java.io.File;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Generic Android host for all newly developed Core Host ABI v1 engines.
 * Core archives provide native engine code only; this APK-owned Activity provides
 * the Android Surface, input and Activity lifecycle contract.
 */
public final class CorePluginActivity extends Activity implements SurfaceHolder.Callback {
    private static final AtomicInteger ACTIVE_HOST_ACTIVITIES = new AtomicInteger(0);
    public static final String EXTRA_ENGINE_ID = "com.oagin.core.ENGINE_ID";
    public static final String EXTRA_CORE_BUILD = "com.oagin.core.CORE_BUILD";
    public static final String EXTRA_ENTRYPOINT = "com.oagin.core.ENTRYPOINT";
    public static final String EXTRA_LAUNCH_JSON = "com.oagin.core.LAUNCH_JSON";

    private String engineId;
    private long pluginHandle;
    private long instanceHandle;
    private boolean hostPaused;
    private boolean surfaceAvailable;
    private boolean destroyed;
    private SurfaceView surfaceView;
    private boolean hostActivityCounted;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        ACTIVE_HOST_ACTIVITIES.incrementAndGet();
        hostActivityCounted = true;
        OAginLogger.initialize(this);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        applyImmersiveMode();

        try {
            startCorePlugin();
        } catch (Exception | LinkageError failure) {
            showFailure(failure.getMessage());
        }
    }

    private void startCorePlugin() throws Exception {
        engineId = getIntent().getStringExtra(EXTRA_ENGINE_ID);
        long requestedBuild = getIntent().getLongExtra(EXTRA_CORE_BUILD, -1L);
        String requestedEntrypoint = getIntent().getStringExtra(EXTRA_ENTRYPOINT);
        String launchJson = getIntent().getStringExtra(EXTRA_LAUNCH_JSON);
        if ("nfsmw-pc".equals(engineId)) {
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        }
        if (engineId == null || !engineId.matches("[a-z0-9][a-z0-9-]{0,79}")
                || requestedBuild <= 0 || requestedEntrypoint == null || launchJson == null) {
            throw new IOException("Core Host launch request is incomplete.");
        }

        // Re-read the active pointer and re-hash/load the complete native dependency set.
        EngineCoreInstaller.InstalledCore installed = EngineCoreLoader.load(this, engineId);
        if (installed.buildNumber != requestedBuild) {
            throw new IOException("A different Core version is active. Reopen the game after refreshing the Core.");
        }
        CorePluginDescriptor descriptor = CorePluginDescriptor.fromInstalled(this, installed);
        if (descriptor == null) throw new IOException("Installed Core does not support the OAgin Core Host API.");
        File entrypoint = descriptor.entrypointFile(installed);
        File requestedFile = new File(requestedEntrypoint).getCanonicalFile();
        if (!entrypoint.getCanonicalFile().equals(requestedFile)) {
            throw new IOException("Core plugin entrypoint does not match the verified installed manifest.");
        }

        JSONObject request = new JSONObject(launchJson);
        if (request.optInt("hostApiVersion", -1) != CorePluginDescriptor.HOST_API_VERSION
                || !engineId.equals(request.optString("engineId", ""))
                || !request.optString("gameId", "").matches("[a-z0-9][a-z0-9_-]{0,79}")) {
            throw new IOException("Core Host launch request does not match ABI v1.");
        }
        if (descriptor.game(request.optString("gameId", "")) == null) {
            throw new IOException("The installed Core does not support the requested game mode.");
        }

        pluginHandle = CorePluginNativeBridge.nativeLoad(entrypoint.getAbsolutePath(), engineId);
        if (pluginHandle == 0) throw new IOException(CorePluginNativeBridge.nativeLastError(0, 0));
        instanceHandle = CorePluginNativeBridge.nativeCreate(pluginHandle, launchJson);
        if (instanceHandle == 0) throw new IOException(CorePluginNativeBridge.nativeLastError(pluginHandle, 0));

        surfaceView = new SurfaceView(this);
        surfaceView.setFocusable(true);
        surfaceView.setFocusableInTouchMode(true);
        surfaceView.getHolder().addCallback(this);
        FrameLayout root = new FrameLayout(this);
        root.addView(surfaceView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        if ("nfsmw-pc".equals(engineId)) {
            NfsmwPcTouchOverlayView controls = new NfsmwPcTouchOverlayView(this);
            controls.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            root.addView(controls, new FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        }
        setContentView(root);
        surfaceView.requestFocus();
        OAginLogger.info("CORE_PLUGIN_HOST_STARTED", "engineId=" + engineId
                + " build=" + installed.buildNumber + " hostApi=1");
    }

    private void applyImmersiveMode() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override public void surfaceCreated(SurfaceHolder holder) {
        if (instanceHandle == 0 || destroyed || holder.getSurface() == null || !holder.getSurface().isValid()) return;
        surfaceAvailable = true;
        CorePluginNativeBridge.nativeSurfaceCreated(pluginHandle, instanceHandle, holder.getSurface());
    }

    @Override public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        if (instanceHandle == 0 || destroyed || !surfaceAvailable || width <= 0 || height <= 0) return;
        CorePluginNativeBridge.nativeSurfaceChanged(pluginHandle, instanceHandle, width, height);
    }

    @Override public void surfaceDestroyed(SurfaceHolder holder) {
        if (instanceHandle == 0 || destroyed || !surfaceAvailable) return;
        surfaceAvailable = false;
        CorePluginNativeBridge.nativeSurfaceDestroyed(pluginHandle, instanceHandle);
    }

    @Override public boolean dispatchTouchEvent(MotionEvent event) {
        if (instanceHandle == 0 || destroyed) return super.dispatchTouchEvent(event);
        if (event.getPointerCount() <= 0) return true;
        final int action = event.getActionMasked();
        final int actionIndex = Math.max(0, Math.min(event.getActionIndex(), event.getPointerCount() - 1));
        if (action == MotionEvent.ACTION_MOVE) {
            for (int i = 0; i < event.getPointerCount(); i++) sendTouch(event, i, action);
        } else {
            sendTouch(event, actionIndex, action);
        }
        // Capture the complete gesture here: a child SurfaceView must not swallow a
        // pointer-up/cancel event after the plugin received its pointer-down.
        return true;
    }

    private void sendTouch(MotionEvent event, int index, int action) {
        CorePluginNativeBridge.nativeTouch(pluginHandle, instanceHandle, action,
                event.getPointerId(index), event.getX(index), event.getY(index),
                event.getPressure(index), event.getSource());
    }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (instanceHandle != 0 && !destroyed
                && event.getKeyCode() != KeyEvent.KEYCODE_VOLUME_UP
                && event.getKeyCode() != KeyEvent.KEYCODE_VOLUME_DOWN
                && event.getKeyCode() != KeyEvent.KEYCODE_VOLUME_MUTE) {
            boolean handled = CorePluginNativeBridge.nativeKey(pluginHandle, instanceHandle, event.getAction(),
                    event.getSource(), event.getKeyCode(), event.getScanCode(),
                    event.getUnicodeChar(), event.getMetaState(), event.getRepeatCount());
            if (handled) return true;
        }
        // In particular, an unhandled Android BACK event keeps the platform's normal
        // close-game behavior instead of trapping the user inside the native host.
        return super.dispatchKeyEvent(event);
    }

    @Override public boolean dispatchGenericMotionEvent(MotionEvent event) {
        if (instanceHandle == 0 || destroyed) return super.dispatchGenericMotionEvent(event);
        boolean handled = CorePluginNativeBridge.nativeMotion(pluginHandle, instanceHandle, event.getAction(),
                event.getSource(), event.getX(), event.getY(),
                event.getAxisValue(MotionEvent.AXIS_X), event.getAxisValue(MotionEvent.AXIS_Y),
                event.getAxisValue(MotionEvent.AXIS_Z), event.getAxisValue(MotionEvent.AXIS_RZ),
                event.getAxisValue(MotionEvent.AXIS_HAT_X), event.getAxisValue(MotionEvent.AXIS_HAT_Y),
                event.getButtonState());
        return handled || super.dispatchGenericMotionEvent(event);
    }

    @Override protected void onResume() {
        super.onResume();
        hostPaused = false;
        if (instanceHandle != 0 && !destroyed) {
            CorePluginNativeBridge.nativeResume(pluginHandle, instanceHandle);
        }
        applyImmersiveMode();
    }

    @Override protected void onPause() {
        if (instanceHandle != 0 && !destroyed && !hostPaused) {
            hostPaused = true;
            CorePluginNativeBridge.nativePause(pluginHandle, instanceHandle);
        }
        super.onPause();
    }

    @Override protected void onDestroy() {
        destroyed = true;
        if (instanceHandle != 0) {
            if (surfaceAvailable) {
                CorePluginNativeBridge.nativeSurfaceDestroyed(pluginHandle, instanceHandle);
                surfaceAvailable = false;
            }
            CorePluginNativeBridge.nativeDestroy(pluginHandle, instanceHandle);
            instanceHandle = 0;
        }
        int remainingHostActivities = ACTIVE_HOST_ACTIVITIES.get();
        if (hostActivityCounted) {
            hostActivityCounted = false;
            remainingHostActivities = ACTIVE_HOST_ACTIVITIES.decrementAndGet();
        }
        super.onDestroy();
        // Only terminate the isolated process after its final Core Host Activity closes.
        // This releases System.load()'ed engine libraries without killing another game
        // Activity that may still be using the same host process.
        if (remainingHostActivities <= 0) {
            android.os.Process.killProcess(android.os.Process.myPid());
        }
    }

    private void showFailure(String detail) {
        OAginLogger.error("CORE_PLUGIN_HOST_FAILED",
                "engineId=" + engineId + " message=" + (detail == null ? "unknown error" : detail),
                null);
        new AlertDialog.Builder(this)
                .setTitle("Engine Core could not start")
                .setMessage((engineId == null ? "Engine" : engineId) + "\n\n"
                        + (detail == null || detail.trim().isEmpty() ? "Unknown Core Host error." : detail))
                .setPositiveButton("CLOSE", (dialog, which) -> finish())
                .setOnCancelListener(dialog -> finish())
                .show();
    }
}
