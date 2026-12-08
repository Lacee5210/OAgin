# OAgin 0.5.7 — uploaded engine-source inventory

This inventory records the exact source archives uploaded to the OAgin project and inspected while preparing the 0.5.7 engine-porting matrix. SHA-256 values identify the inspected bytes. The upstream ZIP files remain attached to the project conversation; they are **not duplicated** in this OAgin release ZIP to avoid embedding hundreds of megabytes of redundant source snapshots.

| Uploaded archive | SHA-256 | Review classification |
|---|---|---|
| `chocolate-doom-master.zip` | `28103163063ff1485a91321136cb57dd8ee4455c750f8e75eeb00566825bca96` | Desktop CMake/SDL source; metadata-only Android candidate |
| `xash3d-fwgs-master.zip` | `060740d6590206b835b37127d656df278d81bab09c07b3e3ea236b968785b422` | Android ARM64 project; ZIP omits Git submodules, use recursive Git checkout for builds |
| `Serious-Sam-Android-master.zip` | `24f35054cbb5fec0c5041bec953ddddbb34f6623276705684c902de98ffbc3ea` | Android source wrapper, curated into `serioussam-runtime`; LP64 source port and Android ARM64 builder integrated in OAgin 0.5.19. The upstream checkout contained a commercial GRO data archive and a private signing key; both were removed from the working tree and release package. |
| `uhexen2-master.zip` | `4fd8f9e632d69df6cd39d7777d4122af7ceec61f2d309b6bad8c2bb8bda2cb71` | Hexen II 1.5.10 source; now source-integrated with OAgin Android adapter; upstream SDL2 patch remains experimental |
| `quakespasm-master.zip` | `17f52bc708d4c5cf4c7caabb2a53e3711b2ef74fdd0cdfa0eed1daa73844c4a4` | Desktop source; Android app glue not present in inspected archive root |
| `quake2-8.70.zip` | `f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5` | Yamagi Quake II source |
| `ioq3-main.zip` | `18c8e7dcd42d1d4c31189020fcd0a4178ffbee9bb43c322cdc8d8f2cbc0e0023` | ioquake3 source; Android app glue not present in inspected archive root |
| `openarena-engine-master(1).zip` | `fa7a3c15bd5fced72ece685c1fce6178fe4ccba1383494cd000c361d1f064c49` | OpenArena engine source; Android app glue not present in inspected archive root |
| `iortcw-master.zip` | `3d562383dc8962b466304c2a20ae2ec747d7c99b3fbed81d18eb4089a2a9331a` | Return to Castle Wolfenstein source; Android app glue not present in inspected archive root |
| `dhewm3-master.zip` | `cf8bc8f502b5d6a9ed86e63bb5cb71b8eb273002b84e201ab1b6f703ce720600` | Doom 3 source; bundled Android manifest belongs to an ImGui example, not dhewm3 |
| `OpenJK-master.zip` | `f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295` | Jedi Academy SP / Jedi Outcast SP CMake source; desktop-only SDL assets, no Android glue/JNI/SDL source; OAgin fail-closed adapter added in 0.5.7 |
| `thedarkmod.2.14.src.zip` | `ec0d8b70305474f2fe11e8eb768110e0707b04eae852eb1e9ab3434c13267b2d` | The Dark Mod source; Android app glue not present in inspected archive root |
| `wolf3d-master.zip` | `64df6cec7357366b439bcdcb7fb51305c035e3abd853518c4a825613804c224e` | Original DOS source and restrictive `LICENCE.DOC`; excluded from runtime registration |
| `freedoom-master.zip` | `2b2a95b9a9e3ebdbd90a12b75e91324b140094b96951f79fcadbe1cb86968909` | Doom-family replacement game data, not an engine |
| `gzdoom-master.zip` | `094384c08e291ffd5f3a77981ea5531283f9138f2d073de02f050c8a685f61ef` | GZDoom upstream source archive |
| `UZDoom-trunk.zip` | `2f1eec17bd741d9d693cf0365caf48b4d79536842a79eecd8141df609b06b947` | UZDoom source; Android-looking Gradle files are in a vendored FluidSynth test sample |
| `openq4-0.14.1-android-dependency-sources.zip` | `509af7c29a74674845798754bd0bdce9867260657099b2f9c969e76bbf7f3207` | Android dependency sources, not a complete Quake 4 engine app |
| `fteqw-master.zip` | `f3a743e8ad36e8b692a2fc3e2083afc9bc3e47a6c0a3d37179a2a8a3042f90e5` | FTEQW / FTEDroid source archive used for OAgin 0.5.4 |
| `OAgin-0.1.0-source.zip` | `bc9a96ca13571f0a24f70f4155762541674a38f4b5be7b73ebc735b114139807` | Earlier OAgin baseline |
| `OAgin-0.5.3-source(1).zip` | `0b2ee1a1601c36ca24fa3a08b028c4bf0cc4d93422f1c5ab24545843b03ccfce` | Earlier OAgin baseline |
| `OAgin-0.5.4-FTEQW-source(1).zip` | `1ba6a9622cf8454ee13fd188667a98f2b310e2ab6666aa9d8f0676a08bba89b1` | Previous FTEQW-integrated OAgin baseline |

## Reproducible-source boundary

A ZIP snapshot can be suitable for read-only source review but may not preserve Git submodule relationships, commit identities, or submodule content. Xash3D is specifically build-gated on a recursive Git checkout and an exact upstream commit. Do not substitute a source ZIP for that checkout. The Wolf3D archive also contains license terms that make it unsuitable for bundling or treating as a permissive open-source runtime.
