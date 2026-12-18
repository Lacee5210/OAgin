package com.oagin.app.engine.outlast;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Stable identity and process contract for the Outlast Engine Core. */
public final class OutlastRuntimeSpec {
    public static final String ENGINE_ID = "outlast";
    public static final String GAME_ID = "outlast";
    public static final String WHISTLEBLOWER_GAME_ID = "outlast-whistleblower";
    public static final String GAME_ACTIVITY = "com.oagin.outlast.OutlastActivity";
    public static final String PROCESS_SUFFIX = ":outlast";
    public static final String EXTRA_GAME_DIRECTORY = "com.oagin.outlast.extra.GAME_DIRECTORY";
    public static final String EXTRA_USER_DIRECTORY = "com.oagin.outlast.extra.USER_DIRECTORY";
    public static final String REQUIRED_UPSTREAM_COMMIT = "92f2795cac9b265b83dd58441b2623380ec7436d";
    public static final String REQUIRED_NDK = "27.3.13750724";
    public static final int MIN_ANDROID_API = 29;
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(
            Arrays.asList("libSDL2.so", "libmain.so"));

    private OutlastRuntimeSpec() { }
}
