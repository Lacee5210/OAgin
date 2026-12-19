package com.oagin.app.engine.fteqw;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Versioned contract for the FTEQW Android runtime integrated by OAgin. */
public final class FteqwRuntimeSpec {
    public static final String ENGINE_ID = "fteqw";
    public static final String GAME_ACTIVITY = "com.fteqw.FTENativeActivity";
    public static final String NATIVE_LIBRARY = "ftedroid";
    public static final String EXTRA_RUNTIME_DIRECTORY = "oagin.fteqw.runtime_directory";
    public static final String EXTRA_GAME_ID = "oagin.fteqw.game_id";
    public static final int MIN_ANDROID_API = 29;
    public static final int REQUIRED_GLES_VERSION = 0x00020000;
    public static final String RUNTIME_ASSET_ROOT = "fte/";
    public static final String PROVENANCE_ASSET = "fte/oagin-fteqw-runtime.json";

    /** Assets originating from the upstream Android port, not commercial game content. */
    public static final List<String> REQUIRED_ENGINE_ASSETS = Collections.unmodifiableList(Arrays.asList(
            "fte/fte.cfg",
            "fte/configs/touch.cfg",
            "fte/res/drawable/touch_attack.tga",
            "fte/res/drawable/touch_jump.tga",
            "fte/res/drawable/touch_moveback.tga",
            "fte/res/drawable/touch_moveforward.tga",
            "fte/res/drawable/touch_moveleft.tga",
            "fte/res/drawable/touch_moveright.tga",
            "fte/res/drawable/touch_turnleft.tga",
            "fte/res/drawable/touch_turnright.tga"));

    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(
            "quake1", "quake1-enhanced", "quake1-hipnotic", "quake1-rogue", "quake2", "quake2-xatrix",
            "quake2-rogue", "quake3", "hexen2"));

    /** FTEQW loads package archives from the selected game directory. Config/data/map loose files are not mods. */
    public static final List<String> SUPPORTED_MOD_EXTENSIONS = Collections.unmodifiableList(Arrays.asList("pak", "pk3"));

    private FteqwRuntimeSpec() { }
}
