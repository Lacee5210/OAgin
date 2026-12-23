# OAgin 0.5.96 validation

- Application version: 0.5.96
- Android versionCode: 104
- Packaging mode: package-only; all previously verified ARM64 Engine Core artifacts are reused.
- Scope: shared Java touch HUD, pure-Java coordinate and motion-routing helpers, global OASYS AlertDialog theme.

## Required automated checks

- Python regression suite.
- `:oagin-touchcontrols:testDebugUnitTest`.
- `:oagin-touchcontrols:assembleRelease`.
- `:app:testDebugUnitTest` and Java/Kotlin compile.
- Full restored ARM64 runtime matrix and SHA-256 provenance verification.
- Core Host SDK ABI v1 example compile/verification.
- APK inventory and 16 KB alignment verification.
- Stable Release APK and SHA-256 sidecar publication.

## Device verification boundary

Automated tests validate the Android-side event-routing and coordinate transforms. They do not prove physical gameplay. On-device retest is still required for: same-finger FIRE drag while aiming, simultaneous FIRE+AIM/look pointers, accurate menu cursor/tap placement on letterboxed SDL engines, dialog appearance, and pause/resume/cancel button release.
