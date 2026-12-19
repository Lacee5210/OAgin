package com.oagin.quake4;

import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.graphics.Color;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;

import com.oagin.quake4.sdl.SDLActivity;

import java.io.File;
import java.io.IOException;

/** OAgin's isolated SDL3 host; native Quake 4 input also supplies the first-party touch HUD. */
public final class Quake4Activity extends SDLActivity {
    private volatile FrameLayout startupOverlay;
    private TextView startupStageText;
    private volatile boolean nativeTitleReceived;
    private long startupOverlayShownAt;
    private final Handler startupUi = new Handler(Looper.getMainLooper());

    @Override protected void onSdlContentReady() {
        super.onSdlContentReady();
        showStartupOverlay();
        if (nativeTitleReceived) hideStartupOverlay("native-title-before-overlay");
    }

    @Override protected void onNativeActivityTitleChanged(String title) {
        super.onNativeActivityTitleChanged(title);
        if (title == null || title.trim().isEmpty()) return;
        nativeTitleReceived = true;
        Log.i("OAgin-Quake4", "SDL_NATIVE_WINDOW_TITLE_READY title=" + title);
        hideStartupOverlay("native-window-title");
    }

    private void showStartupOverlay() {
        if (mLayout == null || startupOverlay != null) return;
        startupOverlay = new FrameLayout(this);
        startupOverlay.setBackgroundColor(Color.rgb(16, 19, 24));
        startupOverlay.setClickable(true);
        startupOverlay.setFocusable(true);

        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setGravity(Gravity.CENTER_HORIZONTAL);
        int padding = dp(28);
        content.setPadding(padding, padding, padding, padding);

        ProgressBar spinner = new ProgressBar(this);
        spinner.setIndeterminate(true);
        spinner.setIndeterminateTintList(android.content.res.ColorStateList.valueOf(Color.rgb(255, 136, 0)));
        LinearLayout.LayoutParams spinnerParams = new LinearLayout.LayoutParams(dp(48), dp(48));
        spinnerParams.bottomMargin = dp(26);
        content.addView(spinner, spinnerParams);

        TextView heading = new TextView(this);
        heading.setText("QUAKE 4");
        heading.setTextColor(Color.WHITE);
        heading.setTextSize(20f);
        heading.setTypeface(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD);
        heading.setGravity(Gravity.CENTER);
        content.addView(heading, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        startupStageText = new TextView(this);
        startupStageText.setText("Starting the SDL3 engine…");
        startupStageText.setTextColor(Color.rgb(177, 186, 198));
        startupStageText.setTextSize(14f);
        startupStageText.setGravity(Gravity.CENTER);
        startupStageText.setPadding(0, dp(12), 0, 0);
        content.addView(startupStageText, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        startupOverlay.addView(content, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.CENTER));
        mLayout.addView(startupOverlay, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        startupOverlayShownAt = android.os.SystemClock.elapsedRealtime();
        Log.i("OAgin-Quake4", "QUAKE4_STARTUP_OVERLAY_SHOWN");
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void hideStartupOverlay(String reason) {
        if (startupOverlay == null) return;
        startupUi.post(() -> {
            FrameLayout overlay = startupOverlay;
            if (overlay == null) return;
            long elapsed = startupOverlayShownAt == 0L ? -1L
                    : Math.max(0L, android.os.SystemClock.elapsedRealtime() - startupOverlayShownAt);
            if (overlay.getParent() instanceof ViewGroup) ((ViewGroup) overlay.getParent()).removeView(overlay);
            startupOverlay = null;
            startupStageText = null;
            Log.i("OAgin-Quake4", "QUAKE4_STARTUP_OVERLAY_DISMISSED reason=" + reason + " elapsedMs=" + elapsed);
        });
    }

    @Override protected void onDestroy() {
        hideStartupOverlay("activity-destroyed");
        super.onDestroy();
    }

    @Override protected String[] getLibraries() {
        // Keep the NDK r30 C++ ABI private to the :quake4 process.
        return new String[]{"OQ4Cxx", "SDL3", "quake4"};
    }

    /** No saved touch preference exists yet; let the engine apply its native defaults. */
    public float[] getTouchSetup() { return null; }
    public String getTouchLayout() { return null; }
    public String getInterfaceSetup() { return null; }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String dataPath = getIntent().getStringExtra(Quake4RuntimeSpec.EXTRA_DATA_DIRECTORY);
        String userPath = getIntent().getStringExtra(Quake4RuntimeSpec.EXTRA_USER_DIRECTORY);
        boolean multiplayer = getIntent().getBooleanExtra(Quake4RuntimeSpec.EXTRA_MULTIPLAYER, false);
        try {
            File data = requirePrivateDirectory(dataPath, "game-incoming");
            File user = requirePrivateDirectory(userPath, "user-data");
            File q4base = new File(data, "q4base").getCanonicalFile();
            if (!q4base.isDirectory() || !q4base.getPath().startsWith(data.getCanonicalPath() + File.separator)) {
                throw new IOException("The staged q4base directory is unavailable.");
            }
            File save = new File(user, "saves");
            File logs = new File(user, "logs");
            File cache = new File(getCacheDir(), "quake4");
            requireDirectory(save); requireDirectory(logs); requireDirectory(cache);
            // The redistributable overlay is read from the installed Quake 4 Core; no APK asset copy remains.
            File contentRoot = Quake4PackageStorage.verifyInstalledCoreContent(getFilesDir(), getCacheDir());
            setEnvironmentVariable("OPENQ4_SAVE_ROOT", user.getAbsolutePath());
            setEnvironmentVariable("OPENQ4_NATIVE_LIBS", getApplicationInfo().nativeLibraryDir);
            setEnvironmentVariable("OPENQ4_CONTENT_ROOT", contentRoot.getAbsolutePath());
            return new String[]{
                    "+set", "fs_basepath", data.getAbsolutePath(),
                    "+set", "fs_savepath", user.getAbsolutePath(),
                    "+set", "fs_cachepath", cache.getAbsolutePath(),
                    "+set", "fs_game", "baseoq4",
                    "+set", "si_gameType", multiplayer ? "DM" : "singleplayer",
                    "+set", "ui_autoJoin", "0",
                    "+set", "r_renderApi", "gles",
                    "+set", "r_renderer", "glesd3",
                    "+set", "r_fullscreen", "1",
                    "+set", "in_tty", "0",
                    "+set", "logFile", "2",
                    "+set", "logFileName", "logs/openq4.log"
            };
        } catch (IOException failure) {
            throw new IllegalStateException("Could not prepare Quake 4 profile storage.", failure);
        }
    }

    private static void setEnvironmentVariable(String name, String value) throws IOException {
        try {
            Os.setenv(name, value, true);
        } catch (ErrnoException failure) {
            throw new IOException("Could not set Quake 4 environment variable: " + name, failure);
        }
    }

    private File requirePrivateDirectory(String path, String expectedName) throws IOException {
        if (path == null || path.isEmpty()) throw new IOException("The private Quake 4 " + expectedName + " path is missing.");
        File candidate = new File(path).getCanonicalFile();
        File allowed = new File(getFilesDir(), "oagin/runtime-staging/quake4_quake4").getCanonicalFile();
        if (!candidate.getName().equals(expectedName) ||
                !candidate.getPath().startsWith(allowed.getPath() + File.separator) || !candidate.isDirectory()) {
            throw new IOException("The Quake 4 " + expectedName + " path is outside the OAgin profile.");
        }
        return candidate;
    }

    private static void requireDirectory(File directory) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create Quake 4 directory: " + directory.getName());
        }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().getDecorView().setSystemUiVisibility(5894 | 512 | 1024);
    }
}
