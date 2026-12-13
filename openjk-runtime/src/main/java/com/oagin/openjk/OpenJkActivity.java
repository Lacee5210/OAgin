package com.oagin.openjk;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.widget.TextView;

import java.io.File;

/**
 * Fail-closed launch gate. Validate the selected title and its private data before
 * SDLActivity gets a chance to load any engine/game/renderer shared libraries.
 */
public final class OpenJkActivity extends Activity {
    private static final String TAG = "OAgin.OpenJK";
    static final String EXTRA_GAME_ID = "oagin.openjk.game_id";
    static final String EXTRA_GAME_ROOT = "oagin.openjk.game_root";
    static final String EXTRA_BASE_DIRECTORY = "oagin.openjk.base_directory";
    static final String EXTRA_HOME_DIRECTORY = "oagin.openjk.home_directory";
    static final String EXTRA_ARGUMENTS = "oagin.openjk.arguments";

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        String gameId = getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID);
        String identity = "gameId=" + gameId + " pid=" + android.os.Process.myPid();
        Log.i(TAG, "Launch gate received gameId=" + gameId + ", pid=" + android.os.Process.myPid());
        OpenJkDiagnostics.info(this, "OPENJK_GATE_ENTER", identity);
        String error = validate(getIntent());
        if (error != null) {
            Log.e(TAG, "Launch gate rejected request: " + error);
            OpenJkDiagnostics.error(this, "OPENJK_GATE_REJECTED", "gameId=" + gameId + " reason=" + error, null);
            showDiagnostic(error);
            return;
        }
        OpenJkDiagnostics.info(this, "OPENJK_GATE_VALIDATED", "gameId=" + gameId);

        Intent nativeHost = new Intent(this, OpenJkSdlActivity.class);
        Bundle extras = getIntent().getExtras();
        if (extras != null) nativeHost.putExtras(extras);
        try {
            startActivity(nativeHost);
            Log.i(TAG, "Validated request forwarded to OpenJkSdlActivity for " + gameId);
            OpenJkDiagnostics.info(this, "OPENJK_GATE_HANDOFF", "gameId=" + gameId + " result=accepted");
            finish();
        } catch (RuntimeException launchError) {
            Log.e(TAG, "Could not start OpenJkSdlActivity for " + gameId, launchError);
            OpenJkDiagnostics.error(this, "OPENJK_GATE_HANDOFF_FAILED", "gameId=" + gameId, launchError);
            showDiagnostic("Az SDL natív Activity nem indítható: "
                    + (launchError.getMessage() == null ? launchError.getClass().getSimpleName() : launchError.getMessage()));
        }
    }

    private static String validate(Intent intent) {
        if (intent == null) return "Hiányzó indítási kérés.";
        String gameId = intent.getStringExtra(EXTRA_GAME_ID);
        if (!"jko".equals(gameId) && !"jka".equals(gameId) && !"jka-mp".equals(gameId)) {
            return "Ismeretlen játékazonosító. Jedi Outcast SP, Jedi Academy SP vagy Jedi Academy MP indítható.";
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
