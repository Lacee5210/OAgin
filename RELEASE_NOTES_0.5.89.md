# OAgin 0.5.89 — Quake 4 Core installation fix

- Fixes the APK-owned ELF64 dependency reader used during Engine Core installation. It now validates every `DT_NEEDED` name offset against the library's actual `DT_STRSZ` and the complete file-backed `PT_LOAD` range instead of imposing an arbitrary 1 MiB string-offset ceiling.
- Preserves strict rejection of offsets outside the dynamic string table, missing `DT_NULL`, truncated dynamic tables, unterminated/overlong dependency names, non-ELF64/AArch64 binaries, unsafe Core archives, bad SHA-256 values and failed 16 KB alignment checks.
- Adds JVM regression fixtures for a valid dependency name after the 1 MiB boundary, an offset at the end of `DT_STRSZ`, and a dependency name without a NUL terminator inside the string table. Adds a Python source-contract regression.
- Reuses the existing Quake 4 ARM64 Core and all other independently verified engine artifacts. No native engine is rebuilt.
- App versionCode: 97. App versionName: 0.5.89.
- The package-only workflow must pass Python/JVM tests, the complete ARM64 runtime matrix, APK native-library/provenance checks and 16 KB ZIP alignment before the APK is considered releasable.
- Physical-device acceptance remains pending until the 0.5.89 APK successfully installs the Quake 4 Core from CORES and activates the installed Core.

Technical root-cause and test details: [Quake 4 Core installation validation](docs/VALIDATION_QUAKE4_CORE_INSTALL.md).
