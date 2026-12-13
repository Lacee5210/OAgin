package com.oagin.app.engine.gzdoom;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Collections;
import java.util.List;

/** Versioned contract for the UZDoom-based Android port used by OAgin. */
public final class GzdoomRuntimeSpec {
    public static final String ENGINE_ID = "gzdoom";
    public static final String GAME_ACTIVITY = "com.msa.freedoom.Game";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.gzdoom.sdl2012.SDLActivity";
    public static final int MIN_ANDROID_API = 29;
    public static final int DEFAULT_RESOLUTION_DIVIDER = 1;
    public static final String EXTRA_ARGS = "args";
    public static final String EXTRA_GAME_PATH = "game_path";
    public static final String EXTRA_RES_DIV = "res_div";

    /** Libraries are loaded by the upstream Game.getLibraries() method in this exact order. */
    public static final List<String> REQUIRED_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            "hidapi", "saffal", "openal", "zmusic_uz", "touchcontrols", "GZDM", "uzdoom"));

    /** Exact ELF filenames recorded by the native verifier, including the unified C++ runtime. */
    public static final List<String> REQUIRED_NATIVE_LIBRARY_FILES = Collections.unmodifiableList(Arrays.asList(
            "libhidapi.so", "libsaffal.so", "libopenal.so", "libzmusic_uz.so",
            "libtouchcontrols.so", "libGZDM.so", "libuzdoom.so", "libc++_shared.so"));

    /** Validates the exact ELF filename inventory independently of SDL loadLibrary tokens. */
    public static boolean isValidNativeLibraryInventory(List<String> inventory) {
        if (inventory == null) return false;
        HashSet<String> actual = new HashSet<>(inventory);
        return actual.size() == inventory.size()
                && actual.equals(new HashSet<>(REQUIRED_NATIVE_LIBRARY_FILES));
    }

    /** Engine support assets, not game IWADs; commercial and user data must never be bundled here. */
    public static final List<String> REQUIRED_ENGINE_ASSETS = Collections.unmodifiableList(Arrays.asList(
            "uzdoom.pk3", "uzdoom_game_support.pk3", "lights.pk3", "brightmaps.pk3",
            "game_widescreen_gfx.pk3", "gzdoom.sf2"));

    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(
            "doom1", "doom2", "freedoom", "finaldoom-tnt", "finaldoom-plutonia",
            "heretic", "hexen", "strife", "chex", "hacx"));

    public static final List<String> SUPPORTED_MOD_EXTENSIONS = Collections.unmodifiableList(Arrays.asList(
            "wad", "pk3", "pk7", "zip", "pkz", "7z", "deh", "bex"));

    private GzdoomRuntimeSpec() { }
}
