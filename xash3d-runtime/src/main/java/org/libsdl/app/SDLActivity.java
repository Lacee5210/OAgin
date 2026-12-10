package org.libsdl.app;

/**
 * Compile-only placeholder for the OAgin-owned XashActivity wrapper.
 * The pinned SDL 2.32.8 implementation replaces this file during the verified
 * upstream import. This stub is not a usable SDL runtime and must never be
 * marked ready; its declarations mirror the Android input/layout API used by
 * XashActivity so the wrapper can be statically compiled before source import.
 */
import android.app.Activity;
import android.os.Bundle;
import android.view.ViewGroup;

public class SDLActivity extends Activity {
    protected static ViewGroup mLayout;

    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
    }

    protected String[] getLibraries() {
        return new String[0];
    }

    protected String[] getArguments() {
        return new String[0];
    }

    public static native void onNativeKeyDown(int keycode);
    public static native void onNativeKeyUp(int keycode);
    public static native void onNativeMouse(int button, int action, float x, float y, boolean relative);

    protected static void nativeSetenv(String name, String value) {
    }

    protected void onDestroy() {
        super.onDestroy();
    }
}
