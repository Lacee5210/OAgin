package com.oagin.app.engine.uhexen2;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Pinned OAgin integration contract for Hammer of Thyrion and the experimental SDL2 client port. */
public final class UHexen2RuntimeSpec {
    public static final String ENGINE_ID = "uhexen2";
    public static final String GAME_ACTIVITY = "com.oagin.uhexen2.UHexen2Activity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.uhexen2.sdl.SDLActivity";
    public static final String PROVENANCE_ASSET = "uhexen2/oagin-uhexen2-runtime.json";
    public static final String EXTRA_ARGUMENTS = "com.oagin.uhexen2.extra.ARGUMENTS";
    public static final int MIN_ANDROID_API = 29;
    public static final String SDL_SONAME = "libH2SL.so";
    public static final String SDL_LOAD_LIBRARY_NAME = "H2SL";
    public static final String SDL_JAVA_PACKAGE = "com.oagin.uhexen2.sdl";

    public static final String GAME_HEXEN2 = "hexen2";
    public static final String GAME_PORTALS = "hexen2-portals";
    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(
            Arrays.asList(GAME_HEXEN2, GAME_PORTALS));
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(
            Arrays.asList("libH2SL.so", "libuhexen2.so"));

    private UHexen2RuntimeSpec() { }
}
