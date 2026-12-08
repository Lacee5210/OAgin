# OAgin 0.5.2 — GZDoom Android import and build hardening

- Fixed the upstream SDL glue resource namespace: imported Java/Kotlin sources that use unqualified Android `R` resources receive an explicit `com.msa.freedoom.R` import.
- The importer now requires the upstream `NativeConsoleBox.java` JNI callback class before copying the runtime.
- Preserved the upstream `INTERNET`, `ACCESS_WIFI_STATE`, and `VIBRATE` permissions and `largeHeap` application setting in the runtime library manifest.
- Set Java and AGP built-in Kotlin compilation targets to JVM 17 in both native runtime modules.
- Updated 16 KB documentation: API 36 release requires native ELF alignment globally and APK ZIP alignment separately.
- Version code 10, version name 0.5.2.

## Release boundary

The source archive still does not contain the upstream GZDoom/UZDoom C/C++ source checkout, built ARM64 `.so` files or engine support archives. This workspace has no Android SDK/NDK and cannot resolve external source/build downloads. The adapter and reproducible import/build/verification scripts are present, but no installable APK or working gameplay runtime is claimed.
