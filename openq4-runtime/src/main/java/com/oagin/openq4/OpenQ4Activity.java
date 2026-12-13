// OAgin Android host for the upstream openQ4 GLES3/SDL3 runtime.
// SPDX-License-Identifier: GPL-3.0-or-later
package com.oagin.openq4;

import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.os.Bundle;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;
import android.view.KeyEvent;
import android.view.View;

import com.oagin.openq4.sdl.SDLActivity;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * Minimal OAgin game host. Retail data is supplied by the user and stays in the
 * per-profile private staging tree. The upstream launcher/setup application is
 * intentionally not imported; this Activity owns only a single-player session.
 */
public final class OpenQ4Activity extends SDLActivity {
    private static final String TAG = "OAgin.openQ4";
    private static final String EXTRA_GAME_ROOT = "com.oagin.openq4.extra.GAME_ROOT";
    private static final String EXTRA_USER_ROOT = "com.oagin.openq4.extra.USER_ROOT";

    @Override
    protected void onCreate(Bundle state) {
        StorageSession.INSTANCE.activityCreated(this);
        super.onCreate(state);
        applyLandscape();
    }

    @Override
    protected void onResume() {
        super.onResume();
        applyLandscape();
    }

    private void applyLandscape() {
        if (getRequestedOrientation() != ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE) {
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        }
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE |
                View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN |
                View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override
    protected void onDestroy() {
        try {
            super.onDestroy();
        } finally {
            StorageSession.INSTANCE.activityDestroyed(this);
        }
    }

    @Override
    protected void main() {
        try {
            if (!StorageSession.INSTANCE.beginEngine(this)) return;
        } catch (InterruptedException cancelled) {
            Thread.currentThread().interrupt();
            return;
        }
        try {
            super.main();
        } finally {
            StorageSession.INSTANCE.endEngine(this);
        }
    }

    @Override
    protected String[] getLibraries() {
        return new String[] { "SDL3", "quake4" };
    }

    /** Called by the engine thread when the game enters the foreground. */
    public float[] getTouchSetup() {
        String saved = getSharedPreferences("setup", MODE_PRIVATE)
                .getString(TouchSettings.SAVED, null);
        return saved == null ? null : TouchSettings.decode(saved).engineValues();
    }

    /** Applied touch-layout record; drafts are never passed to the native engine. */
    public String getTouchLayout() {
        TouchLayout.Record saved = TouchLayout.Record.decode(
                getSharedPreferences("setup", MODE_PRIVATE).getString(TouchLayout.SAVED, null));
        return saved == null ? null : saved.encode();
    }

    /** Applied interface-scale settings, resolved against the current Android configuration. */
    public String getInterfaceSetup() {
        InterfaceSettings saved = InterfaceSettings.decodeOrNull(
                getSharedPreferences("setup", MODE_PRIVATE).getString(InterfaceSettings.SAVED, null));
        Configuration config = getResources().getConfiguration();
        return saved == null ? null
                : saved.engineValues(config.smallestScreenWidthDp >= 600, config.fontScale);
    }

    @Override
    protected boolean onUnhandledMessage(int command, Object param) {
        // The upstream Activity uses this message to open its separate setup app.
        // OAgin has no second launcher Activity, so consume it and keep the game alive.
        if (command == COMMAND_USER) {
            Log.i(TAG, "Ignored upstream setup-page request; configure touch controls in OAgin.");
            return true;
        }
        return super.onUnhandledMessage(command, param);
    }

    @Override
    public void setOrientationBis(int width, int height, boolean resizable, String hint) {
        runOnUiThread(this::applyLandscape);
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (isFinishing()) return;
        if (mBrokenLibraries || !mActivityCreated) {
            finish();
            return;
        }
        SDLActivity.onNativeKeyDown(KeyEvent.KEYCODE_BACK);
        SDLActivity.onNativeKeyUp(KeyEvent.KEYCODE_BACK);
    }

    /** Preserves the low-memory level; the native bridge stores it atomically. */
    private static native void nativeTrimMemoryLevel(int level);

    @Override
    public void onTrimMemory(int level) {
        if (!mBrokenLibraries && mActivityCreated) {
            try {
                nativeTrimMemoryLevel(level);
            } catch (UnsatisfiedLinkError unavailable) {
                Log.w(TAG, "Native memory notification is not available yet.", unavailable);
            }
        }
        super.onTrimMemory(level);
    }

    @Override
    protected String[] getArguments() {
        try {
            File gameRoot = requiredPrivateDirectory(EXTRA_GAME_ROOT);
            File userRoot = requiredPrivateDirectory(EXTRA_USER_ROOT);
            File q4base = new File(gameRoot, "q4base").getCanonicalFile();
            ensureDescendant(gameRoot, q4base, "q4base");
            if (!q4base.isDirectory() || !new File(q4base, "pak001.pk4").isFile()) {
                throw new IOException("The private Quake 4 q4base directory is incomplete.");
            }

            requireDirectory(userRoot);
            requireDirectory(new File(userRoot, "logs"));
            requireDirectory(new File(userRoot, "savegames"));
            requireDirectory(new File(userRoot, "screenshots"));
            File sessionRoot = userRoot.getParentFile();
            if (sessionRoot == null) throw new IOException("The Quake 4 profile session directory is missing.");
            File cacheRoot = new File(sessionRoot, "cache");
            requireDirectory(cacheRoot);

            // The engine's retail search path, writable data, packaged overlays and
            // native modules stay separate. No commercial PK4 is embedded in the APK.
            File contentRoot = PackageStorage.extract(getAssets(), getFilesDir());
            Os.setenv("OPENQ4_SAVE_ROOT", userRoot.getAbsolutePath(), true);
            Os.setenv("OPENQ4_NATIVE_LIBS", getApplicationInfo().nativeLibraryDir, true);
            Os.setenv("OPENQ4_CONTENT_ROOT", contentRoot.getAbsolutePath(), true);

            List<String> args = new ArrayList<>(Arrays.asList(
                    "+set", "fs_basepath", gameRoot.getAbsolutePath(),
                    "+set", "fs_savepath", userRoot.getAbsolutePath(),
                    "+set", "fs_cachepath", cacheRoot.getAbsolutePath(),
                    "+set", "fs_game", "baseoq4",
                    "+set", "si_gameType", "singleplayer",
                    "+set", "ui_autoJoin", "0",
                    "+set", "net_serverDedicated", "0",
                    "+set", "net_port", "0",
                    "+set", "r_renderApi", "gles",
                    "+set", "r_renderer", "glesd3",
                    "+set", "r_fullscreen", "0",
                    "+set", "in_tty", "0",
                    "+set", "logFile", "2",
                    "+set", "logFileName", "logs/openq4.log"));
            return args.toArray(new String[0]);
        } catch (IOException | ErrnoException failure) {
            Log.e(TAG, "Could not prepare the Quake 4 private runtime.", failure);
            throw new IllegalStateException("Could not prepare Quake 4 storage: " + failure.getMessage(), failure);
        }
    }

    private File requiredPrivateDirectory(String extra) throws IOException {
        String raw = getIntent() == null ? null : getIntent().getStringExtra(extra);
        if (raw == null || raw.trim().isEmpty()) throw new IOException("Required private launch path is missing.");
        File candidate = new File(raw).getCanonicalFile();
        File filesRoot = getFilesDir().getCanonicalFile();
        ensureDescendant(filesRoot, candidate, "launch path");
        if (!candidate.isDirectory()) throw new IOException("Private launch directory does not exist: " + candidate);
        return candidate;
    }

    private static void ensureDescendant(File root, File child, String label) throws IOException {
        String rootPath = root.getCanonicalPath();
        String childPath = child.getCanonicalPath();
        if (childPath.equals(rootPath) || !childPath.startsWith(rootPath + File.separator)) {
            throw new IOException(label + " is outside OAgin's private storage.");
        }
    }

    private static void requireDirectory(File directory) throws IOException {
        if (!directory.exists() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create directory: " + directory);
        }
        if (!directory.isDirectory() || !directory.canWrite()) {
            throw new IOException("Directory is not writable: " + directory);
        }
    }
}
