# OAgin 0.5.40 — Folder-independent Jedi game identification

## Fixed

- Replaced Jedi Outcast / Jedi Academy folder-name heuristics with embedded product-id validation.
- The scanner reads the root-level `productid.txt` entry from the PK3 central directory and validates the original 165-byte retail identity against the byte-exact Jedi Outcast or Jedi Academy signature. An entry name alone is not accepted.
- Jedi Outcast is identified by its original product ID in `assets0.pk3`; Jedi Academy is identified by its original product ID in `assets2.pk3`, with `assets0.pk3` also present in the same data directory.
- Jedi Academy Single Player and Multiplayer are both surfaced from the same verified Academy data set.
- Unknown, modified, conflicting, incomplete or unreadable archives are reported as ambiguous; parent directory names never select a game.
- ZIP central-directory inspection reads only the archive index and the small product-id entry. Seekable SAF documents use positional reads; non-seekable providers use a streaming fallback. No game archive is extracted or copied during detection.
- The OpenJK launch staging step maps sibling asset archives into the engine-required private `base/` directory, even when the user's source folder has a different name.
- Added regression coverage for arbitrary folder names, exact product-id hashes, wrong-archive keys, conflicting/missing identifiers and ZIP-binary entry reads.

## Validation boundary

- The engine independently validates its product ID and game archives again when the user launches the selected title.
- This update preserves the already-verified OpenJK ARM64 runtime and other engine payloads.
- Physical-device SAF import, game launch and rendering tests remain required after installation.
