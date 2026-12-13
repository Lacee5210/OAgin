package com.oagin.app.engine.quake4;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Pinned OAgin contract for the openQ4 Android/GLES3 Quake 4 runtime. */
public final class Quake4RuntimeSpec {
    public static final String ENGINE_ID = "idtech4";
    public static final String GAME_ID = "quake4";
    public static final String GAME_ACTIVITY = "com.oagin.openq4.OpenQ4Activity";
    public static final String SDL_ACTIVITY_CLASS = "com.oagin.openq4.sdl.SDLActivity";
    public static final String PROVENANCE_ASSET = "openq4/oagin-openq4-runtime.json";
    public static final String PACKAGE_VERSION_ASSET = "openq4/openq4-package-version.txt";
    public static final String PACKAGE_MANIFEST_ASSET = "openq4/openq4-package-manifest.txt";
    public static final String EXTRA_GAME_ROOT = "com.oagin.openq4.extra.GAME_ROOT";
    public static final String EXTRA_USER_ROOT = "com.oagin.openq4.extra.USER_ROOT";
    public static final int MIN_ANDROID_API = 29;
    public static final String SOURCE_REPOSITORY = "themuffinator/openQ4";
    public static final String SOURCE_TAG = "v0.15.0";
    public static final String SOURCE_COMMIT = "0fc858e6e7ea771859c122249a255a402f9c6363";
    public static final String NDK_VERSION = "30.0.16248370";
    public static final String SDL_VERSION = "3.4.18";
    public static final String SDL_SONAME = "libSDL3.so";
    public static final String SDL_LOAD_LIBRARY_NAME = "SDL3";
    public static final String SDL_JAVA_PACKAGE = "com.oagin.openq4.sdl";
    public static final String OPENAL_SOFT_VERSION = "1.25.2";
    public static final String OPENAL_SOFT_SHA256 =
            "fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894";
    public static final String CXX_RUNTIME_SONAME = "libc++_q4.so";

    public static final List<String> REQUIRED_NATIVE_LIBRARIES = Collections.unmodifiableList(Arrays.asList(
            "libSDL3.so",
            "libquake4.so",
            "librenderer-gles_arm64.so",
            "libgame-sp_arm64.so",
            "libgame-mp_arm64.so",
            "libopenal.so",
            "libc++_q4.so"
    ));

    public static final List<String> REQUIRED_RETAIL_PK4 = Collections.unmodifiableList(Arrays.asList(
            "pak001.pk4", "pak002.pk4", "pak003.pk4", "pak004.pk4", "pak005.pk4",
            "pak006.pk4", "pak007.pk4", "pak008.pk4", "pak009.pk4", "pak010.pk4",
            "pak011.pk4", "pak012.pk4", "pak013.pk4", "pak014.pk4", "pak015.pk4",
            "pak016.pk4", "pak017.pk4", "pak018.pk4", "pak019.pk4", "pak020.pk4",
            "pak021.pk4", "pak022.pk4"
    ));

    private Quake4RuntimeSpec() { }
}
