# OAgin 0.5.1 — GZDoom integration hardening

## Added and improved

- SHA-256 provenance for the six UZDoom/GZDoom engine support resources.
- Runtime resource installer verifies each copied stream against its imported-source digest.
- Engine resource installation uses `.part` files and atomic replacement; an invalid/tampered resource does not overwrite the previous copy.
- Upstream importer clears stale source, resource and native library outputs before importing a different commit.
- Full 40-character Git commit pin supported through `OAGIN_GZDOOM_COMMIT`.
- NDK r27 `APP_SUPPORT_FLEXIBLE_PAGE_SIZES := true` compatibility patch now preserves the original `Application.mk`, is idempotent and is written to the provenance manifest.
- Native verifier fails closed unless all required shared libraries are present, ELF64 little-endian AArch64, all dynamic dependencies resolve, all `PT_LOAD` segments meet 16 KB alignment and `GNU_RELRO` boundaries satisfy Android's 16 KB rules.
- Added APK-level `zipalign -c -P 16 4` verification and required engine payload checks.
- Runtime readiness requires 16 KB ELF verification for all devices because OAgin targets API 36.
- Android 10 smoke-test recorder requires a completed native build and 16 KB validation, and reminds maintainers to rebuild/reinstall after setting the API 29 flag.
- Version code increased to 9; version name is 0.5.1.

## Validation summary

Local source-level tests and harnesses passed for the launch planner, native ELF header inspector, checksum-protected resource installation, upstream import fixture, NDK patch idempotence, commit pin handling and APK verifier command wiring. Project shell scripts pass syntax checks. The project has 48 JUnit test methods, but Gradle/JUnit was not executed in this environment.

## Not a playable binary

This release archive does not contain the third-party GZDoom/UZDoom source checkout, built native libraries or engine support archives. The build environment has no Android SDK/NDK and cannot fetch external dependencies, so no APK or device gameplay test was produced. Run the documented import, NDK build, Gradle build, APK alignment verification and Android 10/current-device tests before considering the GZDoom runtime playable.
