package com.oagin.app.engine.serioussam;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Reviewed OAgin contract for Serious Sam Classic: The Second Encounter. */
public final class SeriousSamRuntimeSpec {
    public static final String ENGINE_ID = "serioussam";
    public static final String GAME_SE2 = "serioussam-se2";
    public static final String GAME_ACTIVITY = "com.oagin.serioussam.SeriousSamActivity";
    public static final String PROVENANCE_ASSET = "serioussam/oagin-serioussam-runtime.json";
    public static final String EXTRA_HOME_DIRECTORY = "com.oagin.serioussam.extra.HOME_DIRECTORY";
    public static final int MIN_ANDROID_API = 29;
    public static final String JNI_PACKAGE = "com.oagin.serioussam";
    public static final String NATIVE_LIBRARY = "libSeriousSamOagin.so";
    public static final String CXX_LIBRARY = "libc++_shared.so";
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(
            Arrays.asList(NATIVE_LIBRARY, CXX_LIBRARY));
    public static final List<String> REQUIRED_GAME_FILES = Collections.unmodifiableList(Arrays.asList(
            "SE1_00.gro", "SE1_00_Extra.gro", "SE1_00_ExtraTools.gro", "SE1_00_Levels.gro",
            "SE1_00_Logo.gro", "SE1_00_Music.gro", "1_04_patch.gro", "1_07_tools.gro"));

    private SeriousSamRuntimeSpec() { }
}
