package com.oagin.app.engine.yamagi;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Immutable package, ABI and game-data contract for the Yamagi Quake II Android port. */
public final class YamagiRuntimeSpec {
    public static final String ENGINE_ID = "yamagi";
    public static final String UPSTREAM_VERSION = "8.70";
    public static final String SOURCE_ARCHIVE_SHA256 = "f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5";
    public static final String SDL_VERSION = "2.32.10";
    public static final String SDL_ARCHIVE_SHA256 = "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165";
    public static final String SDL_SONAME = "libYQ2S.so";
    public static final String SDL_LOAD_LIBRARY_NAME = "YQ2S";
    public static final String SDL_JAVA_PACKAGE = "com.oagin.yamagi.sdl";
    public static final String ENGINE_SONAME = "libyquake2.so";
    public static final String RENDERER_SONAME = "libref_gles3.so";
    public static final String GAME_SONAME = "libgame.so";
    public static final String PROVENANCE_ASSET = "yamagi/oagin-yamagi-runtime.json";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.yamagi.sdl.SDLActivity";
    public static final String GAME_ACTIVITY = "com.oagin.yamagi.YamagiActivity";
    public static final String EXTRA_ARGUMENTS = "com.oagin.yamagi.extra.ARGUMENTS";
    public static final String EXTRA_DATA_DIRECTORY = "com.oagin.yamagi.extra.DATA_DIRECTORY";
    public static final String EXTRA_USER_DIRECTORY = "com.oagin.yamagi.extra.USER_DIRECTORY";
    public static final String EXTRA_NATIVE_LIBRARY_DIRECTORY = "com.oagin.yamagi.extra.NATIVE_LIBRARY_DIRECTORY";
    public static final String EXTRA_NATIVE_LIBRARY_ORDER = "com.oagin.yamagi.extra.NATIVE_LIBRARY_ORDER";

    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(
            "quake2", "quake2-xatrix", "quake2-rogue"));
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            SDL_SONAME, ENGINE_SONAME, RENDERER_SONAME, GAME_SONAME));
    /** Matches the upstream Android Activity's required SDL -> renderer -> game -> engine load order. */
    public static final List<String> REQUIRED_NATIVE_LOAD_ORDER = Collections.unmodifiableList(Arrays.asList(
            SDL_SONAME, RENDERER_SONAME, GAME_SONAME, ENGINE_SONAME));
    public static final List<String> REQUIRED_BASE_PACKAGES = Collections.unmodifiableList(Arrays.asList(
            "pak0.pak", "pak1.pak", "pak2.pak"));

    private YamagiRuntimeSpec() { }

    public static String selectedDirectory(String gameId) {
        if ("quake2".equals(gameId)) return "baseq2";
        if ("quake2-xatrix".equals(gameId)) return "xatrix";
        if ("quake2-rogue".equals(gameId)) return "rogue";
        return null;
    }

    public static boolean requiresExpansion(String gameId) {
        return "quake2-xatrix".equals(gameId) || "quake2-rogue".equals(gameId);
    }
}
