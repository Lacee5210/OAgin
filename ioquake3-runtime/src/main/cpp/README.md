# ioquake3 Android native build inputs

The reviewed upstream source is stored as `third_party/sources/ioq3-main.zip` and
is extracted and patched deterministically by `scripts/prepare_ioquake3_source.py`.
SDL 2.32.10 is extracted from the pinned source archive and its Java/JNI namespace
is relocated to `com.oagin.ioquake3.sdl` before the Android build.

The Android native builder creates exactly `libQ3SL.so` and `libioquake3.so` for
`arm64-v8a`, verifies the exported SDL_main entry point, SONAMEs, DT_NEEDED closure,
16 KB PT_LOAD alignment and SHA-256 provenance, then writes the runtime attestation.
No prebuilt or placeholder native libraries are stored in this directory.
