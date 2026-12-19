# FTEQW Core provenance inventory correction

Date: 2026-12-19

## Device evidence

The target-device `oagin.log` records two failed FTEQW Core installation attempts:

```text
ENGINE_CORE_INSTALL_FAILED engineId=fteqw
Core manifest has no verified native-library inventory.
```

The installer emits this error when `nativeLibrariesPackaged` is absent/empty or `nativeLibrarySha256` is absent. It intentionally does not activate a native Core without a per-library digest.

## Root cause

The FTEQW build verification script `scripts/verify_fteqw_runtime.sh` checked the `libftedroid.so` ELF header, AArch64 machine type, 16 KB `PT_LOAD` alignment, dynamic dependencies, source archive hash and support-asset hashes. It then wrote `nativeBuildCompleted`, `nativeBuildAbi`, `native16kAligned` and `nativeLibrariesPackaged`.

It did **not** write `nativeLibrarySha256`. The isolated build therefore produced a valid ARM64 library and a provenance manifest that was incomplete for the Core Store installer. The failure is a metadata/attestation omission, not evidence that the FTEQW binary itself failed to compile.

## Correction

- The normal FTEQW verifier now writes `nativeLibrarySha256.libftedroid.so` from the exact verified library bytes.
- Failed verification clears both the packaged-library list and its hash map.
- `scripts/repair_fteqw_core_manifest.py` restores the original successful FTEQW Core build, independently rechecks ELF64/AArch64, 16 KB alignment, allowed dependencies, the pinned source archive and all support assets, and writes the missing digest.
- The repair packager emits a strict USTAR archive containing only the FTEQW native library and runtime manifest. It verifies the final member list and rejects PAX metadata and unsafe paths.
- `.github/workflows/repair-fteqw-core.yml` replaces the assets under the existing tag `oagin-engine-fteqw-49090407738`. It restores build #49090407738 and does not invoke CMake, the NDK compiler or any engine build script.
- Regression checks are in `tests/test_fteqw_core_provenance.py`.

## Validation boundary

The source changes and no-rebuild repair workflow are committed. Updating this fix record on main triggers the repair workflow with the existing build #49090407738; the workflow must complete successfully before the Core package can be considered repaired. After the corrected archive is published, install FTEQW again from the CORES tab. A successful installation confirms the metadata gate; it does not by itself prove Quake 1 or Quake Enhanced starts or plays correctly.

