package com.oagin.openjk;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.TextView;

import java.io.File;

/**
 * Fail-closed launch gate. Validate the selected title and its private data before
 * SDLActivity gets a chance to load any engine/game/renderer shared libraries.
 */
public final class OpenJkActivity extends Activity {
    static final String EXTRA_GAME_ID = "oagin.openjk.game_id";
    static final String EXTRA_GAME_ROOT = "oagin.openjk.game_root";
    static final String EXTRA_BASE_DIRECTORY = "oagin.openjk.base_directory";
    static final String EXTRA_HOME_DIRECTORY = "oagin.openjk.home_directory";
    static final String EXTRA_ARGUMENTS = "oagin.openjk.arguments";

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        String error = validate(getIntent());
        if (error != null) {
            showDiagnostic(error);
            return;
        }

        Intent nativeHost = new Intent(this, OpenJkSdlActivity.class);
        Bundle extras = getIntent().getExtras();
        if (extras != null) nativeHost.putExtras(extras);
        startActivity(nativeHost);
        finish();
    }

    private static String validate(Intent intent) {
        if (intent == null) return "Hiányzó indítási kérés.";
        String gameId = intent.getStringExtra(EXTRA_GAME_ID);
        if (!"jko".equals(gameId) && !"jko-mp".equals(gameId) && !"jka".equals(gameId) && !"jka-mp".equals(gameId)) {
            return "Ismeretlen játékazonosító. Jedi Outcast, Jedi Academy SP és Jedi Academy MP indítható.";
        }
        String rootValue = intent.getStringExtra(EXTRA_GAME_ROOT);
        String baseValue = intent.getStringExtra(EXTRA_BASE_DIRECTORY);
        String homeValue = intent.getStringExtra(EXTRA_HOME_DIRECTORY);
        String[] arguments = intent.getStringArrayExtra(EXTRA_ARGUMENTS);
        if (!nonEmpty(rootValue) || !nonEmpty(baseValue) || !nonEmpty(homeValue) || arguments == null) {
            return "Hiányos játékadat- vagy indítási útvonal.";
        }
        for (String argument : arguments) {
            if (argument == null || argument.indexOf('\0') >= 0) return "Érvénytelen motorargumentum.";
        }
        try {
            File root = new File(rootValue).getCanonicalFile();
            File base = new File(baseValue).getCanonicalFile();
            File home = new File(homeValue).getCanonicalFile();
            File session = root.getParentFile();
            if (!root.isDirectory() || session == null || !session.isDirectory()) {
                return "A privát játékprofil könyvtára hiányzik.";
            }
            String rootPath = root.getPath() + File.separator;
            String sessionPath = session.getCanonicalPath() + File.separator;
            if (!base.getPath().startsWith(rootPath) || !base.isDirectory()
                    || !home.getPath().startsWith(sessionPath) || !home.isDirectory()) {
                return "A játékadatok vagy a mentések útvonala kívül esik a privát profilon.";
            }
            File assets0 = new File(base, "assets0.pk3");
            if (!assets0.isFile() || !assets0.canRead() || assets0.length() < 22) {
                return "Hiányzik vagy nem olvasható a base/assets0.pk3 játékcsomag.";
            }
            if ("jko-mp".equals(gameId)) {
                for (String name : new String[]{"assets1.pk3", "assets2.pk3", "assets5.pk3"}) {
                    File asset = new File(base, name);
                    if (!asset.isFile() || !asset.canRead() || asset.length() < 22) {
                        return "A Jedi Outcast Multiplayer indításához hiányzik a base/" + name + ".";
                    }
                }
            }
            if ("jka-mp".equals(gameId)) {
                for (int index = 1; index <= 3; index++) {
                    File asset = new File(base, "assets" + index + ".pk3");
                    if (!asset.isFile() || !asset.canRead() || asset.length() < 22) {
                        return "A Jedi Academy Multiplayer indításához hiányzik a base/assets" + index + ".pk3.";
                    }
                }
            }
            return null;
        } catch (java.io.IOException | SecurityException e) {
            return "A játékadatok útvonalai nem ellenőrizhetők.";
        }
    }

    private void showDiagnostic(String message) {
        TextView status = new TextView(this);
        status.setTextColor(0xffff8800);
        status.setTextSize(16);
        status.setGravity(Gravity.CENTER);
        status.setPadding(32, 32, 32, 32);
        status.setText("OAgin – OpenJK\n\n" + message
                + "\n\nA játékfájlokat a saját, jogszerű példányodból importáld.");
        setContentView(status);
    }

    private static boolean nonEmpty(String value) {
        return value != null && !value.trim().isEmpty();
    }
}
