# OAgin 0.5.11 — OpenJK validation record

Date: 2026-11-20

## Passed

- Python regression suite: 34 tests passed (full project tests, including OpenJK and Xash3D integration tests).
- Python syntax compilation: `python3 -m compileall -q tools tests` passed.
- OpenJK CMake configure/generate gate passed. It confirmed the six expected targets (`openjk_sp`, `openjo_sp`, `jagame`, `jospgame`, `rdsp-vanilla`, `rdjosp-vanilla`), the output directory and 16 KB linker flags. The SDL2/GL4ES CMake dependencies in that gate were stubs; no native source was compiled or linked.
- Clean-source reproducibility: extracted the supplied `OpenJK-master.zip`, applied `tools/patch_openjk_android.py` twice, and verified that both runs passed and the Android SONAME fallback remained present.
- Native verifier source gate now checks that same SONAME fallback before any native build can be attested.
- Uploaded OpenJK source archive SHA-256 matches the source identity in the runtime provenance manifest.
- All native build, APK and launcher-ready status flags remain false in the checked-in manifest; no test-only result was promoted to a build attestation.

## Blocked / not performed

- `scripts/build_openjk_android.sh` was attempted. It exited with code 2 before dependency bootstrap because no Android SDK is installed and `ANDROID_SDK_ROOT`/`ANDROID_HOME` is unset. A filesystem check found no `android.jar` or NDK `source.properties` under the usual SDK roots.
- No Android NDK cross-compile occurred. No `libopenjk_sp.so`, `libopenjo_sp.so`, game modules, renderer modules or APK were produced.
- No physical-device installation, menu/level rendering, audio, touch/gamepad, save/load or lifecycle test was performed.

## Release status

**Not playable yet.** This update advances the native Android source integration and its reproducible patch/build gates. Jedi Outcast and Jedi Academy remain single-player targets. A real ARM64 build, ELF/16 KB checks, APK verification and tests on an ARM64 Android device are still required before either title can be advertised as working. Commercial game data is not included.
