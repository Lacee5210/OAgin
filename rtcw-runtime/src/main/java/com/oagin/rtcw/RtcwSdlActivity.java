package com.oagin.rtcw;

import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;

import com.oagin.rtcw.sdl.SDLActivity;

import java.io.File;
import java.util.ArrayList;

/** Isolated SDL2 host for the iortcw single-player runtime. */
public final class RtcwSdlActivity extends SDLActivity {
    private static final String TAG = "OAgin.RTCW";
    private RtcwTouchControls touchControls;

    @Override protected String[] getLibraries() {
        // SDL2 and GL4ES are loaded first; the native game modules follow; RTCW main is SDL_main.
        return new String[] {"RTCWSL", "RTCWGL", "RTCWCG", "RTCWQG", "RTCWUI", "RTCWMain"};
    }

    @Override protected String[] getArguments() {
        Intent intent = getIntent();
        String[] supplied = intent == null ? null : intent.getStringArrayExtra(RtcwLaunchActivity.EXTRA_ARGUMENTS);
        ArrayList<String> safe = new ArrayList<>();
        if (supplied != null) {
            for (String value : supplied) {
                if (value != null && value.indexOf('\\0') < 0) safe.add(value);
            }
        }
        Log.i(TAG, "Starting RTCW single-player with " + safe.size() + " validated arguments.");
        return safe.toArray(new String[0]);
    }

    @Override protected String getMainSharedObject() {
        File main = new File(getApplicationInfo().nativeLibraryDir, System.mapLibraryName("RTCWMain"));
        if (!main.isFile()) throw new IllegalStateException("Verified RTCW entrypoint is missing: " + main.getName());
        return main.getAbsolutePath();
    }

    @Override protected void onCreate(Bundle state) {
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        super.onCreate(state);
        touchControls = new RtcwTouchControls(this);
        addContentView(touchControls, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    @Override protected void onPause() {
        if (touchControls != null) touchControls.releaseAll();
        super.onPause();
    }
}