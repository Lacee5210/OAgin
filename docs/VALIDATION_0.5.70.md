# OAgin 0.5.70 — DOOM 3 BFG Core activation and runtime correction

Date: 2026-12-17

## Final status

**OAgin 0.5.70 is published as the stable Latest Final Release.** [Release v0.5.70](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.70)

- APK: [OAgin-v0.5.70-Android-ARM64-debug.apk](https://github.com/Lacee5210/OAgin/releases/download/v0.5.70/OAgin-v0.5.70-Android-ARM64-debug.apk)
- Size: 215,217,744 bytes.
- SHA-256: `3978143074a4789c2a4a5535a21e83fa836f23376fd70b61fa15e46bda7c2538`.
- BFG Core: [oagin-engine-doom3bfg-50082097988](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50082097988).
- Native BFG archive SHA-256: `dd6e1c638f44ba15ede40af0979ae946d7834a4ed23a91c08eb9081a9436693b`.

## Reported symptom

The 0.5.69 details panel detected `DOOM 3/base/_common.resources`, but still reported that the DOOM 3 BFG Engine Core was not installed after the user completed the Core download.

## Application correction

- Invalidate MainActivity's cached runtime status after Core installation returns a successfully activated, SHA-256-verified `InstalledCore`.
- Force a new background inspection.
- Tag scans with a generation and discard results from before Core activation.
- Log install success/failure, cache invalidation, superseded scans and the completed cache generation.
- Preserve the fail-closed launch gate while the refreshed status is pending or unavailable.

## Native BFG correction

The supplied 0.5.69 device log independently shows that BFG initialized and reached GLES shader linking, then failed on `builtin/lighting/ambient_lightgrid_IBL` due to a float/int arithmetic mismatch. The previous Core contained a stale generated embedded render-prog header.

The pinned source-preparation path regenerates `RenderProgs_embedded.h` from the HLSL manifest before native compilation. Legacy Windows-1252 bytes are decoded with a deterministic fallback; the old embedded header is replaced using raw-byte comparison; generated output is UTF-8. Regression tests cover these two encoding boundaries and the C++ escaped newline output.

## Build and verification

- **BFG-only ARM64 build PASS:** [workflow #50082097988](https://github.com/Lacee5210/OAgin/actions/runs/50082097988). Only DOOM 3 BFG was selected for native compilation.
- **Core package PASS:** all three BFG ARM64 ELF libraries passed AArch64/ELF64, dependency-closure, required `.dynsym` export and 16 KB `PT_LOAD` alignment checks.
- **Application and source regression PASS:** [workflow #50086487045](https://github.com/Lacee5210/OAgin/actions/runs/50086487045).
- **Combined APK and manifest verification PASS:** [workflow #50086486993](https://github.com/Lacee5210/OAgin/actions/runs/50086486993). The package workflow restored the previously verified non-BFG artefacts without rebuilding those engines, checked the complete 13-engine native matrix, APK contents, SHA-256 inventories and 16 KB alignment.
- Stable v0.5.70 release is published, not a draft or prerelease.

## Remaining device validation

The physical-device smoke test is still required to prove successful BFG process startup, menu display, GLES rendering, audio and touch/input on the target phone. CI and APK verification alone do not prove gameplay. The BFG device-playability status must remain unconfirmed until a fresh device log demonstrates those steps.

