package com.oagin.rtcw;

import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.widget.TextView;

import com.oagin.rtcw.sdl.SDLActivity;

import java.io.File;
import java.util.ArrayList;

/** Loads only the OAgin-namespaced RTCW libraries in the dedicated :rtcw process. */
public final class RtcwSdlActivity extends SDLActivity {
    private static final String TAG = "OAgin.RTCW";

    @Override protected String[] getLibraries() {
        String gameId = getIntent() == null ? null : getIntent().getStringExtra(RtcwActivity.EXTRA_GAME_ID);
        if (!"rtcw".equals(gameId)) {
            throw new IllegalStateException("RTCW SDL host requires a validated RTCW launch request.");
        }
        return new String[] {"RTCWSL", "RTCWGL", "RTCWCG", "RTCWQG", "RTCWUI", "RTCWMain"};
    }

    @Override protected String getMainSharedObject() {
        String[] libraries = getLibraries();
        String soname = System.mapLibraryName(libraries[libraries.length - 1]);
        File extracted = new File(getApplicationInfo().nativeLibraryDir, soname);
        String resolved = extracted.isFile() ? extracted.getAbsolutePath() : soname;
        Log.i(TAG, "SDL main shared object: " + resolved);
        return resolved;
    }

    @Override protected String[] getArguments() {
        Intent intent = getIntent();
        String[] supplied = intent == null ? null : intent.getStringArrayExtra(RtcwActivity.EXTRA_ARGUMENTS);
        ArrayList<String> safe = new ArrayList<>();
        if (supplied != null) {
            if (supplied.length > 128) throw new IllegalStateException("RTCW launch argument count exceeds the limit.");
            for (String item : supplied) {
                if (item == null || item.indexOf('\0') >= 0 || item.length() > 4096) {
                    throw new IllegalStateException("RTCW launch contains an invalid argument.");
                }
                safe.add(item);
            }
        }
        return safe.toArray(new String[0]);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (mBrokenLibraries) {
            Log.e(TAG, "SDL reported a native library loading failure.");
            return;
        }
        Intent intent = getIntent();
        String home = intent == null ? null : intent.getStringExtra(RtcwActivity.EXTRA_HOME_DIRECTORY);
        if (home == null) {
            showError("Hiányzik a mentési könyvtár.");
            return;
        }
        try {
            SDLActivity.nativeSetenv("HOME", home);
            SDLActivity.nativeSetenv("OAGIN_RTCW_NATIVE_LIB_DIR", getApplicationInfo().nativeLibraryDir);
            SDLActivity.nativeSetenv("OAGIN_RTCW_GAME_ID", "rtcw");
        } catch (RuntimeException | LinkageError error) {
            Log.e(TAG, "Could not initialize the RTCW SDL environment.", error);
            showError("Az SDL környezet inicializálása sikertelen.");
        }
    }

    private void showError(String message) {
        TextView view = new TextView(this);
        view.setTextColor(0xffff8800);
        view.setTextSize(16);
        view.setPadding(32, 32, 32, 32);
        view.setText("OAgin – RTCW\n\n" + message);
        setContentView(view);
    }

    @Override protected void onPause() {
        super.onPause();
    }
}
