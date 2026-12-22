package com.oagin.app.engine.rtcw;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Immutable launch and provenance contract for the Return to Castle Wolfenstein Android port. */
public final class RtcwRuntimeSpec {
    public static final String ENGINE_ID = "rtcw";
    public static final String GAME_ID = "rtcw";
    public static final String GAME_ACTIVITY = "com.oagin.rtcw.RtcwActivity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.rtcw.sdl.SDLActivity";
    public static final String SDL_GAME_ACTIVITY = "com.oagin.rtcw.RtcwSdlActivity";
    public static final String PROVENANCE_ASSET = "rtcw/oagin-rtcw-runtime.json";
    public static final String EXTRA_GAME_ID = "oagin.rtcw.game_id";
    public static final String EXTRA_GAME_ROOT = "oagin.rtcw.game_root";
    public static final String EXTRA_HOME_DIRECTORY = "oagin.rtcw.home_directory";
    public static final String EXTRA_ARGUMENTS = "oagin.rtcw.arguments";
    public static final int MIN_ANDROID_API = 29;
    public static final String IORTCW_COMMIT = "438e7d413b5f7277187c35b032eb0ef9093ae778";
    public static final String ANDROID_PORT_COMMIT = "a96888bbd3c1ac42e7300d2526c4f71194371ed2";
    public static final List<String> SUPPORTED_GAMES = Collections.unmodifiableList(Arrays.asList(GAME_ID));
    public static final List<String> SUPPORTED_MOD_EXTENSIONS = Collections.emptyList();
    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            "libRTCWSL.so", "libRTCWGL.so", "libRTCWMain.so", "libRTCWCG.so",
            "libRTCWQG.so", "libRTCWUI.so", "libc++_shared.so"));

    private RtcwRuntimeSpec() { }
}
