# OAgin 0.5.45 — GZDoom SDL startup namespace fix

Date: 2026-12-13  
Android package: `versionName=0.5.45`, `versionCode=53`

## Reported failure

The Android device showed an SDL startup dialog stating that it could not find
`org.libsdl.app2012.SDLActivity`. The app-side `oagin.log` records successful
game discovery, private profile staging and an Activity hand-off for
`gameId=doom1`, `engineId=gzdoom`. The failure therefore occurs after OAgin has
staged the selected game data, while Android resolves the GZDoom SDL Activity
class hierarchy.

## Root cause and gap

OAgin's GZDoom runtime contract already expects
`com.oagin.gzdoom.sdl2012.SDLActivity`; the importer relocates the upstream
`org.libsdl.app` and `org.libsdl.app2012` packages. However, the APK verifier
only checked for the presence of the new class descriptors. It did not reject
the old `org.libsdl.app2012` descriptor if it survived in DEX bytecode.
Consequently, a package could pass the positive class-presence check while
retaining the exact stale superclass reference reported by Android.

## Changes

- The GZDoom import step now fails closed unless the relocated
  `SDLActivity.java` and `NativeLib.java` exist and `Game.kt` imports and
  extends the relocated SDL Activity.
- The import step scans the GZDoom Java, Kotlin and JNI source trees and rejects
  legacy `org.libsdl.app2012` package paths and JNI prefixes.
- The runtime consumer shrinker rules now preserve the relocated
  `com.oagin.gzdoom.sdl` and `com.oagin.gzdoom.sdl2012` classes.
- The final merged-APK verifier now rejects legacy GZDoom SDL class/package
  references in DEX, even if the new Activity descriptor is also present.
- A synthetic APK regression test inserts
  `Lorg/libsdl/app2012/SDLActivity;` and verifies that packaging is rejected.
- The app version is advanced to 0.5.45 / versionCode 53 so the fixed APK can be
  installed as an update over 0.5.44.

## Native-build isolation

This is an Android Java/Gradle packaging and verification correction. No
engine C/C++ source, `.so` binary, engine provenance manifest or individual
native engine artifact is rebuilt. The verified packaging workflow restores
the previously successful per-engine artifacts and assembles the application
APK after the updated source and DEX checks pass.

## Validation status

- Repository-level source checks and regression tests are included in this
  commit.
- Android package workflow and final APK verification: pending for this commit.
- Physical-device installation and Doom launch test: pending. A successful CI
  package proves the DEX guard and APK contents, not a real-device gameplay
  result.
- Native process diagnostics still require Android logcat; the app-side log
  records the application-side Activity hand-off but cannot capture all SDL or
  native child-process output.
