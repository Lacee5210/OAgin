package com.oagin.app.engine.dhewm3;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Reviewed dhewm3 Android runtime contract for DOOM 3 and Resurrection of Evil. */
public final class Dhewm3RuntimeSpec {
    public static final String ENGINE_ID = "dhewm3";
    public static final String GAME_ACTIVITY = "com.oagin.dhewm3.Dhewm3Activity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.dhewm3.sdl.SDLActivity";
    public static final String PROVENANCE_ASSET = "dhewm3/oagin-dhewm3-runtime.json";
    public static final String EXTRA_GAME_ID = "com.oagin.dhewm3.extra.GAME_ID";
    public static final String EXTRA_ARGUMENTS = "com.oagin.dhewm3.extra.ARGUMENTS";
    public static final int MIN_ANDROID_API = 29;
    public static final String SDL_SONAME = "libD3SL.so";
    public static final String SDL_LOAD_LIBRARY_NAME = "D3SL";
    public static final String SDL_JAVA_PACKAGE = "com.oagin.dhewm3.sdl";
    public static final String BASE_ENGINE_SONAME = "libdhewm3.so";
    public static final String ROE_ENGINE_SONAME = "libdhewm3roe.so";
    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList("doom3", "doom3-roe"));
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            SDL_SONAME, BASE_ENGINE_SONAME, ROE_ENGINE_SONAME, "libc++_shared.so"));
    public static final List<String> BASE_PACKAGES = Collections.unmodifiableList(Arrays.asList(
            "pak000.pk4", "pak001.pk4", "pak002.pk4", "pak003.pk4", "pak004.pk4",
            "pak005.pk4", "pak006.pk4", "pak007.pk4", "pak008.pk4"));
    public static final List<String> ROE_PACKAGES = Collections.unmodifiableList(Arrays.asList("pak000.pk4", "pak001.pk4"));

    private Dhewm3RuntimeSpec() { }
    public static boolean requiresRoe(String gameId) { return "doom3-roe".equals(gameId); }
}
