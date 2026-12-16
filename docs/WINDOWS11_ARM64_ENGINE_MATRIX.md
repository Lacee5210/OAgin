# OAgin Windows 11 ARM64 build matrix

| Engine registry entry | Build pipeline | Android ARM64 build status |
|---|---|---|
| FTEQW | `scripts/build_fteqw_native.sh` | Integrated build step; target compile required |
| GZDoom / UZDoom port | `scripts/build_gzdoom_native.sh` | Integrated build step; requires pinned full upstream Git checkout |
| Xash3D FWGS | `scripts/build_xash3d_upstream_android.sh` | Integrated build step; recursive upstream checkout and NDK r29 required |
| OpenJK | `scripts/build_openjk_android.sh` | Integrated build step; NDK r28c, Gradle externalNativeBuild |
| Chocolate Doom | `scripts/build_chocolate_doom_android_arm64.sh` | Integrated build step; Doom/Heretic/Hexen/Strife entrypoints |
| uHexen2 | `scripts/build_uhexen2_android_arm64.sh` | Integrated build step; SDL2 and GNU Make |
| Serious Sam Classic | `scripts/build_serioussam_android_arm64.sh` | Integrated LP64 ARM64 build step |
| QuakeSpasm | `scripts/build_quakespasm_android_arm64.sh` | Integrated build step; GL4ES v1.1.6 locked by OpenJK dependency manifest |
| ioquake3 | `scripts/build_ioquake3_android_arm64.sh` | Integrated build step; also serves OpenArena engine source integration |
| dhewm3 | `scripts/build_dhewm3_android_arm64.sh` | Integrated build step; DOOM 3 / RoE offline runtime |
| Yamagi Quake II | `tools/build_yamagi_android_arm64.sh` | Integrated build step |
| Need for Speed: Most Wanted — original Xbox | scripts/build_nfsmw_xbox_android_arm64.sh | Private isolated ARM64 build (NDK r28c); upstream SDL3/XBE recompiler; requires owner XBE; not OAgin-integrated |
| Need for Speed: Most Wanted — PC | scripts/build_nfsmw_pc_android_arm64.sh | Private isolated ARM64 build (NDK r28c); PC recomp + DXVK; requires owner Speed.exe/server.dll/D3DX/ABK inputs; not OAgin-integrated |
| Zandronum | none | Catalogue-only; no native Android runtime build |
| DarkPlaces | none | Catalogue-only; no native Android runtime build |
| id Tech 4 / openQ4 | none | Dependency sources only; not a complete OAgin Quake 4 runtime |

This matrix distinguishes engine registration from a compiled, integrated Android runtime. The build orchestrator is strict: a runtime is not considered available just because the engine is listed in `EngineRegistry`.
