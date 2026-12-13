package com.oagin.openjk;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.widget.TextView;

import com.oagin.openjk.diagnostics.OpenJkProcessLog;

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
    static final String EXTRA_LOG_FILE = "oagin.openjk.log_file";

    private File processLogFile;

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        processLogFile = resolveLogFile(getIntent());
        String gameId = getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID);
        writeLog("INFO", "launch.gate.received",
                "gameId=" + gameId + ", pid=" + android.os.Process.myPid());
        Log.i(TAG, "Launch gate received gameId=" + gameId + ", pid=" + android.os.Process.myPid());

        String error = validate(getIntent());
        if (error != null) {
            writeLog("ERROR", "launch.gate.rejected", error);
            Log.e(TAG, "Launch gate rejected request: " + error);
            showDiagnostic(error);
            return;
        }

        writeLog("INFO", "launch.gate.validated", "Game paths and required assets0.pk3 passed validation.");
        Intent nativeHost = new Intent(this, OpenJkSdlActivity.class);
        Bundle extras = getIntent().getExtras();
        if (extras != null) nativeHost.putExtras(extras);
        try {
            writeLog("INFO", "launch.sdl_activity.starting", "Forwarding validated request to OpenJkSdlActivity.");
            startActivity(nativeHost);
            writeLog("INFO", "launch.sdl_activity.started", "Android accepted the SDL Activity request.");
            Log.i(TAG, "Validated request forwarded to OpenJkSdlActivity for " + gameId);
            finish();
        } catch (RuntimeException launchError) {
            writeLog("ERROR", "launch.sdl_activity.failed", launchError.getMessage(), launchError);
            Log.e(TAG, "Could not start OpenJkSdlActivity for " + gameId, launchError);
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
        String logValue = intent.getStringExtra(EXTRA_LOG_FILE);
        String[] arguments = intent.getStringArrayExtra(EXTRA_ARGUMENTS);
        if (!nonEmpty(rootValue) || !nonEmpty(baseValue) || !nonEmpty(homeValue)
                || !nonEmpty(logValue) || arguments == null) {
            return "Hiányos játékadat-, napló- vagy indítási útvonal.";
        }
        for (String argument : arguments) {
            if (argument == null || argument.indexOf('\0') >= 0) return "Érvénytelen motorargumentum.";
        }
        try {
            File root = new File(rootValue).getCanonicalFile();
            File base = new File(baseValue).getCanonicalFile();
            File home = new File(homeValue).getCanonicalFile();
            File suppliedLog = new File(logValue).getCanonicalFile();
            File expectedLog = OpenJkProcessLog.inGameRoot(root).getCanonicalFile();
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
            if (!expectedLog.equals(suppliedLog)) {
                return "A diagnosztikai napló útvonala nem a játékprofil naplókönyvtárára mutat.";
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

    static File resolveLogFile(Intent intent) {
        if (intent == null) return null;
        String rootValue = intent.getStringExtra(EXTRA_GAME_ROOT);
        String suppliedValue = intent.getStringExtra(EXTRA_LOG_FILE);
        if (!nonEmpty(rootValue) || !nonEmpty(suppliedValue)) return null;
        try {
            File root = new File(rootValue).getCanonicalFile();
            File expected = OpenJkProcessLog.inGameRoot(root).getCanonicalFile();
            File supplied = new File(suppliedValue).getCanonicalFile();
            return expected.equals(supplied) ? expected : null;
        } catch (java.io.IOException | SecurityException e) {
            return null;
        }
    }

    private void writeLog(String level, String stage, String detail) {
        writeLog(level, stage, detail, null);
    }

    private void writeLog(String level, String stage, String detail, Throwable failure) {
        OpenJkProcessLog.write(processLogFile, level, stage, detail, failure);
    }

    private void showDiagnostic(String message) {
        writeLog("ERROR", "launch.diagnostic.displayed", message);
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
