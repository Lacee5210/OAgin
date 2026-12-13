package com.oagin.ioquake3;

import android.os.Bundle;
import android.util.Log;
import android.view.ViewGroup;

import com.oagin.ioquake3.sdl.SDLActivity;

import java.io.File;
import java.util.Arrays;

/** SDL host for ioquake3. The renderer is built into the native engine and uses GLES2. */
public final class Ioquake3Activity extends SDLActivity {
    public static final String EXTRA_ARGUMENTS = "com.oagin.ioquake3.extra.ARGUMENTS";
    private static final String TAG = "OAgin.ioquake3";

    private Ioquake3TouchControls touchControls;

    @Override protected String[] getLibraries() {
        return new String[] {"Q3SL", "ioquake3"};
    }

    @Override protected String getMainSharedObject() {
        File extracted = new File(getApplicationInfo().nativeLibraryDir, "libioquake3.so");
        String library = extracted.isFile() ? extracted.getAbsolutePath() : "libioquake3.so";
        Log.i(TAG, "SDL main library: " + library);
        return library;
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) {
            Log.e(TAG, "Launch Intent is missing.");
            return new String[0];
        }
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length == 0 || supplied.length > 48) {
            Log.e(TAG, "Launch arguments are missing or outside the accepted size.");
            return new String[0];
        }
        String[] safe = supplied.clone();
        for (String arg : safe) {
            if (arg == null || arg.length() > 4096 || arg.indexOf('\0') >= 0) {
                Log.e(TAG, "Launch arguments contain an invalid value.");
                return new String[0];
            }
        }
        Log.i(TAG, "Starting ioquake3 with " + safe.length + " validated arguments: " + Arrays.toString(safe));
        return safe;
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        Log.i(TAG, "SDL Activity onCreate entered; pid=" + android.os.Process.myPid());
        super.onCreate(savedInstanceState);
        Log.i(TAG, "SDL onCreate returned; brokenLibraries=" + mBrokenLibraries + ", layoutCreated=" + (mLayout != null));
        if (mBrokenLibraries) {
            Log.e(TAG, "SDL reported a native library-load failure; inspect preceding SDL/UnsatisfiedLinkError log entries.");
        }
        if (mLayout != null) {
            touchControls = new Ioquake3TouchControls(this);
            touchControls.setGameplayMode(false);
            mLayout.addView(touchControls, new ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        } else {
            Log.e(TAG, "SDL layout was not created; the native runtime could not initialize its view.");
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
        if (touchControls != null) touchControls.releaseAll();
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (touchControls != null) touchControls.releaseAll();
        touchControls = null;
        super.onDestroy();
    }
}
