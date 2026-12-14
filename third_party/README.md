# Third-party source checkouts and retained source archives

This directory retains source provenance for OAgin engine modules. Do not commit upstream working trees or generated .so files into the OAgin project archive by default.

- FTEQW: sources/fteqw-master.zip is the source archive supplied for the OAgin 0.5.4 FTEDroid integration. Its exact SHA-256 is recorded in fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json; the upstream license is preserved under licenses/fteqw/LICENSE. The import script can unpack this archive into third_party/fteqw-master/ or consume OAGIN_FTEQW_SOURCE_DIR.
- GZDoom: the importer fetches its reviewed source into third_party/GZDoom-Android-2026/ and records the exact upstream commit in its runtime provenance manifest.
- DOOM 3 BFG Edition: scripts/import_doom3bfg_runtime.sh fetches the pinned idTech4A++ source commit 413a7b318078286ce5c4f2c4c1923491586999c1 into .cache/doom3bfg-upstream using sparse checkout. The selected BFG source, Q3E JNI glue, SDL2, Oboe, libdwarf, OpenAL Soft and Android include dependencies are prepared there; the checkout is not committed. Preserve the BFG LICENSE.md and LICENSE_EXCEPTIONS.md notices when the source is later imported or redistributed.

Retain all upstream licenses and notices under third_party/licenses/ when importing or redistributing a runtime. Commercial game data and user mods must not be placed in retained engine source archives or application assets.
