package com.oagin.app.engine.xash3d;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Versioned Android contract for the Xash3D FWGS GoldSrc runtime. */
public final class Xash3dRuntimeSpec {
    public static final String ENGINE_ID = "xash3d";
    /** Upstream Xash Android launcher keeps the base game as the activity gamedir. */
    public static final String BASE_GAME_DIRECTORY = "valve";
    public static final String GAME_ACTIVITY = "su.xash.engine.XashActivity";
    public static final String[] REQUIRED_NATIVE_LIBRARIES = {"XSH2", "xash"};
    public static final String PROVENANCE_ASSET = "xash/oagin-xash3d-runtime.json";
    public static final int MIN_ANDROID_API = 29;
    public static final int REQUIRED_GLES_VERSION = 0x00020000;
    public static final int MAX_ACTIVE_MODS = 0; // GoldSrc mods are directory/game-library based, not loose archive arguments.

    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(
            "half-life", "half-life-opfor", "half-life-blueshift"));

    private Xash3dRuntimeSpec() { }

    public static String gameDirectoryName(String gameId) {
        if ("half-life".equals(gameId)) return "valve";
        if ("half-life-opfor".equals(gameId)) return "gearbox";
        if ("half-life-blueshift".equals(gameId)) return "bshift";
        return null;
    }

    public static boolean requiresExternalGameLibraries(String gameId) {
        // The supplied upstream Android launcher obtains Opposing Force libraries from its
        // separate hlsdk-mega-build downloader. OAgin does not implement that importer yet.
        return "half-life-opfor".equals(gameId);
    }

    public static boolean requiresBaseHalfLife(String gameId) {
        return "half-life-opfor".equals(gameId) || "half-life-blueshift".equals(gameId);
    }
}
