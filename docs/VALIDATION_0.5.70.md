# OAgin 0.5.70 — DOOM 3 BFG Core activation and runtime status correction

Date: 2026-12-17

## Reported symptom

The DOOM 3 BFG game-data signature was detected, while the details dialog still reported that its Engine Core was not installed after the user reported completing the download.

## Source correction

- Invalidate MainActivity's cached engine readiness snapshot only after Core installation returns a successfully activated `InstalledCore`.
- Force a new background status inspection after activation.
- Add a generation guard so a runtime scan started before installation cannot overwrite the post-install status.
- Log Core installation success/failure, cache invalidation, superseded scans and the completed status generation.
- Preserve the existing fail-closed launch gate while the refreshed check is pending or fails.

## Native BFG correction

The earlier device log reached GLES shader creation and then failed linking `builtin/lighting/ambient_lightgrid_IBL` because the previous Core's generated embedded shader header lagged behind its corrected HLSL sources. The pinned source-preparation script regenerates the embedded header before compiling BFG.

The isolated build is BFG-only; all other engine Core run IDs must remain unchanged. First attempt #50077889749 stopped before CMake/native compilation because one legacy HLSL source contains a Windows-1252 byte. The generator now decodes that encoding explicitly and writes UTF-8 output; regression coverage includes a raw 0xB7 byte. Corrected retry #50078997986 is queued. The new successful build run ID and Release digest will be added only after publication.

## Verification status

This validation record is a work-in-progress until all of the following are confirmed:

- Main-branch DOOM 3 BFG-only ARM64 build and immutable Core Release.
- Python source-regression tests, Android JVM tests and Java compilation.
- Package-only assembly of OAgin 0.5.70 using the updated BFG Core and existing non-BFG releases.
- APK/DEX/native manifest/checksum/16 KB alignment validation.
- A later physical-device smoke test. CI success alone does not establish that BFG launches or renders.
