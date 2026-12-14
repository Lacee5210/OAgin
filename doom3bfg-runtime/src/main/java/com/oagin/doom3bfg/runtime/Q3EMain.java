package com.oagin.doom3bfg.runtime;

import android.app.Activity;
import android.view.ViewGroup;
import android.widget.FrameLayout;

/** OAgin-owned base Activity surface expected by the pinned SDL Java helper. */
public abstract class Q3EMain extends Activity {
    private FrameLayout mainLayout;

    protected final void setMainLayout(FrameLayout layout) {
        mainLayout = layout;
        setContentView(layout);
    }

    public final ViewGroup GetMainLayout() {
        return mainLayout;
    }
}
