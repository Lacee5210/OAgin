# OAgin 0.5.26 — companion engine-source archives

The complete 0.5.26 handoff is split into three ZIP files so each download remains manageable:

1. `OAgin-0.5.26-source.zip` — OAgin application, adapters, runtime modules, builder, tests, documentation and the original pinned source dependencies.
2. `OAgin-0.5.26-engine-sources-part1.zip` — OpenJK, Xash3D, GZDoom and UZDoom uploaded source snapshots.
3. `OAgin-0.5.26-engine-sources-part2.zip` — iortcw, OpenArena Engine, The Dark Mod and OpenQ4 Android dependency sources.

Extract the main source archive first. Then, from inside the resulting `OAgin-0.5.26` directory, overlay both engine-source parts:

```bash
unzip OAgin-0.5.26-source.zip
cd OAgin-0.5.26
unzip ../OAgin-0.5.26-engine-sources-part1.zip
unzip ../OAgin-0.5.26-engine-sources-part2.zip
```

Both companion archives contain paths beginning with `third_party/sources/`, so extraction overlays the exact locations expected by `third_party/SOURCE_ARCHIVE_MANIFEST.json` and `tools/audit_android_arm64_readiness.py`.

Then run:

```bash
python3 tools/audit_android_arm64_readiness.py --root .
```

The Wolfenstein 3D source ZIP is intentionally absent because the uploaded source license is restrictive. The raw Serious Sam ZIP is intentionally absent because it contains commercial game data and a private signing key; the OAgin source tree retains only the curated engine source subset.
