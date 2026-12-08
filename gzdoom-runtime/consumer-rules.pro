# Keep JNI entry points and SDL subclasses when consumer apps enable shrinking.
-keep class org.libsdl.app.NativeLib { *; }
-keep class org.libsdl.app2012.** { *; }
-keep class com.msa.freedoom.Game { *; }
-keep class com.msa.freedoom.AppSettings { *; }
