package com.oagin.app.engine.jk2mv;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Runtime contract for the independent JK2MV Jedi Outcast multiplayer engine. */
public final class Jk2MvRuntimeSpec {
    public static final String ENGINE_ID = "jk2mv";
    public static final String GAME_ID = "jko-mp";
    public static final String GAME_ACTIVITY = "com.oagin.openjk.OpenJkActivity";
    public static final String SDL_GAME_ACTIVITY = "com.oagin.openjk.OpenJkSdlActivity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.openjk.sdl.SDLActivity";
    public static final String PROVENANCE_ASSET = "openjk/jk2mv/oagin-jk2mv-runtime.json";
    public static final String RUNTIME_ASSET_ROOT = "openjk/jk2mv/base/";
    public static final String EXTRA_GAME_ID = "oagin.openjk.game_id";
    public static final String EXTRA_GAME_ROOT = "oagin.openjk.game_root";
    public static final String EXTRA_BASE_DIRECTORY = "oagin.openjk.base_directory";
    public static final String EXTRA_HOME_DIRECTORY = "oagin.openjk.home_directory";
    public static final String EXTRA_ARGUMENTS = "oagin.openjk.arguments";
    public static final int MIN_ANDROID_API = 29;
    public static final String UPSTREAM_COMMIT = "7d601454c3db68492289d4d4e3dc30bff39e4246";
    public static final String MVSDK_COMMIT = "4c7c463638192aead1ff3de8a88cc5de266bf3a2";
    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(
            Arrays.asList(GAME_ID));
    public static final List<String> SUPPORTED_MOD_EXTENSIONS = Collections.emptyList();
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(
            Arrays.asList("libOJK2.so", "libGL.so", "libjk2mvmp.so", "libjk2mvmenu.so", "libc++_shared.so"));
    public static final List<String> REQUIRED_RUNTIME_ASSETS = Collections.unmodifiableList(
            Arrays.asList("assetsmv.pk3", "assetsmv2.pk3"));
    public static final List<String> REQUIRED_GAME_ASSETS = Collections.unmodifiableList(
            Arrays.asList("assets0.pk3", "assets1.pk3", "assets2.pk3", "assets5.pk3"));

    private Jk2MvRuntimeSpec() { }
}
