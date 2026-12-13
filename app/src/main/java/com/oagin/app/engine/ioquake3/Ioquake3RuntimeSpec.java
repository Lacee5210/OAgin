package com.oagin.app.engine.ioquake3;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.HashSet;

/** Reviewed ioquake3 Android contract for Quake III, Team Arena and OpenArena. */
public final class Ioquake3RuntimeSpec {
    public static final String ENGINE_ID = "ioquake3";
    public static final String GAME_ACTIVITY = "com.oagin.ioquake3.Ioquake3Activity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.ioquake3.sdl.SDLActivity";
    public static final String PROVENANCE_ASSET = "ioquake3/oagin-ioquake3-runtime.json";
    public static final String EXTRA_ARGUMENTS = "com.oagin.ioquake3.extra.ARGUMENTS";
    public static final int MIN_ANDROID_API = 29;
    public static final String SDL_SONAME = "libQ3SL.so";
    public static final String SDL_LOAD_LIBRARY_NAME = "Q3SL";
    public static final String SDL_JAVA_PACKAGE = "com.oagin.ioquake3.sdl";
    public static final String ENGINE_SONAME = "libioquake3.so";
    public static final String ANDROID_SUPPORT_PACK_ASSET = "ioquake3/pak7-android.pk3";
    public static final String ANDROID_SUPPORT_PACK_FILE = "pak7-android.pk3";
    public static final String ANDROID_SUPPORT_PACK_SHA256 = "ebc5865e9f1251766f3d3a3c1daf68118467efd9b52d17a892e075f5bbdef0f9";
    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(
            "quake3", "quake3-team-arena", "openarena"));
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            SDL_SONAME, ENGINE_SONAME));
    public static final String SHARED_CXX_RUNTIME = "libc++_shared.so";
    public static final List<String> ALLOWED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            SDL_SONAME, ENGINE_SONAME, SHARED_CXX_RUNTIME));

    /** The engine requires SDL and ioquake3; the shared C++ runtime is optional but must be attested if present. */
    public static boolean isValidNativeLibraryInventory(List<String> inventory) {
        if (inventory == null) return false;
        HashSet<String> actual = new HashSet<>(inventory);
        return actual.size() == inventory.size()
                && actual.containsAll(REQUIRED_NATIVE_LIBRARIES)
                && ALLOWED_NATIVE_LIBRARIES.containsAll(actual);
    }

    /** Compare manifest inventories without relying on JSON array ordering. */
    public static boolean sameNativeLibraryInventory(List<String> left, List<String> right) {
        return isValidNativeLibraryInventory(left) && isValidNativeLibraryInventory(right)
                && new HashSet<>(left).equals(new HashSet<>(right));
    }

    private Ioquake3RuntimeSpec() { }

    public static String gameDirectory(String gameId) {
        if ("quake3".equals(gameId) || "quake3-team-arena".equals(gameId)) return "baseq3";
        if ("openarena".equals(gameId)) return "baseoa";
        return null;
    }

    public static String selectedPackageDirectory(String gameId) {
        if ("quake3-team-arena".equals(gameId)) return "missionpack";
        return gameDirectory(gameId);
    }

    public static boolean requiresMissionPack(String gameId) { return "quake3-team-arena".equals(gameId); }
}
