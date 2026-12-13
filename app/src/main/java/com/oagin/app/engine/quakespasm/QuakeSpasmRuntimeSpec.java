package com.oagin.app.engine.quakespasm;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Reviewed Android contract for QuakeSpasm 0.97.1 with SDL2 and static GL4ES compatibility. */
public final class QuakeSpasmRuntimeSpec {
    public static final String ENGINE_ID = "quakespasm";
    public static final String GAME_ACTIVITY = "com.oagin.quakespasm.QuakeSpasmActivity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.quakespasm.sdl.SDLActivity";
    public static final String PROVENANCE_ASSET = "quakespasm/oagin-quakespasm-runtime.json";
    public static final String EXTRA_ARGUMENTS = "com.oagin.quakespasm.extra.ARGUMENTS";
    public static final int MIN_ANDROID_API = 29;
    public static final String SDL_SONAME = "libQS2S.so";
    public static final String SDL_LOAD_LIBRARY_NAME = "QS2S";
    public static final String SDL_JAVA_PACKAGE = "com.oagin.quakespasm.sdl";
    public static final String ENGINE_SONAME = "libquakespasm.so";
    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(
            "quake1", "quake1-hipnotic", "quake1-rogue"));
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            SDL_SONAME, ENGINE_SONAME));

    private QuakeSpasmRuntimeSpec() { }

    public static String gameDirectory(String gameId) {
        if ("quake1".equals(gameId)) return "id1";
        if ("quake1-hipnotic".equals(gameId)) return "hipnotic";
        if ("quake1-rogue".equals(gameId)) return "rogue";
        return null;
    }
}
