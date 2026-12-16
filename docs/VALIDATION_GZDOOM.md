# GZDoom / UZDoom — OAgin Android ARM64 device validation

## Status

**PASS — user-confirmed working in OAgin 0.5.60** on HONOR CRT-NX1, Android 15 / API 35 (2026-12-16).

The published APK is [OAgin 0.5.60](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.60). It contains the isolated ARM64 GZDoom runtime from native build run [49753493713](https://github.com/Lacee5210/OAgin/actions/runs/49753493713), published as [oagin-engine-gzdoom-49753493713](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-gzdoom-49753493713).

## Device evidence

- The user explicitly reports that GZDoom works in the 0.5.60 APK on the target HONOR device.
- The attached \`oagin.log\` identifies \`APP_START version=0.5.60-debug sdk=35 device=HONOR/CRT-NX1\`.
- The same log records successful \`GZDOOM_ACTIVITY_PREFLIGHT\` with \`gameActivity=com.msa.freedoom.Game\` and \`expectedDirectSuperclass=com.oagin.gzdoom.sdl2012.SDLActivity\`, followed by \`ENGINE_ACTIVITY_HANDOFF engineId=gzdoom\`.
- Additional GZDoom launches in the log include \`doom1\`, \`strife\` and \`finaldoom-tnt\` hand-offs. These log records corroborate launch routing; the user confirmation is the basis for marking the engine as working.

## Native artifact and packaging

- The native runtime is pinned to isolated ARM64 build run \`49753493713\`; its archive is independently published and SHA-256 checked.
- The 0.5.60 combined APK passed the full 13-runtime ARM64 ELF/dependency matrix, native-library SHA-256 attestation, DEX class/string namespace checks and 16 KB ELF/APK ZIP alignment.
- The APK verifier confirmed the relocated \`com.oagin.gzdoom.sdl2012.SDLActivity\` direct superclass and no upstream \`org.libsdl.app2012\` class-name references in DEX or GZDoom native libraries.
- No native GZDoom rebuild is part of OAgin 0.5.61 or 0.5.62. The known-good 0.5.60 native runtime from run 49753493713 is reused unchanged.

## Scope

This record marks GZDoom as user-confirmed working on the reported device/release. It does not assert that every IWAD, mod, game family, control layout, Android API level or device has been tested. API 29 remains a separate validation target.
