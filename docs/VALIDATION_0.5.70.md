# OAgin 0.5.70 — DOOM 3 BFG Core activation and runtime correction

Date: 2026-12-17

## User report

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

## Build and release gates

- Isolated DOOM 3 BFG ARM64 build only; no other engine may be selected.
- **BFG-only native build: PASS.** [Workflow #50082097988](https://github.com/Lacee5210/OAgin/actions/runs/50082097988), source commit `9f0e1c00d2107c1b39063efaae803591ad89d686`.
- **New immutable Core Release: PASS.** [oagin-engine-doom3bfg-50082097988](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-50082097988). Archive size 34,340,683 bytes; SHA-256 `dd6e1c638f44ba15ede40af0979ae946d7834a4ed23a91c08eb9081a9436693b`.
- All three BFG ARM64 native ELF files passed AArch64/ELF64, dependency-closure, required `.dynsym` export and 16 KB `PT_LOAD` alignment checks.
- No other engine was rebuilt. The package manifest continues to reference the same immutable releases for every non-BFG engine.
- Python regression suite and Android JVM/Java compile for the application cache fix must pass on the final 0.5.70 branch.
- Package-only OAgin 0.5.70 build must use the new BFG Core and existing verified artefacts for every other engine.
- APK/DEX/native manifest/checksum/16 KB verification remains pending until that package workflow completes.
- Physical-device smoke test remains pending to prove BFG menu/rendering, audio and input. CI success alone is not device validation.

