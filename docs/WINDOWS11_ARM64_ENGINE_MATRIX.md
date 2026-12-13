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
| Zandronum | none | Catalogue-only; no native Android runtime build |
| DarkPlaces | none | Catalogue-only; no native Android runtime build |
| id Tech 4 / openQ4 | `scripts/build_openq4_android_arm64.sh` | Dedicated Android arm64-v8a/GLES3 runtime; NDK r30; single-player adapter |

This matrix distinguishes engine registration from a compiled, integrated Android runtime. The build orchestrator is strict: a runtime is not considered available just because the engine is listed in `EngineRegistry`.
