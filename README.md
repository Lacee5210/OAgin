# OAgin

OAgin is an Android game launcher that brings classic PC games to mobile devices through a unified interface and a collection of open-source engine integrations. It is designed to make supported game engines and their game profiles easier to organize, install, configure and launch from one application.

## What OAgin offers

- **One library for multiple game engines:** manage supported classic game profiles from a single Android application.
- **Game-data import:** add game files that you legally own. OAgin checks expected files and archive structures before preparing a profile.
- **Separate game profiles:** keep each game's imported data, configuration and saved state organized in app-private storage.
- **Touchscreen controls:** use on-screen controls alongside compatible device input.
- **Native Android runtimes:** use ARM64 engine integrations with Android lifecycle handling, including pause and resume.
- **Runtime-aware launching:** OAgin checks whether the selected engine and its required files are available before offering a game launch.

## Integrated engine families

OAgin brings together Android integrations for the following open-source engine projects:

- **OpenJK / JK2MV** — Star Wars: Jedi Knight II: Jedi Outcast (single-player and JK2MV multiplayer) and Jedi Academy (single-player and OpenJK multiplayer).
- **Xash3D FWGS** — GoldSrc games, including Half-Life.
- **GZDoom / UZDoom** — Doom-family games and compatible titles.
- **FTEQW** — Quake-family games.
- **Chocolate Doom** — Doom, Heretic, Hexen and Strife.
- **uHexen2 / Hammer of Thyrion** — Hexen II and Portal of Praevus.
- **Serious Sam** — Serious Sam Classic: The Second Encounter.
- **QuakeSpasm** — Quake and its supported mission packs.
- **ioquake3** — Quake III Arena, Team Arena and OpenArena.
- **dhewm3** — DOOM 3 and Resurrection of Evil.
- **Yamagi Quake II** — Quake II and its supported mission packs.

Support is profile- and engine-specific; the presence of an engine integration does not guarantee compatibility with every game, expansion, mod or device.

## Game files and ownership

OAgin does not include commercial game data, copyrighted assets, paid game files, product keys or user mods. Users must provide game files they are entitled to use. The application validates the expected file layout and stores imported content within the corresponding private game profile.

Some integrations have deliberate platform limitations, such as offline-only play or restricted mod support. Check the selected game's requirements and compatibility before importing its data.

## Project goal

The goal of OAgin is to provide a practical, maintainable Android home for classic PC game engines: a consistent launcher, safer game-data handling, isolated runtime integrations and mobile-friendly controls without replacing the original game content or the work of the upstream engine projects.
