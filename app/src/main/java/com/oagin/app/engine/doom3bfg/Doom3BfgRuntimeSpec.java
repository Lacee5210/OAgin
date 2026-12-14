package com.oagin.app.engine.doom3bfg;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class Doom3BfgRuntimeSpec {
    public static final String ENGINE_ID = "doom3bfg";
    public static final String GAME_ID = "doom3bfg";
    public static final String GAME_ACTIVITY = "com.oagin.doom3bfg.Doom3BfgActivity";
    public static final String PROCESS_SUFFIX = ":doom3bfg";
    public static final String EXTRA_GAME_ROOT = "com.oagin.doom3bfg.GAME_ROOT";
    public static final String EXTRA_USER_ROOT = "com.oagin.doom3bfg.USER_ROOT";
    public static final String PROVENANCE_ASSET = "doom3bfg/oagin-doom3bfg-runtime.json";
    public static final int MIN_ANDROID_API = 29;
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(
            Arrays.asList("libRBDoom3BFG.so", "libq3eloader.so", "libc++_shared.so"));

    private Doom3BfgRuntimeSpec() { }
}
