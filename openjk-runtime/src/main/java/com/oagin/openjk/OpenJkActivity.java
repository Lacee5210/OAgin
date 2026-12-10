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

        error = installJk2MvAssets(getIntent());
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

    /** Install only the open-source JK2MV menu/assets archive into this user's game profile. */
    private String installJk2MvAssets(Intent intent) {
        if (intent == null || !"jko-mp".equals(intent.getStringExtra(EXTRA_GAME_ID))) return null;
        try {
            File root = new File(intent.getStringExtra(EXTRA_GAME_ROOT)).getCanonicalFile();
            File base = new File(intent.getStringExtra(EXTRA_BASE_DIRECTORY)).getCanonicalFile();
            if (!root.isDirectory() || !base.isDirectory()
                    || !base.getPath().startsWith(root.getPath() + File.separator)) {
                return "A Jedi Outcast Multiplayer base könyvtár nem a privát játékprofil része.";
            }
            File target = new File(base, "assetsmv.pk3");
            File canonicalTarget = target.getCanonicalFile();
            if (!canonicalTarget.getPath().startsWith(base.getPath() + File.separator)
                    || (target.exists() && !target.isFile())) {
                return "A JK2MV assetsmv.pk3 célútvonala nem biztonságos.";
            }
            File temporary = new File(base, ".oagin-assetsmv.pk3.tmp");
            File canonicalTemporary = temporary.getCanonicalFile();
            if (!canonicalTemporary.getPath().startsWith(base.getPath() + File.separator)
                    || (temporary.exists() && !canonicalTemporary.equals(temporary.getCanonicalFile()))) {
                return "A JK2MV ideiglenes eszközcsomag útvonala nem biztonságos.";
            }
            try (java.io.InputStream input = getAssets().open("jk2mv/assetsmv.pk3");
                 java.io.FileOutputStream output = new java.io.FileOutputStream(temporary, false)) {
                byte[] buffer = new byte[32768];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count > 0) output.write(buffer, 0, count);
                }
                output.getFD().sync();
            }
            if (!temporary.isFile() || temporary.length() < 22) {
                temporary.delete();
                return "A beépített JK2MV multiplayer erőforráscsomag hiányos.";
            }
            try (java.util.zip.ZipFile zip = new java.util.zip.ZipFile(temporary)) {
                if (!zip.entries().hasMoreElements()) {
                    temporary.delete();
                    return "A beépített JK2MV multiplayer erőforráscsomag érvénytelen.";
                }
            }
            if (target.exists() && !target.delete()) {
                temporary.delete();
                return "A régi JK2MV assetsmv.pk3 nem cserélhető le.";
            }
            if (!temporary.renameTo(target)) {
                temporary.delete();
                return "A JK2MV multiplayer erőforráscsomag nem telepíthető a játékprofilba.";
            }
            return null;
        } catch (java.io.IOException | SecurityException e) {
            return "A JK2MV multiplayer erőforráscsomag nem olvasható vagy telepíthető.";
        }
    }

    private static String validate(Intent intent) {
        if (intent == null) return "Hiányzó indítási kérés.";
        String gameId = intent.getStringExtra(EXTRA_GAME_ID);
        if (!"jko".equals(gameId) && !"jko-mp".equals(gameId) && !"jka".equals(gameId) && !"jka-mp".equals(gameId)) {
            return "Ismeretlen játékazonosító. Jedi Outcast SP/MP és Jedi Academy SP/MP indítható.";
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
