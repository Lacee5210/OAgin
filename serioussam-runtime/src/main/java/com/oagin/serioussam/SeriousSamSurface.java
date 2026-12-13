package com.oagin.serioussam;

import android.content.Context;
import android.graphics.PixelFormat;
import android.view.MotionEvent;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;

/** OpenGL ES surface adapter for the legacy Serious Engine Android bindings. */
public final class SeriousSamSurface extends SurfaceView implements SurfaceHolder.Callback {
    private final SeriousSamActivity activity;
    private boolean started;

    static {
        System.loadLibrary("SeriousSamOagin");
    }

    public SeriousSamSurface(Context context, SeriousSamActivity activity) {
        super(context);
        this.activity = activity;
        getHolder().setFormat(PixelFormat.OPAQUE);
        getHolder().setKeepScreenOn(true);
        getHolder().addCallback(this);
        setFocusable(true);
        setFocusableInTouchMode(true);
    }

    public void initialize(String homeDirectory, String nativeLibraryDirectory) {
        nInitialize(homeDirectory, nativeLibraryDirectory);
    }

    public void startEngine() {
        if (!started) {
            started = true;
            nOnStart();
        }
    }

    public void requestQuit() {
        activity.executeShell("Quit();");
    }

    public void stopEngine() {
        if (started) {
            started = false;
            nOnStop();
        }
    }

    @Override public void surfaceCreated(SurfaceHolder holder) {
        // The engine receives the final dimensions in surfaceChanged.
    }

    @Override public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        Surface surface = holder.getSurface();
        if (surface != null && surface.isValid()) nSetSurface(surface);
    }

    @Override public void surfaceDestroyed(SurfaceHolder holder) {
        nSetSurface(null);
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        int action = event.getActionMasked();
        int x = Math.max(0, (int) event.getX());
        int y = Math.max(0, (int) event.getY());
        String command;
        if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
            command = "TouchDown(" + x + ", " + y + ");";
        } else if (action == MotionEvent.ACTION_MOVE) {
            command = "TouchMove(" + x + ", " + y + ");";
        } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP
                || action == MotionEvent.ACTION_CANCEL) {
            command = "TouchUp(" + x + ", " + y + ");";
        } else {
            return true;
        }
        activity.executeShell(command);
        return true;
    }

    private static native void nInitialize(String homeDirectory, String nativeLibraryDirectory);
    private static native void nSetSurface(Surface surface);
    private static native void nOnStart();
    private static native void nOnStop();
}
