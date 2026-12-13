# OAgin 0.5.9 — OpenJK Android native-port source work

## Added

- Android shared-library build configuration for Jedi Academy SP and Jedi Outcast SP.
- SDL2 Android Activity host and initial touchscreen overlay, with SDL Java sources relocated to a private package to avoid Xash3D DEX collisions.
- GL4ES-based legacy OpenGL compatibility path with an explicit GL procedure resolver.
- Android-only dynamic game/renderer module lookup constrained to the packaged native-library directory/sonames.
- SDL2 2.32.10 checksum verification and GL4ES commit lock bootstrap.
- Native build orchestration, ARM64/ELF/16 KB alignment/dependency/hash verifier and APK inventory verifier.
- Documentation of native architecture, licenses, build requirements and device validation checklist.

## Not yet complete

- Android ARM64 native build and final APK were not produced in the preparation environment (Android SDK/NDK, CMake 3.22.1 and dependency network access were unavailable).
- No device launch, level rendering, audio, touchscreen/gamepad, save/load or suspend/resume test was performed.
- OpenJK remains unavailable in the launcher until native libraries pass provenance/ELF/APK checks. Device verification remains a separate requirement.
- Jedi Outcast support upstream is less mature than Jedi Academy SP; each game needs separate testing.

No commercial Jedi Outcast or Jedi Academy data is included.
