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
        if ("jko".equals(gameId)) {
            String[] libraries = {"OJK2", "GL", "jospgame", "rdjosp-vanilla", "openjo_sp"};
            Log.i(TAG, "Selected Jedi Outcast single-player library set: " + java.util.Arrays.toString(libraries));
            return libraries;
        }
        if ("jka".equals(gameId)) {
            String[] libraries = {"OJK2", "GL", "jagame", "rdsp-vanilla", "openjk_sp"};
            Log.i(TAG, "Selected Jedi Academy single-player library set: " + java.util.Arrays.toString(libraries));
            return libraries;
        }
        if ("jka-mp".equals(gameId)) {
            String[] libraries = {"OJK2", "GL", "jampgame", "cgame", "ui", "rd-vanilla", "openjk_mp"};
            Log.i(TAG, "Selected Jedi Academy multiplayer library set: " + java.util.Arrays.toString(libraries));
            return libraries;
        }
        // This is an internal, non-exported Activity; fail closed rather than loading the wrong engine.
        throw new IllegalStateException("OpenJK SDL host requires a validated jko, jka or jka-mp launch request.");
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
        String resolved = extracted.isFile() ? extracted.getAbsolutePath() : soname;
        Log.i(TAG, "SDL main object resolution: " + resolved + " (nativeLibraryDir="
                + getApplicationInfo().nativeLibraryDir + ", extracted=" + extracted.isFile() + ")");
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
        Log.i(TAG, "Forwarding " + safe.size() + " validated SDL main arguments for "
                + (intent == null ? "(missing intent)" : intent.getStringExtra(EXTRA_GAME_ID)));
        return safe.toArray(new String[0]);
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        String gameId = getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID);
        Log.i(TAG, "SDL Activity onCreate entered for " + gameId + ", pid=" + android.os.Process.myPid());
        super.onCreate(savedInstanceState);
        Log.i(TAG, "SDL onCreate returned; brokenLibraries=" + mBrokenLibraries + ", layoutCreated=" + (mLayout != null));
        if (mBrokenLibraries) {
            Log.e(TAG, "SDL reported a native library-load failure; inspect preceding SDL/UnsatisfiedLinkError log entries.");
        }
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);

        // SDL has loaded the selected libraries; set these before its native main thread starts.
        File nativeDirectory = new File(getApplicationInfo().nativeLibraryDir);
        SDLActivity.nativeSetenv("OAGIN_OPENJK_NATIVE_LIB_DIR", nativeDirectory.getAbsolutePath());
        SDLActivity.nativeSetenv("HOME", getFilesDir().getAbsolutePath());
        Log.i(TAG, "SDL environment configured; nativeLibraryDir=" + nativeDirectory.getAbsolutePath()
                + ", HOME=" + getFilesDir().getAbsolutePath());

        if (mLayout != null) {
            touchControls = new OpenJkTouchControls(this);
            touchControls.setGameplayMode(false);
            mLayout.addView(touchControls,
                    new android.widget.RelativeLayout.LayoutParams(
                            android.widget.RelativeLayout.LayoutParams.MATCH_PARENT,
                            android.widget.RelativeLayout.LayoutParams.MATCH_PARENT));
        }
    }

    @Override protected void onResume() {
        super.onResume();
        Log.i(TAG, "SDL Activity resumed; nativeState=" + mCurrentNativeState + ", hasFocus=" + mHasFocus);
    }

    @Override protected void onDestroy() {
        Log.i(TAG, "SDL Activity destroyed; finishing=" + isFinishing() + ", brokenLibraries=" + mBrokenLibraries);
        if (touchControls != null) touchControls.releaseAll();
        touchControls = null;
        super.onDestroy();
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
