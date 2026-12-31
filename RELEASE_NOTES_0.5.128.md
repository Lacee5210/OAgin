# OAgin 0.5.128 — superseded for Jedi Outcast Multiplayer

The 0.5.128 candidate packaged the first GL4ES procedure-resolution hotfix. It updated the OpenJK-owned renderer and SDL source paths, but did **not** patch the separately pinned JK2MV client's own renderer and SDL procedure resolver.

The 2026-12-31 18:12 device log confirms that `libjk2mvmp.so` loaded and entered `SDL_main`, while the game still failed with `bad getprocaddress`. Therefore this candidate must not be treated as a successful Jedi Outcast Multiplayer startup fix.

The missing JK2MV-specific source patch is addressed in **OAgin 0.5.129**. See [docs/VALIDATION_JK2MV_ANDROID.md](docs/VALIDATION_JK2MV_ANDROID.md) for the corrected source analysis and validation record.
