# OAgin 0.4.0

## Highlights

- Added portable mod profile export/import using the Android Storage Access Framework.
- Added a versioned `oagin-mod-profile` JSON manifest format.
- Profile backups preserve game ID, engine choice, profile name, add-on names, enabled state and load order.
- Device-specific SAF document URIs and game/mod assets are never included in portable manifests.
- Imported profiles are created with unlinked add-on entries. Each source file must be selected again and passes the selected engine's file inspection before it is linked.
- Added per-entry `LINK SOURCE FILE` actions for imported profile entries.
- Added strict manifest size, version, game/engine pairing, filename, extension, size and load-order validation.
- Added a hard limit of 256 add-ons per profile.
- Profile creation and engine changes now reject unregistered or incompatible game/engine combinations.
- Added unit tests for manifest round trips, URI exclusion, source-reference rejection, traversal filenames, engine mismatches, duplicate load-order entries and oversized imports.

## Platform

- Minimum Android: 10 (API 29)
- Compile / target SDK: 36
- Java target: 17
- Application ID: `com.oagin.app`
- Version code: 6
- Version name: `0.4.0`

## Known limitations

- No native game engine is bundled in this release; gameplay is not available yet.
- Profile backups do not copy mod files, IWADs, savegames or configuration files. They are portable configuration manifests only.
- After importing a profile on another device, users must relink each mod file manually. The file is inspected again, and its extension must match the manifest entry.
- Android SDK/NDK build and physical-device verification remain outstanding in this workspace.

## 0.4.0 hardening follow-up

- Tightened manifest parsing to require correctly typed identifiers, booleans, integer load-order values and size metadata.
- Required an actual add-on array rather than silently treating missing or mistyped lists as an empty profile.
- Aligned the per-add-on backup size ceiling to the runtime stager's 4 GiB per-file limit (8 GiB remains the per-session limit).
- Re-linking rejects unsafe filenames and checks the recorded byte size when available.
- Added regression tests for wrong JSON types, missing add-on lists and fractional order metadata.
