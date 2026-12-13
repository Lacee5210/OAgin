# OAgin 0.5.8 — OpenJK integration milestone

## Added
- Added the OpenJK engine adapter and dedicated Android runtime module.
- Added separate single-player routing for Jedi Knight II: Jedi Outcast (`jko`, `jk2-sp`) and Jedi Knight: Jedi Academy (`jka`, `jka-sp`).
- Added private profile staging, `fs_basepath` / `fs_homepath` / `fs_game=base` launch arguments, and PK3 central-directory validation.
- Added an isolated, non-exported OpenJK Android Activity contract and a JNI lifecycle API contract.
- Added OpenJK source-readiness, native ELF/dependency/provenance, and APK verification scripts.
- Added integration tests for title routing, manifest isolation, provenance fail-closed behavior, archive validation wiring, and verifier invalidation.

## Important limitation
This milestone integrates the OAgin-side adapter and Android launch contract, **not a playable OpenJK Android port**. The supplied OpenJK source archive is a desktop-oriented source snapshot without Git metadata, Android SDL2 glue, an Android platform system layer, or an Android JNI bootstrap. No verified ARM64 `libopenjk_android.so` or APK can be produced from the supplied materials in this environment. The launcher therefore blocks OpenJK until a pinned full Git checkout, SDL Android source, ported native code, tested lifecycle host, and verified ARM64 libraries are supplied.

Commercial Jedi game assets remain user-supplied and are not included in OAgin. Archive mods remain disabled pending a tested Android `fs_game` bridge.

## Validation
- `python3 -m unittest discover -s tests -v` — 19 tests passed.
- `python3 scripts/inspect_openjk_android_readiness.py ../openjk/OpenJK-master` — correctly reports Android source readiness as BLOCKED.
- `scripts/verify_openjk_native.sh` — correctly rejects the uploaded ZIP because it is not a pinned Git checkout and clears stale native-success markers.
- Android Gradle unit/build tasks could not be run: Gradle distribution download was blocked by unavailable network access, and no Android SDK/NDK is installed in this environment.
