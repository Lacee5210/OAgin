package com.oagin.rtcw;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.widget.TextView;

import java.io.File;

/** Validates the private game directory before SDL loads any native RTCW library. */
public final class RtcwActivity extends Activity {
    private static final String TAG = "OAgin.RTCW";
    static final String EXTRA_GAME_ID = "oagin.rtcw.game_id";
    static final String EXTRA_GAME_ROOT = "oagin.rtcw.game_root";
    static final String EXTRA_HOME_DIRECTORY = "oagin.rtcw.home_directory";
    static final String EXTRA_ARGUMENTS = "oagin.rtcw.arguments";

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Intent incoming = getIntent();
        String gameId = incoming == null ? null : incoming.getStringExtra(EXTRA_GAME_ID);
        String rootPath = incoming == null ? null : incoming.getStringExtra(EXTRA_GAME_ROOT);
        String homePath = incoming == null ? null : incoming.getStringExtra(EXTRA_HOME_DIRECTORY);
        String error = validate(gameId, rootPath, homePath);
        if (error != null) {
            Log.e(TAG, "RTCW launch rejected: " + error);
            showError("A Return to Castle Wolfenstein indítása nem lehetséges.\n\n" + error);
            return;
        }
        Intent launch = new Intent(this, RtcwSdlActivity.class);
        launch.putExtra(EXTRA_GAME_ID, gameId);
        launch.putExtra(EXTRA_GAME_ROOT, rootPath);
        launch.putExtra(EXTRA_HOME_DIRECTORY, homePath);
        launch.putExtra(EXTRA_ARGUMENTS, incoming.getStringArrayExtra(EXTRA_ARGUMENTS));
        startActivity(launch);
        finish();
    }

    private String validate(String gameId, String rootPath, String homePath) {
        if (!"rtcw".equals(gameId)) return "Ismeretlen vagy hiányzó játékazonosító.";
        if (rootPath == null || homePath == null) return "Hiányzik a privát játékadat vagy mentési könyvtár.";
        try {
            File root = new File(rootPath).getCanonicalFile();
            File home = new File(homePath).getCanonicalFile();
            if (!root.isDirectory() || !home.isDirectory()) return "A játékadat vagy mentési könyvtár nem érhető el.";
            File expected = new File(root, "main").getCanonicalFile();
            if (!inside(expected, root) || !expected.isDirectory()) return "A main/ játékadatkönyvtár hiányzik.";
            String[] required = {"pak0.pk3", "sp_pak1.pk3", "sp_pak2.pk3", "sp_pak3.pk3", "sp_pak4.pk3"};
            for (String name : required) {
                File archive = new File(expected, name).getCanonicalFile();
                if (!inside(archive, expected) || !archive.isFile() || archive.length() < 22) {
                    return "Hiányzó vagy hibás játékcsomag: main/" + name;
                }
            }
            return null;
        } catch (Exception e) {
            return "A játékadatok biztonsági ellenőrzése sikertelen.";
        }
    }

    private static boolean inside(File child, File parent) throws java.io.IOException {
        return child.getCanonicalPath().startsWith(parent.getCanonicalPath() + File.separator);
    }

    private void showError(String message) {
        TextView view = new TextView(this);
        view.setTextColor(0xffff8800);
        view.setTextSize(16);
        view.setGravity(Gravity.CENTER);
        view.setPadding(32, 32, 32, 32);
        view.setText("OAgin – RTCW\n\n" + message);
        setContentView(view);
    }
}
