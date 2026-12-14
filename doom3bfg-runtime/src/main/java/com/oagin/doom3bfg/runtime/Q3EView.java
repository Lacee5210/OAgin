package com.oagin.doom3bfg.runtime;

import android.content.Context;
import android.view.SurfaceView;

/** Thin SurfaceView host; native EGL owns its rendering context. */
public final class Q3EView extends SurfaceView {
    public Q3EView(Context context) {
        super(context);
        setFocusable(true);
        setFocusableInTouchMode(true);
    }
}
