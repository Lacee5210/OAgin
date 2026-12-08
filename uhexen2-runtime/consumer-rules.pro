# SDL invokes the native SDL_main entrypoint dynamically.
-keep class com.oagin.uhexen2.UHexen2Activity { *; }
-keep class com.oagin.uhexen2.sdl.** { *; }
