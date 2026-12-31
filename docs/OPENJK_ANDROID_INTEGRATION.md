

> **Jedi Outcast Multiplayer GL4ES hotfix — OpenJK native Core verified and released, 2026-12-31:** the GL4ES resolver/optional-vertex-array fix passed all 672 source regressions and the isolated OpenJK ARM64 native build. All 19 native libraries passed ELF64/AArch64, 16 KB alignment and dependency-closure validation; the JK2MV client and VM exports were verified. Core Release: [oagin-engine-openjk-52977733793](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-52977733793). No other engine was rebuilt. The updated combined APK still needs packaging and Android device acceptance.

> **OAgin 0.5.127 device failure — targeted GL4ES resolver fix in progress, 2026-12-31:** user testing shows the Jedi Outcast MP startup still aborts with `bad getprocaddress`. The string traces to the SP and JK2MV MP renderer's optional `GL_EXT_compiled_vertex_array` pointer check. GL4ES implements the extension and has its own `gl4es_GetProcAddress()`; the old SDL bridge opened a generic system GL library first. The native source now prefers the private OAgin GL4ES library/resolver and fails open to legacy vertex submission if the optional accelerator is unavailable. The isolated next build targets OpenJK only; no other engine is rebuilt. No successful runtime fix or Android retest is claimed yet.

> **OAgin 0.5.127 combined APK — successfully published, 2026-12-31:** [workflow #1415](https://github.com/Lacee5210/OAgin/actions/runs/52964849346) passed all 669 repository tests, Quake 4 host tests, restoration and verification of all existing engine Cores, full 14-runtime manifest/hash matrix checks, Gradle app unit tests, combined ARM64 APK assembly, 16 KB ZIP alignment and engine-specific APK provenance checks. The new APK contains the dedicated JK2MV client, pinned source provenance, menu/compatibility PK3 and all 19 OpenJK/JK2MV native libraries. Published candidate: [OAgin 0.5.127 Jedi Outcast Multiplayer integration](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-52964849346). File `OAgin-v0.5.127-Android-ARM64-debug.apk`, 220,281,923 bytes, SHA-256 `3b8a000b69fbc441aa78ed883691a47755991b602446b9b5f942dc87f0465a90`. The package job reused the previously built #488 Core; no engine was rebuilt. Physical-device launch and multiplayer gameplay/suspend-resume testing remain pending.

> **JK2MV Outcast multiplayer integration — verified native Core, 2026-12-31:** [isolated workflow #488](https://github.com/Lacee5210/OAgin/actions/runs/52837755299) passed all 668 regressions and built the dedicated JK2MV ARM64 client plus its four VM/menu modules. All 19 native libraries passed ELF64/AArch64, 16 KB PT_LOAD alignment and dependency-closure validation; the JK2MV modules passed `vmMain`/`dllEntry` export checks and the SDL client passed its `SDL_main` export check. The independently verifiable Core is published in [Release oagin-engine-openjk-52837755299](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-52837755299). The combined APK step was skipped by this native-only workflow, and physical-device launch/server-browser/multiplayer testing remains pending.
>
> **Package unit-test correction — 2026-12-31:** combined APK job [#52962090344](https://github.com/Lacee5210/OAgin/actions/runs/52962090344) restored and verified all thirteen Core Releases, passed all 669 repository tests, and completed the native runtime matrix/hash checks. Gradle then exposed one obsolete Android unit assertion which still treated `jko-mp` as a separate metadata-only `openjk-jko-mp` adapter. The game catalog correctly routes it through `engineId=openjk`; `OpenJkRuntimeAdapter` owns the dedicated JK2MV client. The test now checks the new route and the fail-closed Core readiness gate. No engine was rebuilt.

>
> **Application APK integration — 2026-12-31:** the screenshot with `0.5.126-debug` still shows the pre-Core app package. The #488 native Core is verified and released, but its per-engine workflow skipped APK assembly. The branch now enables the verified package workflow, points the artifact manifest at OpenJK run `52837755299`, selects `engine=package` and targets app `0.5.127`. Packaging reuses the already published thirteen Core Releases and explicitly disables OpenJK CMake/native compilation; a branch-only non-latest APK candidate is published after all package verifiers pass. Device gameplay remains pending.



> **OAgin 0.5.94 menu pointer routing correction — 2026-12-23:** the Jedi Knight II screenshot showed the action HUD and movement stick over the full-screen menu while menu taps did not activate entries. The source-level cause was in `shared/sdl/sdl_input.cpp`: `IN_Frame()` always restored relative mouse capture in full-screen mode without checking `KEYCATCH_UI`, and the SDL mouse-motion pump discarded pointer movement whenever `mouseActive` was false. The OpenJK Android source patcher now releases relative capture during UI menus, shows the cursor in full-screen UI, hides it again for gameplay and forwards SDL mouse motion while the UI catcher is active. The same patch is applied to checked-in source and re-applied after clean-source preparation. This is an **OpenJK-only native change**; rebuild and verify only the OpenJK ARM64 Core, then reuse every other immutable Core. Physical-device retest is required before marking Jedi menu/gameplay input as confirmed.

> **OAgin 0.5.48 display correction:** the OpenJK SDL host now wraps its complete SDL RelativeLayout (native SurfaceView plus OAgin touch HUD) in `OaginGameViewport`. It centers a 16:9 contain viewport in the landscape Android window and paints unused space black, preventing the Jedi Outcast/Jedi Academy image and controls from being stretched across ultra-wide phone screens. `scripts/bootstrap_openjk_android_dependencies.sh` reapplies this wrapper after every clean SDL Java import. This is Java/UI-only; the verified OpenJK ARM64 libraries are reused without rebuilding.

> **OAgin 0.5.47 HID JNI namespace correction:** the 2026-12-13 device log shows that all three supported OpenJK launch variants stop in HIDDeviceManager.HIDDeviceRegisterCallback() with UnsatisfiedLinkError. The Java SDL package is relocated to com.oagin.openjk.sdl, but the SDL hidapi backend in src/hidapi/android/hid.cpp still generated JNI exports for org.libsdl.app. The bootstrap now runs the idempotent JNI namespace patch against both SDL_android.c and hid.cpp. The OpenJK ARM64 native bundle must be rebuilt once; all other engine artifacts remain untouched. Device gameplay is not yet confirmed.

> **OAgin 0.5.46 OpenJK SDL startup hotfix:** the new user `oagin(1).log` confirms that the library scan, private game-data staging and app-side Activity hand-off succeed for Outcast SP (`jko`), Academy SP (`jka`) and Academy MP (`jka-mp`). The previous app-side logger did not capture events from the isolated `:openjk` Android process, so the exact first native loader error was not visible. Source review found that the SDL host continued with `nativeSetenv()` even after SDL set `mBrokenLibraries=true`. The host now returns before further JNI calls, retains the original SDL loader error and records the OpenJK process lifecycle in the shared `OAgin/Logs/oagin.log` (with the same private fallback used by the app).
>
> No native engine source or `.so` artifact is rebuilt for this Java-side hotfix. Real-device Jedi gameplay remains pending; use [the 0.5.46 validation record](VALIDATION_0.5.46.md) to check the next run.

> **Clean-source SDL diagnostics:** packaging always reimports SDL 2.32.10 from its checksum-pinned archive. The OpenJK-specific error/lifecycle patch is reapplied after that import by `tools/patch_openjk_sdl_diagnostics.py`; it is idempotent and regression-tested against a clean upstream-shaped SDLActivity. This prevents a clean CI build from silently dropping `mBrokenLibrariesError` or the `OPENJK_NATIVE_MAIN_*` diagnostics.
> **OAgin 0.5.43 folder/data correction:** Jedi titles are again detected from the parent folder (Jedi Knight II / Outcast / JK2 or Jedi Academy / JKA), with the primary archive required at base/assets0.pk3. The private per-profile game-incoming/base/ directory is created on first import and reused on later launches. Existing game files are not cleared or recopied. A source tree without the title folder in its visible SAF path is reported as ambiguous; select the complete Jedi title folder.
>
> The Android native engine libraries are unchanged and reused from their previously verified artefacts. 0.5.43 Gradle/JVM tests, the combined ARM64 APK build, all eleven engine artefact audits and 16 KB alignment checks passed in workflow [49108982718](https://github.com/Lacee5210/OAgin/actions/runs/49108982718). The APK is published as [OAgin 0.5.43](https://github.com/Lacee5210/OAgin/releases/tag/v0.5.43). Physical-device launch/gameplay validation remains pending.

> **Historical OAgin 0.5.41 launch-contract state:** Jedi Outcast Multiplayer was catalogue-only at that time. This state is superseded by the 2026-12-30 JK2MV integration note above. Native package verification is still not a physical-device launch attestation.

# OpenJK Android integration status — OAgin 0.5.13

> **Status update for OAgin 0.5.14:** a separate uploaded OpenJK runtime archive is now included and its nine ARM64 shared libraries passed ELF64/AArch64/ET_DYN, 16 KB `PT_LOAD` alignment and complete non-system `DT_NEEDED` closure checks. They are imported prebuilt outputs, not freshly compiled in this workspace. Final APK integration and physical-device smoke tests remain pending. See [`VALIDATION_0.5.14.md`](VALIDATION_0.5.14.md) and [`../BUILD_STATUS.md`](../BUILD_STATUS.md).


The Android Jedi integration now has four distinct launch contracts: **Jedi Outcast SP**, **Jedi Outcast MP (JK2MV)**, **Jedi Academy SP** and **Jedi Academy MP (OpenJK)**. JK2MV MP is a separate pinned client/module stack under the shared SDL2/GL4ES Android host, not an alias for the Jedi Academy MP client. See [OPENJK_ANDROID_NATIVE_PORT.md](OPENJK_ANDROID_NATIVE_PORT.md) for the implementation, build procedure and validation requirements.

## Current status

- OAgin catalog and runtime adapter: integrated for all four Jedi variants.
- Jedi Outcast MP: dedicated JK2MV client and MVSDK game/cgame/UI/menu modules; not routed to the JKA MP engine.
- Jedi Outcast and Jedi Academy SP plus Jedi Academy MP: existing separate OpenJK native targets and launch library lists.
- Android Java host: a non-exported `OpenJkActivity` validation gate starts `OpenJkSdlActivity`, which extends SDL2 `SDLActivity` relocated to the private `com.oagin.openjk.sdl` package to avoid the Xash3D module placeholder collision.
- SDL2 JNI registration: both `SDL_android.c` and `hidapi/android/hid.cpp` are patched to use the relocated `com.oagin.openjk.sdl` namespace; regression tests reject stale `org_libsdl_app` prefixes.
- Native loader: the main engine SONAME and the dynamically loaded game/renderer modules support modern uncompressed-in-APK native library packaging.
- APK DEX verifier: checks the relocated SDL class and both OpenJK Activities.
- Touch control overlay: implemented as an initial input layer; actual control feel and key mapping still require device testing.
- OpenJK CMake/C++ Android source patch: applied and idempotency-checked.
- JK2MV/MVSDK source lock and Android patch: pinned and checked in; Android CMake output directories are normalized to the shared native output, QVM tools are disabled for cross-builds, and SDL2/GLES2/audio/module SONAME integration is patched.
- JK2MV GPL menu/compatibility PK3: generated by the `assetsmv` target, hash-attested, packaged as an Android asset, and staged into the private Outcast profile only after digest verification.
- Per-engine build selection: `openjk` only for this integration; no other engine Core is selected.
- SDL2: bootstrap script pins the release archive checksum.
- GL4ES: dependency lock pre-pins tag `v1.1.6` and commit `c9895df34cd466c23bc60c2bd3db3d87e98fcbe7`; bootstrap rejects any mismatch.
- New combined OpenJK + JK2MV ARM64 native build: **pending isolated `openjk` workflow**.
- New verified Core archive / APK: **not produced by this branch yet**.
- Android device smoke test (including JK2MV server browser and LAN/Internet connection): **not performed**.
- Playable: **NO — the runtime remains fail-closed until all 19 native libraries, the JK2MV PK3 and their provenance pass verification**.

## Source provenance

Reviewed source archive: `OpenJK-master.zip`

SHA-256: `f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295`

The supplied archive has no `.git` metadata; the archive hash is therefore the source identity used by this release. The build scripts preserve this reference and record the additional GL4ES Git revision after bootstrap.

## Automated checks

- `tools/patch_openjk_android.py` rejects an unknown source layout, includes the game/renderer SONAME fallback and is safe to run repeatedly.
- `tools/import_openjk_sdl_java.py` and `tools/patch_openjk_sdl_jni.py` relocate the SDL Java/JNI package as a single checked contract.
- `scripts/inspect_openjk_android_readiness.py` reports whether SDL2, GL4ES, SDK, NDK, CMake and adb are available.
- `scripts/build_openjk_android.sh` performs the Android native build, native ELF verification, APK packaging and APK verification when the required SDK/NDK and network dependencies are present.
- `scripts/verify_openjk_native.sh` invalidates stale success flags before checking output.
- `scripts/verify_openjk_apk.sh` requires the exact game/runtime shared-library inventory and a matching SHA-256 record.

**Historical pre-self-hosted-runner audit (superseded):** the statements in this early setup note describe the initial local environment before the self-hosted Android runner and verified build pipeline were available. They are superseded by native Core workflow [#488](https://github.com/Lacee5210/OAgin/actions/runs/52837755299) and combined APK workflow [#1415](https://github.com/Lacee5210/OAgin/actions/runs/52964849346), both of which succeeded. Physical-device gameplay validation is still pending.
