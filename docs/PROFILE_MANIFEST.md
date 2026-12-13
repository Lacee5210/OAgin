# OAgin portable mod profile manifest

## Purpose

The portable manifest transfers a mod setup between devices without copying copyrighted game assets or leaking device-specific Android Storage Access Framework (SAF) document URIs.

## Format

- Format identifier: `oagin-mod-profile`
- Manifest version: `1`
- Encoding: UTF-8 JSON
- Maximum serialized size: 1,000,000 bytes at file import
- Maximum add-ons: 256

Example:

```json
{
  "format": "oagin-mod-profile",
  "version": 1,
  "sourceReferencesIncluded": false,
  "gameId": "doom2",
  "engineId": "gzdoom",
  "profileName": "Brutal Doom setup",
  "mods": [
    {
      "name": "brutalv22.pk3",
      "extension": "pk3",
      "format": "ZIP package",
      "enabled": true,
      "loadOrder": 0,
      "sizeBytes": 1234567
    }
  ]
}
```

The example size is illustrative. The format deliberately contains no `uri`, absolute path, game asset or mod file content.

## Import validation

OAgin validates:

1. Format identifier and supported manifest version.
2. Explicit `sourceReferencesIncluded: false` marker.
3. The game ID and engine ID, including the catalog's game/engine compatibility mapping.
4. Add-on count, simple filenames, extension agreement and unique load-order indices.
5. Strict JSON types for required identifiers, format version, booleans, load-order indices and size values.
6. Whether each add-on extension is actually declared by the selected engine.
7. Recorded file sizes (`-1` means unknown; otherwise no more than 4 GiB per add-on, matching the runtime staging per-file limit).
8. UTF-8 encoding and a 1 MB file-size ceiling before JSON parsing.

Input fields not in the normalized schema are ignored. In particular, a user-supplied `uri` field is discarded and is never passed to the repository.

## Re-link flow

Imported add-ons are created with empty source URIs and `NOT_CHECKED` validation state. An entry is not launch-ready until the user picks a local file using Android's document picker. OAgin checks the chosen file against the profile engine's allowed extension list and runs the existing bounded header inspection. The linked file's extension and safe leaf filename must match the manifest entry rules. If the manifest records a known size, the selected file's size must also match. Duplicate source URIs are rejected.

This is a configuration backup only. Original IWADs, PAK/PK3/PK4 files, savegames and mod assets remain the user's responsibility.
