# Shadows of the Empire — Android port workstream

This directory contains the independent Android port workstream for the PC 1.1 release of *Star Wars: Shadows of the Empire*. It is deliberately separate from every existing OAgin Engine Core.

## Current milestone: PE32/DATA reader foundation

The first component is a portable C++17 reader for the original `DATA00.DLL` through `DATA31.DLL` containers. It reads a caller-provided byte buffer as inert data and validates:

- the DOS `MZ` header, PE signature and PE32 optional-header magic;
- I386 machine identity (PE32+ and other machine types are rejected);
- bounded section/header ranges and safe RVA-to-file mapping;
- the named PE export tables, including ordinals and forwarder detection;
- the two known DATA loader exports, `GetTheDataStub` and `GetLevelStub`, as non-forwarded exports in executable sections.

The reader does **not** call `LoadLibrary`, `dlopen`, Wine or an emulator. It does not execute or map any Windows x86 instruction. The game DLLs remain user-provided data files; the reader only inspects their PE metadata.

The Ghidra workstream has accepted a separate hash-addressed project for `Shadows.exe` and one project for each of the 32 DATA modules. The main executable contains 1,125 recorded functions. Each DATA module exposes the two loader exports and has 77 recorded function entries in its isolated project. Bounded Ghidra reports also establish repeatable parent/nested data categories and component counts. Those aggregate observations do not reveal enough verified field semantics or offsets to write a gameplay/resource decoder, so this milestone intentionally does not invent a DATA record layout. A private, read-only follow-up examined five modules with one unresolved parent/nested candidate each. Their values match preferred-base-relative section ranges in 17–31 other DATA images and in `Shadows.exe`; this is ambiguous and does not establish a destination module. The next step is loader/data-flow analysis, not a guessed pointer field.

## Build and tests

Run from the OAgin repository root on the configured Linux self-hosted runner:

```bash
bash scripts/build_shadows_data_reader_arm64.sh
```

The script first builds/runs synthetic host-side PE32 regression fixtures, then cross-compiles only `oagin_shadows_data_reader` for `arm64-v8a` with Android NDK `28.2.13676358` / API 29. The build directory is isolated at `.cache/shadows-data-reader/`; incremental results are retained. The script refuses to run below an 8 GiB free-space threshold and never deletes unrelated caches.

The host build also produces `oagin_shadows_data_probe`, a bounded command-line verifier that reads one selected DATA module in place. In addition to PE32/I386 and export validation, it scans readable, non-executable sections for absolute and image-base-relative pointer candidates. The scan is capped at 16 MiB and 65,536 candidates per module, and it reports only aggregate counts, never RVAs or file contents. The input file is capped at 512 MiB and is never modified. The probe is not part of the Android target. The probe's PE32/I386 and required-export checks have passed against all 32 private DATA modules; the new pointer census is a diagnostic candidate scan, not proof that every candidate is a semantic field. The private scan covered 27,175,424 bytes across DATA00-DATA31 and found 307,841 candidates (176,796 absolute, 131,045 image-base-relative); no per-module scan was truncated. This section-wide count is deliberately not treated as a count of actual game fields.

The Android output is a static parser archive, not an installable Core. No APK, Core Release, Java adapter, game renderer, audio backend, input layer, save system or playable game loop is claimed at this stage.

## Next milestones

1. Correlate the private Ghidra structure metadata with the private DATA module inventory and export/import contracts; retain all exact addresses, field offsets, values, names and game-derived code in the private analysis cache.
2. Define clean-room parser structures only after each field/record rule is corroborated by bounded fixtures and independent checks.
3. Implement and test the user-data/resource container path, then the platform-neutral game/runtime layer.
4. Add an OAgin Core Host ABI v1 plugin only after a genuine native ARM64 runtime exists; package and build it as a new independent Core without rebuilding other engines.

Commercial game data, raw Ghidra databases and proprietary decompilation output must never be committed to this source tree or included in a Core archive.
