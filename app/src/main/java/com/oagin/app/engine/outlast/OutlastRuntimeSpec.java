package com.oagin.app.engine.outlast;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Stable contract between OAgin's launcher, the Outlast SDL host and its independent Engine Core. */
public final class OutlastRuntimeSpec {
    public static final String ENGINE_ID = "outlast";
    public static final String GAME_ID = "outlast";
    public static final String GAME_ACTIVITY = "com.oagin.app.engine.outlast.OutlastActivity";
    public static final String PROCESS_SUFFIX = ":outlast";
    public static final int MIN_ANDROID_API = 29;
    public static final List<String> REQUIRED_NATIVE_LIBRARIES =
            Collections.unmodifiableList(Arrays.asList("libOLSL.so", "liboutlast.so"));

    public static final String EXTRA_GAME_ROOT = "com.oagin.app.engine.outlast.GAME_ROOT";
    public static final String EXTRA_USER_ROOT = "com.oagin.app.engine.outlast.USER_ROOT";
    public static final String EXTRA_RESOLUTION = "com.oagin.app.engine.outlast.RESOLUTION";
    public static final String EXTRA_SKIP_MOVIES = "com.oagin.app.engine.outlast.SKIP_MOVIES";
    public static final String EXTRA_TOUCH_OVERLAY = "com.oagin.app.engine.outlast.TOUCH_OVERLAY";
    public static final String EXTRA_ASPECT_MODE = "com.oagin.app.engine.outlast.ASPECT_MODE";

    private OutlastRuntimeSpec() { }
}
