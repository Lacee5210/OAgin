# OAgin 0.4.1

## Reliability and import hardening

- Kept the portable profile export/import feature introduced in 0.4.0 and tightened its JSON schema validation.
- Manifest imports now require an actual add-on array and strict types for identifiers, version, load order, flags and size metadata.
- The selected engine must explicitly support each imported/exported mod extension.
- Aligned the manifest's per-add-on size ceiling with the runtime stager: 4 GiB per file; 8 GiB remains the default per-session total.
- Re-linking rejects unsafe leaf filenames and compares the selected file's size with the recorded size when that value is known.
- The app now saves Storage Access Framework file and folder references only when Android grants persistent read access, preventing transient document URIs from being saved as long-term library items.
- Added regression coverage for strict JSON types, invalid or missing mod lists, extension/engine mismatches and size limits.

## Platform

- Minimum Android: 10 (API 29)
- Compile / target SDK: 36
- Java target: 17
- Application ID: `com.oagin.app`
- Version code: 7
- Version name: `0.4.1`

## Validation status

- All application and test Java sources pass a `javac` type-check against minimal local Android/JSON/JUnit API stubs.
- XML resources and manifest parse successfully; the Gradle wrapper shell script passes `sh -n`.
- The real Gradle/JUnit build, Android APK generation and physical-device SAF tests have not been performed in this workspace because Android SDK/Gradle are unavailable and outbound downloads are blocked.
- No native game runtime is bundled yet; OAgin does not launch gameplay in this release.
