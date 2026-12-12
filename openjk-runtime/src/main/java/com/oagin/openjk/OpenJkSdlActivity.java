package com.oagin.openjk;

import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.os.Bundle;
import android.view.View;
import android.widget.Toast;

import com.oagin.openjk.sdl.SDLActivity;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;

/** SDL2 native host. Only the validated OpenJkActivity gate starts this Activity. */
public final class OpenJkSdlActivity extends SDLActivity {
    private static final String EXTRA_GAME_ID = OpenJkActivity.EXTRA_GAME_ID;
    private static final String EXTRA_ARGUMENTS = OpenJkActivity.EXTRA_ARGUMENTS;
    private OpenJkTouchControls touchControls;

    /** SDL loads the selected engine last so it becomes SDL_main's shared object. */
    @Override protected String[] getLibraries() {
        String gameId = getIntent() == null ? null : getIntent().getStringExtra(EXTRA_GAME_ID);
        if ("jko".equals(gameId)) {
            return new String[] {"OJK2", "GL", "jospgame", "rdjosp-vanilla", "openjo_sp"};
        }
        if ("jka".equals(gameId)) {
            return new String[] {"OJK2", "GL", "jagame", "rdsp-vanilla", "openjk_sp"};
        }
        if ("jka-mp".equals(gameId)) {
            return new String[] {"OJK2", "GL", "jampgame", "cgame", "ui", "rd-vanilla", "openjk_mp"};
        }
        if ("jko-mp".equals(gameId)) {
            return new String[] {"OJK2", "GL", "jk2mvmp"};
        }
        // This is an internal, non-exported Activity; fail closed rather than loading the wrong engine.
        throw new IllegalStateException("OpenJK SDL host requires a validated jko, jka, jka-mp or jko-mp launch request.");
    }

    /**
     * SDL 2.32.10 normally returns nativeLibraryDir/lib<last-library>.so here.
     * With modern uncompressed-in-APK packaging (useLegacyPackaging=false),
     * that extracted filesystem path is not guaranteed to exist. SDLActivity
     * has already loaded every entry from getLibraries() with System.loadLibrary,
     * so return the engine SONAME when no extracted file is present. dlopen can
     * then resolve the already-loaded native object by its SONAME.
     */
    @Override protected String getMainSharedObject() {
        String[] libraries = getLibraries();
        if (libraries.length == 0) {
            throw new IllegalStateException("OpenJK engine library list is empty.");
        }
        String soname = System.mapLibraryName(libraries[libraries.length - 1]);
        File extracted = new File(getApplicationInfo().nativeLibraryDir, soname);
        return extracted.isFile() ? extracted.getAbsolutePath() : soname;
    }

    @Override protected String[] getArguments() {
        Intent intent = getIntent();
        String[] supplied = intent == null ? null : intent.getStringArrayExtra(EXTRA_ARGUMENTS);
        ArrayList<String> safe = new ArrayList<>();
        if (supplied != null) {
            for (String argument : supplied) {
                if (argument == null || argument.indexOf('\0') >= 0) continue;
                safe.add(argument);
            }
        }
        return safe.toArray(new String[0]);
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);

        // SDL has loaded the selected libraries; set these before its native main thread starts.
        File nativeDirectory = new File(getApplicationInfo().nativeLibraryDir);
        SDLActivity.nativeSetenv("OAGIN_OPENJK_NATIVE_LIB_DIR", nativeDirectory.getAbsolutePath());
        SDLActivity.nativeSetenv("HOME", getFilesDir().getAbsolutePath());

        if (mLayout != null) {
            touchControls = new OpenJkTouchControls(this);
            mLayout.addView(touchControls,
                    new android.widget.RelativeLayout.LayoutParams(
                            android.widget.RelativeLayout.LayoutParams.MATCH_PARENT,
                            android.widget.RelativeLayout.LayoutParams.MATCH_PARENT));
        }
    }

    private static final int MAX_CONSOLE_LOG_TAIL_BYTES = 8 * 1024;

    @Override protected String getNativeMainFailureDetails() {
        Intent intent = getIntent();
        String homePath = intent == null ? null
                : intent.getStringExtra(OpenJkActivity.EXTRA_HOME_DIRECTORY);
        if (homePath == null || homePath.trim().isEmpty()) {
            return "A privát játékprofil útvonala nem érhető el; qconsole.log nem kereshető.";
        }
        File consoleLog = new File(homePath, "qconsole.log");
        if (!consoleLog.isFile()) {
            return "A qconsole.log nem jött létre. Ellenőrizd az Android logcat SDL/OpenJK bejegyzéseit.";
        }
        try (RandomAccessFile input = new RandomAccessFile(consoleLog, "r")) {
            long length = input.length();
            long start = Math.max(0L, length - MAX_CONSOLE_LOG_TAIL_BYTES);
            input.seek(start);
            byte[] bytes = new byte[(int) (length - start)];
            input.readFully(bytes);
            String tail = new String(bytes, StandardCharsets.UTF_8).trim();
            return tail.isEmpty() ? "A qconsole.log üres."
                    : "qconsole.log – utolsó legfeljebb 8 KB:\n" + tail;
        } catch (IOException error) {
            return "A qconsole.log nem olvasható: " + error.getClass().getSimpleName();
        }
    }

    @Override protected void onPause() {
        // Release synthetic touch keys/buttons before SDL suspends the native input loop.
        if (touchControls != null) touchControls.releaseAll();
        super.onPause();
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        // This process hosts one native engine session. Replacing a loaded engine in-place
        // is unsafe, so tell the user to exit before choosing another title/profile.
        Toast.makeText(this,
                "OpenJK munkamenet már fut. Új játék vagy profil indítása előtt zárd be a futó játékot.",
                Toast.LENGTH_LONG).show();
    }
}
