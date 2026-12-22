package com.oagin.rtcw;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.widget.TextView;

import java.io.File;

/** Validates the staged RTCW data before SDL loads any native library. */
public final class RtcwLaunchActivity extends Activity {
    private static final String TAG = "OAgin.RTCW";
    public static final String EXTRA_GAME_ID = "oagin.rtcw.game_id";
    public static final String EXTRA_GAME_ROOT = "oagin.rtcw.game_root";
    public static final String EXTRA_HOME_DIRECTORY = "oagin.rtcw.home_directory";
    public static final String EXTRA_ARGUMENTS = "oagin.rtcw.arguments";

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().getDecorView().setSystemUiVisibility(
                5894 | 1024 | 512 | 4096);
        String gameId = getIntent() == null ? null : getIntent().getStringExtra(EXTRA_GAME_ID);
        String error = validate(getIntent());
        if (error != null) {
            Log.e(TAG, "RTCW launch rejected: " + error);
            showError(error);
            return;
        }
        Intent sdl = new Intent(this, RtcwSdlActivity.class);
        sdl.putExtras(getIntent().getExtras());
        try {
            startActivity(sdl);
            finish();
        } catch (RuntimeException failure) {
            Log.e(TAG, "Could not start RTCW SDL host for " + gameId, failure);
            showError("Az RTCW SDL natív felület nem indítható: " + safe(failure.getMessage()));
        }
    }

    private static String validate(Intent intent) {
        if (intent == null || !"rtcw-sp".equals(intent.getStringExtra(EXTRA_GAME_ID))) {
            return "Hiányzó vagy nem támogatott RTCW játékmód. Jelenleg csak az egyjátékos kampány érhető el.";
        }
        String rootValue = intent.getStringExtra(EXTRA_GAME_ROOT);
        String homeValue = intent.getStringExtra(EXTRA_HOME_DIRECTORY);
        String[] args = intent.getStringArrayExtra(EXTRA_ARGUMENTS);
        if (rootValue == null || homeValue == null || args == null) return "Hiányos RTCW indítási adatok.";
        try {
            File root = new File(rootValue).getCanonicalFile();
            File home = new File(homeValue).getCanonicalFile();
            File session = root.getParentFile();
            if (session == null || !session.isDirectory()) return "Az OAgin privát profilkönyvtára hiányzik.";
            if (!root.getName().equals("game-incoming") || !root.isDirectory()) {
                return "Az RTCW játékadatok nem a kiválasztott privát profilban vannak.";
            }
            if (!isInside(home, session) || !home.isDirectory()) {
                return "Az RTCW mentési könyvtár a privát profilon kívülre mutat.";
            }
            RtcwGameDataValidator.validate(root);
            for (String arg : args) {
                if (arg == null || arg.indexOf((char) 0) >= 0) return "Érvénytelen RTCW indítási argumentum.";
            }
        } catch (Exception failure) {
            return safe(failure.getMessage());
        }
        return null;
    }

    private static boolean isInside(File child, File root) throws java.io.IOException {
        return child.getCanonicalPath().startsWith(root.getCanonicalPath() + File.separator);
    }

    private static String safe(String value) {
        if (value == null || value.trim().isEmpty()) return "ismeretlen hiba";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }

    private void showError(String message) {
        TextView view = new TextView(this);
        view.setTextColor(0xffff8800);
        view.setTextSize(16);
        view.setGravity(Gravity.CENTER);
        view.setPadding(32, 32, 32, 32);
        view.setText("OAgin – Return to Castle Wolfenstein\n\n" + message
                + "\n\nImportáld a saját, jogszerűen beszerzett RTCW főjátékfájlokat.");
        setContentView(view);
    }
}