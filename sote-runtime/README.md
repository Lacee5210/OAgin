# SOTE PC native runtime foundation

This is a clean-room Android ARM64 foundation for the PC 1.1 release of
Star Wars: Shadows of the Empire. It is not the Nintendo 64 game and it does
not execute `Sdata/Shadows.exe`, `SOTE.EXE`, or any Windows DLL.

## Current scope

- Verify the 32 DATAxx resource files are PE32/I386 containers without loading
  or executing them.
- Recognize the currently measured SMUSH ANIM/AHDR, BMP, RIFF/WAVE and OggS
  file signatures.
- Parse the OAgin ABI v1 launch request's `gameDirectory` field safely.
- Expose the ABI v1 plugin query symbol.
- Refuse a playable launch until the DATAxx container reader, game loop,
  renderer, audio and input implementation exist.

See [the engineering status](../docs/SOTE_NATIVE_ENGINE_STATUS.md) for the
evidence and next acceptance gates.

## Host regression tests

```bash
cmake -S sote-runtime -B /tmp/sote-host -G Ninja -DSOTE_BUILD_TESTS=ON
cmake --build /tmp/sote-host --parallel 2
ctest --test-dir /tmp/sote-host --output-on-failure
```

## Isolated Android ARM64 build

```bash
bash scripts/build_sote_android_arm64.sh
```

The build requires the Android SDK and NDK 28.2.13676358. It writes build
outputs to a SOTE-specific temporary directory and creates only the
`libstar_wars_shadows_oagin_plugin.so` ABI v1 library. A successful build
is not a playable Core and is not a release.
