# JK2MV Android integration validation — 2026-12-30

## Scope

This record covers the dedicated Jedi Knight II: Jedi Outcast Multiplayer (jko-mp) path implemented on branch feature/jedi-outcast-multiplayer-android. It is deliberately separate from the existing Jedi Academy Multiplayer (jka-mp) OpenJK client.

## Pinned upstream inputs

| Component | Repository | Commit |
|---|---|---|
| JK2MV client | https://github.com/mvdevs/jk2mv | 7d601454c3db68492289d4d4e3dc30bff39e4246 |
| MVSDK modules | https://github.com/mvdevs/mvsdk | 4c7c463638192aead1ff3de8a88cc5de266bf3a2 |

Both pins are recorded in openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json. The bootstrap checks out these exact revisions and runs the Android patcher twice to exercise idempotency.

## Implemented source contracts

- The catalogue and runtime adapter route jko-mp to the shared OpenJK SDL host, but its native client is the dedicated libjk2mvmp.so, not libopenjk_mp.so.
- The Android host preloads the JK2MV game, cgame, UI and menu libraries by their Android SONAMEs before SDL starts the client.
- The JK2MV client uses the existing OAgin SDL2/GL4ES targets, GLES2 context, SDL audio backend, 16 KB linker flags and Android-safe module loading.
- Cross-compiled QVM tools are disabled; the game/cgame/UI libraries are built as native ARM64 shared objects.
- The generated upstream assetsmv.pk3 is packaged as assets/jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3. The Android gate verifies its SHA-256 and copies it into the private Outcast base/ directory. It does not replace or bundle commercial game archives.
- The Android runtime gate, native verifier, APK verifier and Core restore helper independently check the source lock, library inventory and/or PK3 SHA-256 as appropriate.
- Build selection is restricted to the openjk engine ID. Other engine Cores are not part of this native build.

## Automated checks prepared

| Check | Expected assertion |
|---|---|
| JK2MV source bootstrap | exact commits; second patcher run is idempotent |
| CMake configure/generate | ARM64 architecture; JK2MV client/menu/game/cgame/UI targets; no QVM build tools |
| Asset generation | assetsmv.pk3 target creates a non-empty, valid ZIP/PK3 |
| Link metadata | 16 KB linker flag and shared OAgin native output directory |
| Native verifier | 19 ELF64/AArch64/ET_DYN libraries; 16 KB PT_LOAD alignment; complete DT_NEEDED closure; JK2MV vmMain/dllEntry GLOBAL DEFAULT exports; source and asset provenance |
| Core restore helper | accepts only the expected JK2MV asset/source-lock paths and rechecks hashes |
| APK verifier | 19 exact libraries, hashes, source lock, JK2MV PK3, DEX host classes, no commercial game data, 16 KB ZIP alignment |
| Regression suite | separate jko-mp route and fail-closed asset checks |

## Execution status

**The isolated Android ARM64 build has not yet been executed for this branch.** The above checks are implemented as source/build gates but their CI results are pending. Consequently:

- No JK2MV Android native binary or verified Core release is claimed.
- No new APK containing the JK2MV client is claimed.
- No physical Android device or JK2MV server-browser/networking test is claimed.
- jko-mp remains blocked by the existing fail-closed native inventory/provenance checks until the isolated openjk build and artifact verification succeed.

## Device acceptance after the build

When a verified APK is available, test Jedi Outcast MP separately from both Outcast SP and Academy MP: launch/menu, server browser, LAN and Internet discovery, direct-address connection, disconnect/reconnect, protocol compatibility, touch/gamepad/mouse input, audio, suspend/resume and process recreation. Record device model, Android build, tested game-data version, server version, date and logs before setting any device-verification flag.
