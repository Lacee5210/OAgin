# OAgin 0.5.18 validation report

## Automated tests

- Command: `python -m unittest discover -s tests -v`
- Result: **76 tests passed**.
- The combined APK verifier fixture now covers all six registered runtime manifests and hash-inventoried libraries/assets.
- Matrix tests verify the strict 1/6 current native state, six ARM64 module declarations, unique SDL SONAMEs/loader tokens/Java packages, fail-closed `--require-all`, uHexen2 source preparation, runtime inventory and API/16 KB build requirements.

## uHexen2 source and host build

- Original engine archive SHA-256 matched the pinned manifest: `4fd8f9e632d69df6cd39d7777d4122af7ceec61f2d309b6bad8c2bb8bda2cb71`.
- SDL source SHA-256 matched: `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165`.
- Source-preparation script succeeded on the prepared source and on a fresh extraction; a second run is idempotent.
- A standalone JDK smoke test compiled `EngineLaunchRequest`, `UHexen2LaunchPlan` and `UHexen2RuntimeInstaller`; it validated base-game and Portal launch plans, private PAK copies, and rejection of archive path traversal and invalid directory bounds.
- Host/Linux Release build linked a shared `libuhexen2.so` client.
- `file` / `readelf` reported ELF64, x86-64, `ET_DYN`, SONAME `libuhexen2.so` and host SDL (`libSDL2-2.0.so.0`) dependency.
- `nm -D` confirmed `SDL_main` is exported. This is host architecture only and cannot be substituted for Android ARM64.
- uHexen2 touch buttons were cross-checked against `gamecode/res/h2/default.cfg`.

## App and packaging integration

- `:uhexen2-runtime` is included in Gradle settings and in the app dependencies.
- Engine registry and catalog route Hexen II to uHexen2 (and FTEQW as an alternative) and Portal of Praevus to uHexen2.
- The launcher requires both base Hexen II PAKs, plus Portal of Praevus PAK3 for the expansion.
- SDL package duplication was removed; the module contains only `com.oagin.uhexen2.sdl` classes.
- The runtime manifest remains fail-closed: `nativeBuildCompleted=false`, `native16kAligned=false`, `androidApi29Verified=false`, `androidDeviceSmokeTested=false`; `nativeLibrariesPackaged=[]`.
- All vendor `.o`, `.so` and `.d` host build artifacts were removed from the source tree; the 73 upstream static `.a` archives were restored and retained.

## Runtime matrix

The matrix script reports **1/6** (OpenJK only). The five other engines, including uHexen2, are pending Android-native build verification. The SDL alias / Java package uniqueness check passes and no declared library basename collisions are detected.

## Not performed / blockers

- Android SDK and NDK are not installed or configured (`ANDROID_HOME`, `ANDROID_SDK_ROOT`, `ANDROID_NDK_HOME` are empty).
- No `adb` or connected Android device is available.
- Therefore no AArch64 Android `.so` files, merged APK, Gradle Android build, device Activity startup, graphics, audio, touch interaction or actual game boot were tested.
- The upstream uHexen2 SDL2 patch remains experimental and must be validated against an Android device before the runtime may be unblocked.

**Conclusion:** the new engine is integrated at source, adapter, data-staging and host-link levels. It is not a completed Android ARM64 runtime and is not declared playable.
