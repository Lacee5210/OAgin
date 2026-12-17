package com.oagin.app.cores;

import android.view.Surface;

/** JNI façade for the APK-owned OAgin Core Host ABI v1 loader. */
public final class CorePluginNativeBridge {
    static {
        System.loadLibrary("oagin_core_host");
    }

    private CorePluginNativeBridge() { }

    public static native long nativeLoad(String entrypointAbsolutePath, String expectedEngineId);
    public static native long nativeCreate(long pluginHandle, String launchRequestJson);
    public static native void nativeSurfaceCreated(long pluginHandle, long instanceHandle, Surface surface);
    public static native void nativeSurfaceChanged(long pluginHandle, long instanceHandle, int width, int height);
    public static native void nativeSurfaceDestroyed(long pluginHandle, long instanceHandle);
    public static native void nativeTouch(long pluginHandle, long instanceHandle, int action,
                                          int pointerId, float x, float y, float pressure, int source);
    public static native boolean nativeKey(long pluginHandle, long instanceHandle, int action, int source,
                                        int keyCode, int scanCode, int unicodeChar, int metaState, int repeatCount);
    public static native boolean nativeMotion(long pluginHandle, long instanceHandle, int action, int source,
                                           float x, float y, float axisX, float axisY, float axisZ,
                                           float axisRz, float hatX, float hatY, int buttons);
    public static native void nativePause(long pluginHandle, long instanceHandle);
    public static native void nativeResume(long pluginHandle, long instanceHandle);
    public static native String nativeLastError(long pluginHandle, long instanceHandle);
    public static native void nativeDestroy(long pluginHandle, long instanceHandle);
}
