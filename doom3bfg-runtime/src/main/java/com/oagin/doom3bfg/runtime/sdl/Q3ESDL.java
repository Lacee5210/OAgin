package com.oagin.doom3bfg.runtime.sdl;

import android.util.Log;

import com.oagin.doom3bfg.runtime.Q3E;

/** JNI entry points consumed by the bundled SDL2 Android bridge. */
public final class Q3ESDL {
    private static final String TAG = "OAgin-BFG-SDL";

    public static native int nativeSetupJNI();
    public static native void onNativeKeyDown(int keycode);
    public static native void onNativeKeyUp(int keycode);
    public static native void nativeAddTouch(int touchId, String name);
    public static native void onNativeMouse(int button, int action, float x, float y, boolean relative);

    public static native int controller_nativeSetupJNI();
    public static native int onNativePadDown(int deviceId, int keycode);
    public static native int onNativePadUp(int deviceId, int keycode);
    public static native int nativeAddJoystick(int deviceId, String name, String description,
            int vendorId, int productId, boolean accelerometer, int buttonMask,
            int axisCount, int axisMask, int hatCount, int ballCount);
    public static native int nativeRemoveJoystick(int deviceId);
    public static native int nativeAddHaptic(int deviceId, String name);
    public static native int nativeRemoveHaptic(int deviceId);
    public static native void onNativeJoy(int deviceId, int axis, float value);
    public static native void onNativeHat(int deviceId, int hatId, int x, int y);
    public static native void nativeCommitText(String text, int newCursorPosition);
    public static native boolean UsingSDL();

    public static volatile boolean usingSDL;
    private static SDLActivity helperActivity;

    private Q3ESDL() { }

    public static synchronized void InitSDL() {
        if (helperActivity != null) return;
        helperActivity = new SDLActivity();
        Q3E.runOnUiThread(() -> {
            Log.i(TAG, "Initializing SDL Android Java bridge");
            helperActivity.onCreate(null);
        });
    }
}
