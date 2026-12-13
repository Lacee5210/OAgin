# OAgin 0.5.39 — Jedi game-data detection and SAF folder access

## Fixed

- Preserved the selected Android Storage Access Framework (SAF) tree's display name in scanned relative paths. Selecting the Jedi Academy or Jedi Knight II folder itself no longer discards the title name needed to distinguish their shared assets0.pk3 filename.
- Manual selection of assets0.pk3 is now reported as AMBIGUOUS when the title context or base/ path is unavailable, rather than incorrectly showing NOT IMPORTED.
- Library scan errors are no longer silently discarded. The library status card now reports lost folder access, the scan's file/folder counts and whether the selected folder contained any files.
- Added regression coverage for selected Jedi title roots, manual assets0.pk3 picks and SAF root-path preservation.
- The package workflow continues to the GitHub Release upload even when the optional Actions artifact archive hits its storage quota.

## Validation boundary

- OpenJK runtime binaries remain the already-verified ARM64 engine set; this update changes Java-side discovery, diagnostics and app packaging.
- The app still validates the full PK3 archive and private staging tree before launching.
- Physical-device scan and launch testing remains necessary to confirm the user's selected SAF provider and game directory layout.
