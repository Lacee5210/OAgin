package com.oagin.rtcw;

import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.os.Bundle;
import android.util.Log;
import android.view.ViewGroup;

import com.oagin.rtcw.sdl.SDLActivity;

import java.io.IOException;
import java.util.ArrayList;

/** Isolated SDL2 host; the native runtime is loaded from the installed RTCW Engine Core. */
public final class RtcwSdlActivity extends SDLActivity {
    private static final String TAG = "OAgin.RTCW";
    private RtcwTouchControls touchControls;
    private RtcwCoreLoader.LoadedCore engineCore;

    /**
     * SDLActivity calls this before SDL_main. Never fall back to APK jniLibs:
     * all RTCW libraries must be validated and loaded from the active Core archive.
     */
    @Override public void loadLibraries() {
        try {
            engineCore = RtcwCoreLoader.load(getApplicationContext());
            Log.i(TAG, "Verified RTCW Core loaded: build=" + engineCore.version
                    + " nativeDirectory=" + engineCore.nativeLibraryDirectory.getAbsolutePath());
        } catch (IOException failure) {
            Log.e(TAG, "RTCW Core load failed.", failure);
            throw new IllegalStateException("RTCW Engine Core could not be loaded: "
                    + safe(failure.getMessage()), failure);
        } catch (LinkageError failure) {
            Log.e(TAG, "RTCW Core native linkage failed.", failure);
            throw failure;
        }
    }

    @Override protected String[] getLibraries() {
        return new String[] {"RTCWSL", "RTCWGL", "RTCWCG", "RTCWQG", "RTCWUI", "RTCWMain"};
    }

    @Override protected String getMainSharedObject() {
        if (engineCore == null || engineCore.engineLibrary == null || !engineCore.engineLibrary.isFile()) {
            throw new IllegalStateException("Verified RTCW Core entrypoint is missing.");
        }
        return engineCore.engineLibrary.getAbsolutePath();
    }

    @Override protected String[] getArguments() {
        Intent intent = getIntent();
        String[] supplied = intent == null ? null : intent.getStringArrayExtra(RtcwLaunchActivity.EXTRA_ARGUMENTS);
        ArrayList<String> safe = new ArrayList<>();
        if (supplied != null) {
            if (supplied.length > 128) throw new IllegalArgumentException("RTCW launch argument count exceeds the limit.");
            for (String value : supplied) {
                if (value == null || value.length() > 4096 || value.indexOf('\0') >= 0) {
                    throw new IllegalArgumentException("RTCW launch arguments contain an invalid value.");
                }
                safe.add(value);
            }
        }
        if (engineCore == null || engineCore.nativeLibraryDirectory == null) {
            throw new IllegalStateException("RTCW Core was not loaded before command-line construction.");
        }
        // iortcw's native VM loader resolves cgame/qagame/UI from this verified directory.
        safe.add("+set");
        safe.add("oagin_core_dir");
        safe.add(engineCore.nativeLibraryDirectory.getAbsolutePath());
        Log.i(TAG, "Starting RTCW single-player with " + safe.size() + " validated arguments.");
        return safe.toArray(new String[0]);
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

    @Override protected void onDestroy() {
        if (touchControls != null) touchControls.releaseAll();
        touchControls = null;
        super.onDestroy();
    }

    private static String safe(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown error";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }
}