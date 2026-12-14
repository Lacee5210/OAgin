package com.oagin.quake4;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Pinned openQ4 Android ARM64 package contract. */
public final class Quake4RuntimeSpec {
    public static final String ENGINE_ID = "quake4";
    public static final String UPSTREAM_VERSION = "0.15.0";
    public static final String UPSTREAM_COMMIT = "0fc858e6e7ea771859c122249a255a402f9c6363";
    public static final String SDL_VERSION = "3.4.18";
    public static final String SDL_ARCHIVE_SHA256 = "9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3";
    public static final String OPENAL_VERSION = "1.25.2";
    public static final String OPENAL_ARCHIVE_SHA256 = "fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894";
    public static final String PROVENANCE_ASSET = "quake4/oagin-quake4-runtime.json";
    public static final String SDL_JAVA_PACKAGE = "com.oagin.quake4.sdl";
    public static final String SDL_JNI_PREFIX = "com_oagin_quake4_sdl";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.quake4.sdl.SDLActivity";
    public static final String GAME_ACTIVITY = "com.oagin.quake4.Quake4Activity";
    public static final String EXTRA_DATA_DIRECTORY = "com.oagin.quake4.extra.DATA_DIRECTORY";
    public static final String EXTRA_USER_DIRECTORY = "com.oagin.quake4.extra.USER_DIRECTORY";
    public static final String EXTRA_MULTIPLAYER = "com.oagin.quake4.extra.MULTIPLAYER";

    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            "libOQ4Cxx.so", "libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so",
            "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libOQ4OpenAL.so"));

    public static final int MAX_RETAIL_PACKAGES = 128;
    public static boolean isIgnoredRetailGameCode(String name) {
        if (name == null) return false;
        String lower = name.toLowerCase(java.util.Locale.ROOT);
        return lower.equals("game000.pk4") || lower.equals("game100.pk4")
                || lower.equals("game200.pk4") || lower.equals("game300.pk4")
                || (lower.startsWith("gamex") && lower.endsWith(".pk4"));
    }

    public static final List<String> REQUIRED_RETAIL_PACKAGES;
    static {
        List<String> packages = new ArrayList<>();
        for (int i = 1; i <= 22; i++) packages.add(String.format(java.util.Locale.ROOT, "pak%03d.pk4", i));
        REQUIRED_RETAIL_PACKAGES = Collections.unmodifiableList(packages);
    }

    private Quake4RuntimeSpec() { }
}
