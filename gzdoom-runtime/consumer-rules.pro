# Keep the relocated SDL JNI entry points and the separate SDL2_OpenTouch
# Activity package. The original org.libsdl.app2012 package is not shipped.
-keep class com.oagin.gzdoom.sdl.NativeLib { *; }
-keep class com.oagin.gzdoom.sdl.SDLOpenTouch { *; }
-keep class com.oagin.gzdoom.sdl2012.** { *; }
-keep class com.msa.freedoom.Game { *; }
-keep class com.msa.freedoom.AppSettings { *; }
