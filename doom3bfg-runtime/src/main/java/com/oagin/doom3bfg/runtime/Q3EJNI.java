package com.oagin.doom3bfg.runtime;

import android.view.Surface;

/**
 * OAgin-owned Java declaration for the relocated RBDoom3BFG Q3E JNI bridge.
 * Native signatures intentionally mirror the pinned bridge; do not rename
 * methods without updating q3e.c and the symbol verifier together.
 */
public final class Q3EJNI {
    private Q3EJNI() { }

    public static native void setCallbackObject(Object callback);
    public static native boolean init(
            String engineLibraryPath, String nativeLibraryDirectory,
            int width, int height, String gameDirectory, String gameSubDirectory,
            String commandLine, Surface surface, int colorFormat, int depthBits,
            int msaa, int glVersion, boolean redirectOutputToFile,
            int signalHandler, boolean usingMouse, int refreshRate,
            String appHome, boolean smoothJoystick, int consoleMaxHeightFraction,
            boolean usingExternalLibraries, int sdlAudioDriver, boolean continueWithoutGlContext);
    public static native void sendKeyEvent(int state, int key, int character);
    public static native void sendAnalog(int enabled, float x, float y);
    public static native void sendMotionEvent(float x, float y);
    public static native void sendMouseEvent(float x, float y, int relativeMode);
    public static native void sendTextEvent(String text);
    public static native void sendCharEvent(int character);
    public static native void sendWheelEvent(float x, float y);
    public static native void shutdown();
    public static native boolean Is64();
    public static native void OnPause();
    public static native void OnResume();
    public static native void SetSurface(Surface surface);
    public static native void PushKeyEvent(int state, int key, int character);
    public static native void PushAnalogEvent(int enabled, float x, float y);
    public static native void PushMotionEvent(float x, float y);
    public static native void PushMouseEvent(float x, float y, int relativeMode);
    public static native void PushTextEvent(String text);
    public static native void PushCharEvent(int character);
    public static native void PushWheelEvent(float x, float y);
    public static native void PreInit(int eventQueueType, int gameThreadType, int stackSize);
    public static native int main();
    public static native long StartThread();
    public static native void StopThread();
    public static native void NotifyExit();
    public static native int Setenv(String name, String value, int overrideValue);
    public static native int AlignedStackSize(int kilobytes);

    // Native libraries are loaded from the installed DOOM 3 BFG Engine Core
    // by Doom3BfgCoreLoader in the isolated :doom3bfg process. Do not use
    // System.loadLibrary here: the Core is intentionally not bundled in the APK.
}
