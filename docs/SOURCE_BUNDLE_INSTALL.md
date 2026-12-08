# OAgin 0.5.27 source bundle — installation

The release is delivered as four ZIP files because the retained third-party engine snapshots are large. Extract **all four ZIP files** into the same parent directory. Each ZIP writes into the same `OAgin-0.5.27/` directory; the three engine-source packs add files under `third_party/sources/` and do not replace the project files.

Required files:

1. `OAgin-0.5.27-source.zip` — complete OAgin project tree and Windows 11 build system.
2. `OAgin-0.5.27-engine-sources-part1.zip`
3. `OAgin-0.5.27-engine-sources-part2.zip`
4. `OAgin-0.5.27-engine-sources-part3.zip`

Example PowerShell extraction (run from the directory containing the four ZIP files):

```powershell
Expand-Archive .\OAgin-0.5.27-source.zip -DestinationPath . -Force
Expand-Archive .\OAgin-0.5.27-engine-sources-part1.zip -DestinationPath . -Force
Expand-Archive .\OAgin-0.5.27-engine-sources-part2.zip -DestinationPath . -Force
Expand-Archive .\OAgin-0.5.27-engine-sources-part3.zip -DestinationPath . -Force
```

After extraction, the archive manifest is at `OAgin-0.5.27\third_party\SOURCE_ARCHIVE_MANIFEST.json`. Run the archive audit from the project root:

```powershell
py -3 .\tools\audit_android_arm64_readiness.py --root .
```

The report should show 17/17 retained source archives verified. Then follow `WINDOWS11_ANDROID_ARM64_BUILD.md`.

Do not extract the three engine-source packs into separate project directories. The main source ZIP is not complete for the archive audit or native build until all three source packs have been extracted alongside it.
