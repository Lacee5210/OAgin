# OAgin 0.5.52 — Game Library catalogue corrections

This development test candidate adds separate discovery entries for DOOM 3 BFG Edition and Need for Speed: Most Wanted (2005) PC / Black Edition.

## Game Library

- **DOOM 3 BFG Edition** — recognizes a BFG base/_common.resources signature separately from original DOOM 3. The native ARM64 bundle and OAgin Java host are packaged and statically verified, but complete retail-data staging and device launch validation remain pending. BFG is catalogue-only and has no Play action.
- **Need for Speed: Most Wanted (2005) PC / Black Edition** — recognizes a possible PC installation via Speed.exe. This is a discovery placeholder, not a completed engine integration. The upstream PC recompiler expects a specific executable SHA-256; Black Edition compatibility has not been validated. NFS is catalogue-only and has no Play action.
- Existing Quake 4 and other successful engine artifacts are reused by the package-only workflow; no engine rebuild is required for these catalogue changes.

## GZDoom verification

The latest package verification checks that the GZDoom Game Activity directly extends the relocated OAgin SDL Activity and that the original org.libsdl.app2012 DEX namespace is absent. This is static package validation; real-device launch confirmation is still required.

No commercial game executables or game data are included.
