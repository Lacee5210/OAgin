# OAgin 0.5.59 — DOOM 3 BFG resource-table compatibility correction

## DOOM 3 BFG Edition

- Fixed a false-positive launch failure when a BFG `.resources` index contains repeated or case-fold-equivalent resource names.
- Matched the pinned RBDoom3BFG reader: resource keys are normalized to lowercase and duplicate index records are accepted by the upstream loader.
- Preserved path-safety protections, including traversal and absolute-path rejection, strict path decoding, symbolic-link rejection, bounded table parsing, payload bounds and table-overlap checks.
- Added metadata-only regression tests for exact duplicate and case-fold-equivalent resource entries.

## Engine build policy

- No native engine was rebuilt for this correction.
- DOOM 3 BFG reuses immutable isolated ARM64 build #130: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-doom3bfg-49367346653
- Quake 4 reuses immutable isolated ARM64 build #120: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-49219816681
- The package-only workflow restores and verifies these artifacts; it does not invoke native engine compilers.

## Validation boundary

- The uploaded 0.5.58-debug log confirms that all 394 files were staged before the Java-side duplicate-path check aborted launch prior to Activity hand-off.
- The fix is covered by source-level regression tests; the push-triggered package workflow must still pass Gradle, DEX, native-inventory, checksum and 16 KB APK verification.
- Successful packaging is not a physical-device gameplay test. GLES context creation, title/menu, audio, touch/keyboard input, pause/resume, campaign launch and save/load still require confirmation on the target ARM64 device.
- The device-smoke-test attestation remains false until those checks are completed.
