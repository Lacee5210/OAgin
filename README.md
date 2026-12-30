# OAgin

OAgin is an Android game launcher that brings classic PC games to mobile devices through a unified interface and a collection of open-source engine integrations. It is designed to make supported game engines and their game profiles easier to organize, install, configure and launch from one application.

## What OAgin offers

- **One library for multiple game engines:** manage supported classic game profiles from a single Android application.
- **OASYS interface:** near-black surfaces, amber-orange headings and primary actions, cyan secondary actions, monospaced labels and chamfered panels/buttons across the Library, Cores, Mods, Settings and launch-progress screens. The header shows only the OAgin name and app version.
- **Game-data import:** add game files that you legally own. OAgin checks expected files and archive structures before preparing a profile.
- **Separate game profiles:** keep each game's imported data, configuration and saved state organized in app-private storage.
- **Touchscreen controls:** use on-screen controls alongside compatible device input.
- **Native Android runtimes:** use ARM64 engine integrations with Android lifecycle handling, including pause and resume.
- **Runtime-aware launching:** OAgin checks whether the selected engine and its required files are available before offering a game launch.
- **Shared launch-stage cache:** unchanged game archives and mod files are reused from the private per-profile staging directory instead of being copied again on every launch.
- **Every-Core launch progress:** all 16 launchable built-in and ABI v1 Core paths show a full-screen preparation indicator; cache misses report the file currently being copied, while unchanged staged data is reused on later launches.
- **Engine Core Store:** discover, download, update and remove independently published ARM64 engine packages from the public OAgin GitHub Releases feed. Inactive old Core versions are cleaned automatically on a safe startup.
- **In-app application updates:** check the latest stable OAgin APK release, download it through the launcher and verify its SHA-256, package identity and signing certificate before handing installation to Android. Obsolete private APK downloads are removed automatically on the next app start.

## Integrated engine families

OAgin brings together Android integrations for the following open-source engine projects:

- **OpenJK + JK2MV** — Star Wars: Jedi Knight II: Jedi Outcast and Jedi Academy. Jedi Outcast Multiplayer uses a separate pinned JK2MV ARM64 client and native MVSDK modules; its Android build and physical-device acceptance are tracked independently from Jedi Academy Multiplayer.
- **Xash3D FWGS** — GoldSrc games, including Half-Life.
- **GZDoom / UZDoom** — Doom-family games and compatible titles.
- **FTEQW** — Quake I/II/III and Hexen II. Classic Quake 1 gameplay touch controls are visible and working on the target Android device (user-confirmed 2026-12-30; OAgin 0.5.123). Quake Enhanced (KEX rerelease) has a separate `quake1-enhanced` profile that stages the original `rerelease/QuakeEX.kpf` basedir support file alongside `id1/pak0.pak`; its separate device retest remains pending.
- **Chocolate Doom** — Doom, Heretic, Hexen and Strife.
- **uHexen2 / Hammer of Thyrion** — Hexen II and Portal of Praevus.
- **Serious Sam** — Serious Sam Classic: The Second Encounter.
- **QuakeSpasm** — Quake and its supported mission packs.
- **ioquake3** — Quake III Arena, Team Arena and OpenArena.
- **dhewm3** — DOOM 3 and Resurrection of Evil.
- **RBDoom3BFG** — DOOM 3 BFG Edition (separate BFG `.resources` data format).
- **Yamagi Quake II** — Quake II and its supported mission packs.
- **Quake II Enhanced / Q2REPRO** — KEX rerelease runtime distributed as a separate Engine Core; requires only the user-provided `baseq2/pak0.pak`. OAgin 0.5.124 restores GLES3 rendering, and 0.5.125 fixes the full-forward joystick slow-walk. OAgin 0.5.126 adds a dedicated press-and-hold WHEEL button (`F8` → `+wheel`) and reasserts the crouch binding (`C` → `+movedown`) from the app-private `baseq2/oagin-mobile-controls.cfg`. Device acceptance is pending.
- **Quake 4 / openQ4** — Quake 4 single-player and multiplayer through the dedicated SDL3 runtime. OAgin 0.5.119's centered 16:9 gameplay viewport and graphics are fully working on the target Android device, user-confirmed on 2026-12-29.
- **Outlast (Linux port)** — the separately downloadable ARM64 Lazy JIT Core runs the user's Linux x86-64 GOG installation. Windows-only `OLGame.exe` files are not compatible with this Core.
- **Return to Castle Wolfenstein (single-player)** — the iortcw-based ARM64 runtime uses an APK-owned SDL2 host and a separately downloadable `rtcw` Engine Core. Import the original single-player PK3 game data; multiplayer and external mods are not included. First-launch and physical-device gameplay validation remain pending.

DOOM 3 BFG uses a separately downloadable ARM64 Engine Core from the CORES tab. The base APK contains only its isolated Activity/JNI host and touch-control integration; the BFG engine libraries and native provenance manifest are not bundled in the APK. It requires a complete, user-provided BFG Edition installation; original DOOM 3 `.pk4` files are not compatible. The current Core, #50660928840, was confirmed by the user to launch and work on a physical Android device on 2026-12-20. Detailed feature-by-feature validation is tracked in [the BFG validation record](docs/VALIDATION_DOOM3_BFG.md).

Support is profile- and engine-specific; the presence of an engine integration does not guarantee compatibility with every game, expansion, mod or device.

## Updating OAgin itself

OAgin checks the public GitHub Latest Release when it starts and offers a manual check in Settings. When a newer stable ARM64 APK exists, it can be downloaded inside OAgin. The launcher checks the release SHA-256, APK package/version and signing certificate before enabling **INSTALL OAGIN**. Android's system PackageInstaller displays the final confirmation; OAgin never silently replaces itself. See [APP_UPDATES.md](docs/APP_UPDATES.md) for the release asset and verification contract.

## Android touch and cursor input

SDL-based engines use a shared touch HUD with separate relative-mouse and cursor-visibility state. Menu taps are delivered as absolute cursor movement followed by a click, while gameplay look gestures remain relative. OpenJK also switches its native SDL input loop to absolute cursor mode whenever the UI key catcher is active; DOOM 3 BFG maps menu cursor deltas through its supported native motion callback because its pinned native interface does not expose a mouse-position callback. The engine-specific fixes and regression checks are documented in [Android touch input and cursor handling](docs/TOUCH_INPUT_ANDROID.md).

## Game files and ownership

OAgin does not include commercial game data, copyrighted assets, paid game files, product keys or user mods. Users must provide game files they are entitled to use. The application validates the expected file layout and stores imported content within the corresponding private game profile.

Some integrations have deliberate platform limitations, such as offline-only play or restricted mod support. Check the selected game's requirements and compatibility before importing its data.

## Shared Android game library

On Android 11 and later, after the user grants OAgin the system **All files access** permission, the app automatically creates this public folder tree beside `DCIM` and `Download`:

```text
/storage/emulated/0/OAgin/
├── Games/       # game-specific folders and user-provided game data
├── Logs/
│   └── oagin.log
└── README.txt   # folder layout and import guidance
```

OAgin creates the `Games` root without pre-creating folders for every supported title. The `Games` folder is scanned automatically. After a Core is installed, OAgin does not pre-create folders for every supported title: after a Core is successfully downloaded and verified, it creates only the game-specific folder(s) declared by that Core manifest or the known legacy engine mapping. These folders are empty destinations, not installed games. A title appears in the Library only after its required game-data signatures are detected; incomplete or ambiguous data remains hidden. Its metadata index is built in the background and reused from a compressed app-private cache on later starts; use **SCAN LIBRARY** after adding or removing files externally. Existing SAF game-folder and file pickers remain available when permission is declined or on Android 10. The shared directory is only the user-visible source library: before native launch, OAgin continues to stage the required files into the existing app-private per-profile directory. If public all-files access is unavailable, OAgin uses a writable saved SAF tree; without either destination, the Core remains installed and folder setup is shown as pending.

The file log records app start/exit, shared-storage permission and setup, game-library scans, file staging, launch requests, Java-side launch failures and uncaught Java exceptions. If shared access has not been granted, the app writes to an app-private fallback and migrates that log after access is granted. Native process crashes/signals are not guaranteed to appear in this Java-side file log; use Android logcat for native crash diagnostics.

**Permission and distribution note:** Android 11+ requires a separate user-approved all-files access setting for automatic creation and scanning at the shared-storage root. Google Play restricts this high-risk permission to apps whose core use case qualifies. A Play Store build may need a SAF-only distribution variant or a different user-selected folder workflow. See [Shared storage layout](docs/SHARED_STORAGE_LAYOUT.md).

## Project goal

The goal of OAgin is to provide a practical, maintainable Android home for classic PC game engines: a consistent launcher, safer game-data handling, isolated runtime integrations and mobile-friendly controls without replacing the original game content or the work of the upstream engine projects.

## Modular Engine Cores

The Core Store reads public, independently published ARM64 engine Releases directly from `Lacee5210/OAgin`. Core discovery and downloads require no GitHub account, personal access token or API key. Core archives are checked against their SHA-256 sidecars and AArch64/16 KB ELF requirements before activation. Each installed Core is versioned in app-private storage and updates preserve the previous version until verification succeeds.

## Generic Engine Core Host

OAgin includes a versioned native Core Host ABI v1 for new compatible engines. A Core that supplies its engine libraries, an `oagin_core_query_v1` plugin entrypoint and a verified `oaginCorePlugin` runtime descriptor can be discovered, installed, registered and launched through the APK-owned generic host without adding a Java Activity, Gradle module or engine-specific registry entry to OAgin. Its game-data rules are declarative and are enforced before files are staged into app-private storage.

Legacy engines that still require their own Android Activity/JNI host remain on their existing adapters until they are migrated once to ABI v1. A Core archive containing only native libraries is not automatically a plug-and-play engine. The generic ABI and package/device validation status are documented in [Core Host API v1](docs/CORE_HOST_API_V1.md) and [Engine Cores](docs/ENGINE_CORES.md).
