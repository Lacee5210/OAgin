# Return to Castle Wolfenstein Android runtime

OAgin's `rtcw-runtime` is a dedicated Android ARM64 integration of the iortcw single-player engine through the pinned 3DRTCW Android SDL2/GL4ES port. It is an Activity/JNI module for the current APK integration; it is not an OAgin Core Host API v1 plugin yet.

## User-provided data

The APK and native module do not contain commercial RTCW game files. Import a complete, licensed single-player installation into OAgin so these files are present below `game-incoming/main/`:

- `pak0.pk3`
- `sp_pak1.pk3`
- `sp_pak2.pk3`
- `sp_pak3.pk3`
- `sp_pak4.pk3`

OAgin validates each archive's ZIP central directory and rejects unsafe paths, duplicate case-insensitive names, oversized entries and missing required packages before SDL native libraries are loaded. The engine is still responsible for validating game version/content compatibility.

## Scope

- ARM64 Android, SDL2, GL4ES and iortcw single-player only.
- Multiplayer, user mods and optional game-data packs are not enabled in the initial adapter.
- Saves/configuration use an app-private, per-profile `rtcw-home/` directory.
- The runtime uses OAgin-private SONAMEs: `libRTCWSL.so`, `libRTCWGL.so`, `libRTCWMain.so`, `libRTCWCG.so`, `libRTCWQG.so` and `libRTCWUI.so`.
- The pinned upstream revisions and generated native-library SHA-256 values are recorded in `oagin-rtcw-runtime.json`.

## License

The engine includes GPL-licensed iortcw and Android-port code, the zlib-licensed SDL2 library and MIT-licensed GL4ES. The bootstrap process copies the exact upstream license and NOTICE files into `licenses/` in this asset directory. Distributing this module therefore requires compliance with the applicable GPL source-offer and notice obligations.

Upstream game data remains governed by the original game's license and is never redistributed by OAgin.