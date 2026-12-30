package com.oagin.app.engine.openjk;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Versioned contract for the OAgin Android Jedi runtime integration. */
public final class OpenJkRuntimeSpec {
    public static final String ENGINE_ID = "openjk";
    public static final String GAME_ACTIVITY = "com.oagin.openjk.OpenJkActivity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.openjk.sdl.SDLActivity";
    public static final String SDL_GAME_ACTIVITY = "com.oagin.openjk.OpenJkSdlActivity";
    public static final String PROVENANCE_ASSET = "openjk/oagin-openjk-runtime.json";
    public static final String EXTRA_GAME_ID = "oagin.openjk.game_id";
    public static final String EXTRA_GAME_ROOT = "oagin.openjk.game_root";
    public static final String EXTRA_BASE_DIRECTORY = "oagin.openjk.base_directory";
    public static final String EXTRA_HOME_DIRECTORY = "oagin.openjk.home_directory";
    public static final String EXTRA_ARGUMENTS = "oagin.openjk.arguments";
    public static final String JKO_MP_ASSET = "jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3";
    public static final String JKO_MP_STAGED_ASSET = "oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3";
    public static final int MIN_ANDROID_API = 29;
    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(
            Arrays.asList("jko", "jka", "jka-mp", "jko-mp"));
    public static final List<String> SUPPORTED_MOD_EXTENSIONS = Collections.emptyList();
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            "libOJK2.so", "libGL.so",
            "libjagame.so", "librdsp-vanilla.so", "libopenjk_sp.so",
            "libjospgame.so", "librdjosp-vanilla.so", "libopenjo_sp.so",
            "libjampgame.so", "libcgame.so", "libui.so", "librd-vanilla.so", "libopenjk_mp.so",
            "libjk2mpgame_arm64.so", "libcgame_arm64.so", "libui_arm64.so",
            "libjk2mvmenu_arm64.so", "libjk2mvmp.so", "libc++_shared.so"));

    private OpenJkRuntimeSpec() { }

    public static String displayNameForGame(String gameId) {
        if ("jko".equals(gameId)) return "Jedi Knight II: Jedi Outcast";
        if ("jko-mp".equals(gameId)) return "Jedi Knight II: Jedi Outcast Multiplayer";
        if ("jka".equals(gameId)) return "Jedi Knight: Jedi Academy";
        if ("jka-mp".equals(gameId)) return "Jedi Knight: Jedi Academy Multiplayer";
        return "Unknown Jedi Knight game";
    }

    public static String engineVariantForGame(String gameId) {
        if ("jko".equals(gameId)) return "jk2-sp";
        if ("jko-mp".equals(gameId)) return "jk2mv-mp";
        if ("jka".equals(gameId)) return "jka-sp";
        if ("jka-mp".equals(gameId)) return "jka-mp";
        return null;
    }
}
