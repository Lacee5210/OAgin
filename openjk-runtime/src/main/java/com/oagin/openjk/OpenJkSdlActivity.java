package com.oagin.openjk;

import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.widget.Toast;

import com.oagin.openjk.sdl.SDLActivity;

import java.io.File;
import java.util.ArrayList;

/** SDL2 native host. Only the validated OpenJkActivity gate starts this Activity. */
public final class OpenJkSdlActivity extends SDLActivity {
    private static final String TAG = "OAgin.OpenJK";
    private static final String EXTRA_GAME_ID = OpenJkActivity.EXTRA_GAME_ID;
    private static final String EXTRA_ARGUMENTS = OpenJkActivity.EXTRA_ARGUMENTS;
    private OpenJkTouchControls touchControls;

    /** SDL loads the selected engine last so it becomes SDL_main's shared object. */
    @Override protected String[] getLibraries() {
        String gameId = getIntent() == null ? null : getIntent().getStringExtra(EXTRA_GAME_ID);
        if ("jko-mp".equals(gameId)) {
            String[] libraries = {
                    "OJK2", "GL",
                    "jk2mpgame_arm64", "cgame_arm64", "ui_arm64", "jk2mvmenu_arm64",
                    "jk2mvmp"
            };
            Log.i(TAG, "Selected dedicated JK2MV Jedi Outcast multiplayer library set: "
                    + java.util.Arrays.toString(libraries));
            OpenJkDiagnostics.info(this, "OPENJK_LIBRARY_PLAN",
                    "gameId=jko-mp runtime=JK2MV libraries=" + java.util.Arrays.toString(libraries));
            return libraries;
        }
        if ("jko".equals(gameId)) {
            String[] libraries = {"OJK2", "GL", "jospgame", "rdjosp-vanilla", "openjo_sp"};
            Log.i(TAG, "Selected Jedi Outcast single-player library set: " + java.util.Arrays.toString(libraries));
            OpenJkDiagnostics.info(this, "OPENJK_LIBRARY_PLAN", "gameId=jko libraries=" + java.util.Arrays.toString(libraries));
            return libraries;
        }
        if ("jka".equals(gameId)) {
            String[] libraries = {"OJK2", "GL", "jagame", "rdsp-vanilla", "openjk_sp"};
            Log.i(TAG, "Selected Jedi Academy single-player library set: " + java.util.Arrays.toString(libraries));
            OpenJkDiagnostics.info(this, "OPENJK_LIBRARY_PLAN", "gameId=jka libraries=" + java.util.Arrays.toString(libraries));
            return libraries;
        }
        if ("jka-mp".equals(gameId)) {
            String[] libraries = {"OJK2", "GL", "jampgame", "cgame", "ui", "rd-vanilla", "openjk_mp"};
            Log.i(TAG, "Selected Jedi Academy multiplayer library set: " + java.util.Arrays.toString(libraries));
            OpenJkDiagnostics.info(this, "OPENJK_LIBRARY_PLAN", "gameId=jka-mp libraries=" + java.util.Arrays.toString(libraries));
            return libraries;
        }
        // This is an internal, non-exported Activity; fail closed rather than loading the wrong engine.
        throw new IllegalStateException("Jedi SDL host requires a validated jko, jko-mp, jka or jka-mp launch request.");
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
            throw new IllegalStateException("Jedi engine library list is empty.");
        }
        String soname = System.mapLibraryName(libraries[libraries.length - 1]);
        File extracted = new File(getApplicationInfo().nativeLibraryDir, soname);
        String resolved = extracted.isFile() ? extracted.getAbsolutePath() : soname;
        String details = "gameId=" + (getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID))
                + " library=" + resolved + " nativeLibraryDir=" + getApplicationInfo().nativeLibraryDir
                + " extracted=" + extracted.isFile();
        Log.i(TAG, "SDL main object resolution: " + details);
        OpenJkDiagnostics.info(this, "OPENJK_MAIN_OBJECT", details);
        return resolved;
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
        String gameId = intent == null ? "(missing)" : intent.getStringExtra(EXTRA_GAME_ID);
        Log.i(TAG, "Forwarding " + safe.size() + " validated SDL main arguments for " + gameId);
        OpenJkDiagnostics.info(this, "OPENJK_ARGUMENTS_READY", "gameId=" + gameId + " argumentCount=" + safe.size());
        return safe.toArray(new String[0]);
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        String gameId = getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID);
        String identity = "gameId=" + gameId + " pid=" + android.os.Process.myPid();
        Log.i(TAG, "SDL Activity onCreate entered for " + identity);
        OpenJkDiagnostics.info(this, "OPENJK_SDL_CREATE_BEGIN", identity);
        try {
            super.onCreate(savedInstanceState);
        } catch (RuntimeException | LinkageError failure) {
            Log.e(TAG, "SDLActivity.onCreate threw before SDL could start.", failure);
            OpenJkDiagnostics.error(this, "OPENJK_SDL_CREATE_EXCEPTION", identity, failure);
            showStartupDiagnostic("Az SDL indítása kivétellel leállt: "
                    + (failure.getMessage() == null ? failure.getClass().getSimpleName() : failure.getMessage()));
            return;
        }
        Log.i(TAG, "SDL onCreate returned; brokenLibraries=" + mBrokenLibraries + ", layoutCreated=" + (mLayout != null));
        if (mBrokenLibraries) {
            String detail = SDLActivity.mBrokenLibrariesError;
            if (detail == null || detail.trim().isEmpty()) detail = "SDL library loading failed without a reported detail.";
            Log.e(TAG, "SDL reported a native library-load failure: " + detail);
            OpenJkDiagnostics.error(this, "OPENJK_SDL_LIBRARY_LOAD_FAILED", identity + " detail=" + detail, null);
            // The SDL error dialog is already visible. Do not call JNI after a failed .so load.
            return;
        }
        if (mLayout == null) {
            OpenJkDiagnostics.error(this, "OPENJK_SDL_LAYOUT_MISSING", identity, null);
            showStartupDiagnostic("Az SDL betöltődött, de nem hozta létre a megjelenítési felületet.");
            return;
        }
        OpenJkDiagnostics.info(this, "OPENJK_SDL_CREATE_READY", identity + " libraries=loaded");
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);

        // SDL has loaded the selected libraries; set these before its native main thread starts.
        File nativeDirectory = new File(getApplicationInfo().nativeLibraryDir);
        String nativeLogFile = OpenJkDiagnostics.nativeLogFilePath(this);
        String environment = "gameId=" + gameId + " nativeLibraryDir=" + nativeDirectory.getAbsolutePath()
                + " HOME=" + getFilesDir().getAbsolutePath()
                + " nativeLogFile=" + (nativeLogFile.isEmpty() ? "unavailable" : nativeLogFile);
        try {
            SDLActivity.nativeSetenv("OAGIN_OPENJK_NATIVE_LIB_DIR", nativeDirectory.getAbsolutePath());
            SDLActivity.nativeSetenv("OAGIN_OPENJK_NATIVE_LOG_FILE", nativeLogFile);
            SDLActivity.nativeSetenv("HOME", getFilesDir().getAbsolutePath());
        } catch (RuntimeException | LinkageError failure) {
            Log.e(TAG, "SDL JNI environment setup failed.", failure);
            OpenJkDiagnostics.error(this, "OPENJK_ENVIRONMENT_SETUP_EXCEPTION", environment, failure);
            showStartupDiagnostic("Az SDL JNI környezetbeállítása sikertelen: "
                    + (failure.getMessage() == null ? failure.getClass().getSimpleName() : failure.getMessage()));
            return;
        }
        Log.i(TAG, "SDL environment configured; " + environment);
        OpenJkDiagnostics.info(this, "OPENJK_ENVIRONMENT_READY", environment);

        if (mLayout != null) {
            touchControls = new OpenJkTouchControls(this);
            touchControls.setGameplayMode(false);
            mLayout.addView(touchControls,
                    new android.widget.RelativeLayout.LayoutParams(
                            android.widget.RelativeLayout.LayoutParams.MATCH_PARENT,
                            android.widget.RelativeLayout.LayoutParams.MATCH_PARENT));
        }
        OpenJkDiagnostics.info(this, "OPENJK_SDL_TOUCH_OVERLAY_READY", "gameId=" + gameId
                + " overlayAttached=" + (touchControls != null));
    }

    private void showStartupDiagnostic(String message) {
        android.widget.TextView status = new android.widget.TextView(this);
        status.setTextColor(0xffff8800);
        status.setTextSize(16);
        status.setGravity(android.view.Gravity.CENTER);
        status.setPadding(32, 32, 32, 32);
        status.setText("OAgin – OpenJK\\n\\n" + message
                + "\\n\\nA részletes indítási hiba az OAgin/Logs/oagin.log fájlba került.");
        setContentView(status);
    }

    @Override protected void onResume() {
        super.onResume();
        String details = "gameId=" + (getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID))
                + " nativeState=" + mCurrentNativeState + " hasFocus=" + mHasFocus;
        Log.i(TAG, "SDL Activity resumed; " + details);
        OpenJkDiagnostics.info(this, "OPENJK_SDL_RESUMED", details);
    }

    @Override protected void onDestroy() {
        String details = "gameId=" + (getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID))
                + " finishing=" + isFinishing() + " brokenLibraries=" + mBrokenLibraries;
        Log.i(TAG, "SDL Activity destroyed; " + details);
        OpenJkDiagnostics.info(this, "OPENJK_SDL_DESTROYED", details);
        if (touchControls != null) touchControls.releaseAll();
        touchControls = null;
        super.onDestroy();
    }

    @Override protected void onPause() {
        OpenJkDiagnostics.info(this, "OPENJK_SDL_PAUSE", "gameId="
                + (getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID)));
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
