# OAgin 0.5.18 — uHexen2 / Hammer of Thyrion integration

## New integration

- Replaced the uHexen2 metadata-only entry with a dedicated `:uhexen2-runtime` module and `UHexen2RuntimeAdapter`.
- Added separate Hexen II and Portal of Praevus profile mappings.
- Pinned uHexen2 1.5.10 and SDL 2.32.10 source archives by SHA-256; added repeatable source preparation and OAgin `-basedir` / `SDL_main` patches.
- Added isolated SDL Java/JNI namespace `com.oagin.uhexen2.sdl`, SDL alias `libH2SL.so` / `H2SL` and engine SONAME `libuhexen2.so`.
- Added a private SDL Activity, touch controls based on upstream default bindings and Activity pause/destroy key-release handling.
- Added Hexen II PAK validation and profile-private import: base game requires `data1/pak0.pak` and `data1/pak1.pak`; Portal of Praevus additionally requires `portals/pak3.pak`.
- Added NDK ARM64 build, ELF/16 KB/SONAME/dependency verifier and final APK manifest/hash verifier; integrated uHexen2 into the six-engine matrix, global build script and CI workflow.
- Kept archive-only mods disabled and commercial game data excluded.
- Updated app version to `0.5.18` / versionCode `26`.

## Validation and known limitations

The 75-test Python regression suite passes. A host/Linux Release build linked the uHexen2 client and exported `SDL_main`; `readelf` verified host ELF64 x86-64 `ET_DYN`, `DT_SONAME=libuhexen2.so` and host SDL dependency. Source archive hashes and source patch idempotence passed. The project-wide SDL SONAME/JNI package audit reports no collisions.

The workspace has no Android SDK/NDK or connected device, so no `arm64-v8a` uHexen2 libraries or final APK were produced. The supplied upstream SDL2 patch is experimental; the Android port must pass the NDK build, dependency/16 KB checks, APK verification and device smoke tests before the runtime can be considered ready. Its manifest remains un-attested and the app blocks launch. The global six-engine matrix remains 1/6 (OpenJK only).
