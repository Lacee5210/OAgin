# Keep the OAgin SDL activity and its JNI-facing SDL bridge stable in release builds.
-keep class su.xash.engine.XashActivity { *; }
-keep class org.libsdl.app.** { *; }
-keepclasseswithmembernames class * { native <methods>; }
