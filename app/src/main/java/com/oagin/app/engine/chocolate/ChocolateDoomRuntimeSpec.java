package com.oagin.app.engine.chocolate;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Pinned Android integration contract for Chocolate Doom 3.1.1 and SDL 2.32.10. */
public final class ChocolateDoomRuntimeSpec {
    public static final String ENGINE_ID = "chocolate-doom";
    public static final String GAME_ACTIVITY = "com.oagin.chocdoom.ChocolateDoomActivity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.chocdoom.sdl.SDLActivity";
    public static final String PROVENANCE_ASSET = "chocolate/oagin-chocolate-doom-runtime.json";
    public static final String EXTRA_ENGINE = "com.oagin.chocdoom.extra.ENGINE";
    public static final String EXTRA_ARGUMENTS = "com.oagin.chocdoom.extra.ARGUMENTS";
    public static final int MIN_ANDROID_API = 29;

    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(
            "doom1", "doom2", "freedoom", "finaldoom-tnt", "finaldoom-plutonia",
            "heretic", "hexen", "strife"));
    public static final List<String> SUPPORTED_MOD_EXTENSIONS = Collections.unmodifiableList(
            Arrays.asList("wad", "deh", "bex"));
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            "libCDSL.so", "libcdoom.so", "libcheretic.so", "libchexen.so", "libcstrife.so"));

    private ChocolateDoomRuntimeSpec() { }

    public static String engineLibraryForGame(String gameId) {
        if ("heretic".equals(gameId)) return "cheretic";
        if ("hexen".equals(gameId)) return "chexen";
        if ("strife".equals(gameId)) return "cstrife";
        if (SUPPORTED_GAMES.contains(gameId)) return "cdoom";
        return null;
    }
}
