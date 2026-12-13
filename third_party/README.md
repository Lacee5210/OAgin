# Third-party source checkouts and retained source archives

This directory retains source provenance for OAgin engine modules. Do not commit upstream working trees or generated `.so` files into the OAgin project archive by default.

- FTEQW: `sources/fteqw-master.zip` is the source archive supplied for the OAgin 0.5.4 FTEDroid integration. Its exact SHA-256 is recorded in `fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json`; the upstream license is preserved under `licenses/fteqw/LICENSE`. The import script can unpack this archive into `third_party/fteqw-master/` or consume `OAGIN_FTEQW_SOURCE_DIR`.
- GZDoom: the importer fetches its reviewed source into `third_party/GZDoom-Android-2026/` and records the exact upstream commit in its runtime provenance manifest.

Retain all upstream licenses and notices under `third_party/licenses/` when importing or redistributing a runtime. Commercial game data and user mods must not be placed in retained engine source archives or application assets.
