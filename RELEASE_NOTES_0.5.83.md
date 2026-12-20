# OAgin 0.5.83

- Add a shared persistent game-data launch-stage cache for GZDoom, Chocolate Doom, uHexen2, Serious Sam, FTEQW, ioquake3, DOOM 3 BFG, dhewm3, QuakeSpasm, Quake 4, Yamagi, Q2REPRO, Xash3D and ABI v1 Core plugins.
- Cache identity includes each source URI, byte size, last-modified timestamp and private destination path. Missing or unreliable provider metadata bypasses caching and uses the existing copy/validation path.
- Reuse staged game and mod archives on unchanged launches; invalidate and restage when sources or staged outputs change. Preserve profile saves/configuration outside managed staging directories.
- Keep OpenJK's verified base-directory reuse and Outlast's validated whole-installation reuse paths intact.
- Keep per-engine Core verification, launch preflight and adapter-specific final validation enabled.
- Retain the installed-games-only catalogue, Core-provisioned game folders and the new dark navy/cyan cyberpunk launcher interface.
- Reuse the previously verified 13-engine ARM64 Core matrix; this application update does not request independent native engine rebuilds.
- App version 0.5.83 / versionCode 91.
- Physical-device launch-time comparison and gameplay smoke tests remain separate from CI/APK packaging validation.
