package com.oagin.doom3bfg.runtime;

import android.view.Surface;

/** Minimal process-local state required by the pinned SDL Android Java bridge. */
public final class Q3E {
    public static volatile Q3EMain activity;
    public static volatile Q3EView gameView;
    public static volatile Surface surface;

    private Q3E() { }

    public static void runOnUiThread(Runnable action) {
        Q3EMain current = activity;
        if (current != null && action != null) current.runOnUiThread(action);
    }
}
