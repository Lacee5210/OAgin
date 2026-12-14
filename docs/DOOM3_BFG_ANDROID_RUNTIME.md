# DOOM 3 BFG Edition Android runtime — OAgin integration design

## Status

This branch continues a separate Android ARM64 port for **DOOM 3 BFG Edition** while preserving the working Quake 4 integration from `integrate/quake4-openq4-0.15.0`. It is still an engineering plan and source/data-format groundwork, not a completed native port. There is currently no `:doom3bfg-runtime` module, no OAgin BFG ARM64 shared library, no verified BFG native manifest and no BFG APK/device result.

The published stable OAgin 0.5.48 release remains unchanged; the 0.5.50 Quake 4 APK is a test-candidate release. BFG must be implemented as an independent engine and must not rebuild or replace Quake 4, dhewm3 or any other verified engine artefact. The `.resources` parser and tests are included on this combined development branch, but the BFG profile remains fail-closed.

## Why this is a separate engine

The existing `:dhewm3-runtime` targets the original DOOM 3 1.3.1 data format and Resurrection of Evil. It is not a BFG Edition runtime. DOOM 3 BFG uses different package and game-data formats, so routing BFG files to `dhewm3` is not a valid compatibility strategy.

OAgin must keep these profiles distinct:

| OAgin profile | Engine | Game data |
|---|---|---|
| DOOM 3 | `dhewm3` | Original DOOM 3 `base/*.pk4` |
| DOOM 3: Resurrection of Evil | `dhewm3` | Original DOOM 3 base plus `d3xp/*.pk4` |
| DOOM 3 BFG Edition | `doom3bfg` | BFG Edition `base/*.resources` and other BFG-owned files |

The BFG profile must not reuse the original DOOM 3 nine-PK4 validation rule, config file or `dhewm3` launch Activity.

## Source feasibility and reviewed upstream

The reviewed Android reference is:

- Repository: `glKarin/com.n0n3m4.diii4a`
- Reviewed commit: `413a7b318078286ce5c4f2c4c1923491586999c1`
- Android BFG source tree: `Q3E/src/main/jni/doom3bfg/`
- Generic Android native loader: `Q3E/src/main/jni/q3e/`
- Native Android platform files: `Q3E/src/main/jni/doom3bfg/neo/sys/android/`
- BFG engine line: RBDoom3BFG 1.4.0, OpenGL/GLES path

The source contains an Android implementation rather than only desktop CMake files:

- `neo/sys/android/android_main.cpp` supplies the native engine entry point and frame loop.
- `neo/sys/android/android_glimp.cpp` binds the renderer to the Android native window and requests an OpenGL ES 3.0/3.1/3.2 context.
- `neo/sys/android/android_events.cpp` receives Android-side key and pointer events through the Q3E event bridge.
- `neo/sys/android/sys_android.inc` connects Android window, input, engine state and lifecycle callbacks.
- The BFG CMake target is a shared Android library named `RBDoom3BFG` before OAgin-specific packaging isolation.
- The generic Q3E loader source exposes the host JNI entry points, loads the selected engine with `dlopen`, resolves `GetIDTechAPI`, and forwards surface, lifecycle and input events.

This makes the Android fork a technically useful base. It does **not** prove that this source revision builds cleanly in OAgin's current toolchain or that its launch bridge can be reused without adapting JNI names and Activity lifecycle.

The reference project's general Android workflows currently disable the BFG build option in their multi-engine build arguments. OAgin must therefore perform and verify its own dedicated BFG-only ARM64 build; a passing upstream workflow or the existence of Android source files is not accepted as proof.

## Proposed OAgin integration

Create an isolated Gradle library module:

- Module: `:doom3bfg-runtime`
- Java namespace: `com.oagin.doom3bfg.runtime`
- Activity: `com.oagin.doom3bfg.Doom3BfgActivity`
- Android process: `:doom3bfg`
- ABI: `arm64-v8a`
- First renderer target: OpenGL ES 3.0
- First gameplay target: offline single-player only

The Activity remains OAgin-owned. It must not import or launch the upstream idTech4A++ launcher application. Reuse only the audited BFG engine/platform source and the minimum native host bridge needed to provide:

1. an Android `Surface` / `ANativeWindow` lifecycle;
2. engine initialization and controlled shutdown;
3. touch, keyboard and gamepad event delivery;
4. pause/resume and screen recreation;
5. log forwarding into OAgin's per-game log directory.

The Q3E native loader is a reference implementation for the engine interface, not a complete OAgin integration. Its Java package, callback class, JNI method names and native symbol references must be relocated together. OAgin must use a unique BFG loader basename and package namespace; do not copy the default `com.n0n3m4.q3e` class tree unmodified into the APK.

### Q3E callback contract that must be adapted

The inspected `q3e.c` does not only call a single start function. During callback-object registration it resolves methods by name and JNI signature, including:

- audio: `init(int)`, `writeAudio(ByteBuffer,int,int)`, `writeAudio_array(byte[],int,int)`;
- runtime state/input: `setState(int)`, `PullEvent(int)`, `GrabMouse(boolean)`, `SetupSmoothJoystick(boolean)`, `ShowCursor(boolean)`;
- Android services: `CopyToClipboard(String)`, `GetClipboardText()`, `ShowToast(String)`, `OpenVKB()`, `CloseVKB()`, `OpenURL(String)`, `OpenDialog(String,String,String[])`, `Finish()`, `Backtrace(int,int,int,int,String[])`, `CopyDLLToCache(String,String)`.

The Java `Q3EJNI` class separately exposes native initialization, surface, key/analog/mouse/text events, pause/resume, shutdown and thread-control methods, and currently loads `q3eloader`. Any reduced OAgin host must either implement the complete callback contract or patch the native bridge so that unused callbacks are not looked up or invoked. Missing a looked-up method can fail JNI initialization before the game reaches its menu.

Prefer an OAgin-owned callback interface and a uniquely named native loader (for example, an OAgin-specific BFG loader DSO) over importing the full idTech4A++ launcher/UI. Add a regression test that compares every native `GetMethodID` lookup with the Java callback declaration and checks that no old `com.n0n3m4.q3e` JNI symbol or DEX class remains in the final APK.

Keep the BFG native engine in its own process. This reduces process-global renderer/audio state conflicts with the original DOOM 3, Quake 4 and other engines. Android still packages all same-ABI shared libraries into one APK namespace, so every final `DT_SONAME` and `DT_NEEDED` edge must be checked for collisions.

## CMake and native build strategy

Build only the BFG engine. The reviewed upstream CMake project has a `GAME_DOOM3BFG` option and an Android-specific shared-library path. However, the top-level BFG CMake file adds both the OpenGL and Vulkan subdirectories by default, while the top-level idTech4A++ Android CMake file exposes many other game options that default to ON.

The OAgin builder must:

- use a pinned, immutable source commit;
- fetch only the BFG engine, Q3E bridge and the dependency directories required by their CMake files;
- verify source files and submodule state before configuring;
- pass explicit options that disable every unrelated game target;
- patch or wrap the BFG CMake entry so the first build generates only the OpenGL/GLES backend, not a second Vulkan target;
- use Android NDK Clang for `arm64-v8a`;
- initially evaluate NDK `28.2.13676358` to align with OAgin's existing dhewm3 toolchain, then pin the version only after a real configure/compile succeeds;
- disable tools, editors, dedicated-server targets, unused media backends and unrelated game families;
- preserve upstream notices and the complete dependency license inventory.

Do not reuse dhewm3's `build_dhewm3_android_arm64.sh`, its CMake source tree or its native outputs. The BFG build gets its own script, build directory, Android module, verifier, provenance manifest and Actions selector.

### Native packaging and collision rules

The upstream BFG source creates a library target named `RBDoom3BFG`; the Q3E bridge creates `q3eloader`. These are source-level target names, not an approved final OAgin package inventory. The OAgin builder must determine the complete final shared-library set from the built outputs and `DT_NEEDED` edges, then assign private names where needed.

Do not hard-code an incomplete two-library inventory. Any OpenAL, SDL, C++ runtime, FFmpeg or additional helper DSO used by the selected configuration must be either statically linked, packaged with a unique collision-free SONAME, or deliberately satisfied by a verified shared runtime with identical provenance. No desktop `libGL.so` dependency is allowed; the initial target uses Android `libGLESv3.so` and `libEGL.so`.

## Game-data detection and staging

The user's supplied DOOM 3 `base/` directory screenshot shows BFG-style resource containers such as `_common.resources`, `_ordered.resources`, `_sound_pc.resources` and `_sound_pc_en.resources`, together with associated CRC files and the expected `maps/`, `sound/`, `strings/`, `video/` and `wads/` folders. This is consistent with the BFG resource format and is a useful candidate-detection signal. It is not proof that the visible directory is complete: the exact mandatory retail file set must still be confirmed against the pinned engine startup path and a full user-owned installation.
The upstream BFG game directory is `doom3bfg/base/`. The RBDoom3BFG Android source's default base path and the Android reference launcher's standalone directory both identify the BFG game as a separate `doom3bfg` installation.

OAgin should discover the `base` directory by content, not by requiring the parent directory to be named `doom3bfg`. It must not treat original DOOM 3 `.pk4` files as BFG data. BFG uses its own `.resources` package format and additional engine-specific files.

The pinned engine parser has now been inspected. In `neo/framework/File_Resource.h`, BFG declares `RESOURCE_FILE_MAGIC = 0xD000000D`. `idResourceContainer::Init` reads a big-endian 32-bit magic value, big-endian table offset and table length, then a big-endian resource count. Each resource record is serialized as a little-endian 32-bit string length, the raw path bytes, and big-endian 32-bit data offset and length. This follows `idFile::ReadString` (`ReadInt` uses `LittleLong`) and `idResourceCacheEntry::Read` (`ReadBig` for offset/length). The C++ record stores the path in `idStrStatic<256>`. This is a BFG-specific container format; it is not ZIP, PK4 or the original DOOM 3 package format.

OAgin's eventual scanner can validate the fixed header and directory table without extracting content: check file length before reads, verify the magic, bound table offset/length and every resource offset/length, cap the resource count and path length, reject invalid/duplicate/case-colliding paths, and normalize/restrict paths before staging. Parser tests must use generated metadata-only fixtures and compare the layout with the pinned C++ reader.

A first read-only developer validator is now present at `tools/doom3bfg_resources.py`. It performs bounded file/table reads and checks the BFG header, count, string records, payload ranges and path safety; it does not extract resource data and does not decide whether a directory contains the complete retail game. The synthetic test suite is `tests/test_doom3bfg_resources.py` (13 cases). This tool is a format-validation foundation only; it is not yet connected to `GameCatalog`, the runtime installer or an Android Activity.

The upstream `base/extract_resources.cfg` references `_common.resources`, `_ordered.resources`, `_sound_pc.resources` and `_sound_pc_en.resources`. This is useful source evidence for candidate archive names, but that developer extraction script alone does not prove that the four files form the complete mandatory retail set. Confirm the mandatory list against the BFG filesystem startup path and a legitimately owned BFG installation before enabling game detection.

The pinned `FileSystem.cpp` startup path calls `SetupGameDirectories(BASE_GAMEDIR)`. The directory loader enumerates `.resources` containers in the game-directory root and in `maps/`; when resource containers are present, that code path deliberately ignores legacy `.pak` files for the same directory. The Android importer must therefore preserve the complete BFG `base/` tree, including nested map resource files, instead of staging a short hard-coded list of root archives. This source behavior confirms the directory layout, but not the complete mandatory retail file list.

The exact required BFG retail archive set and valid format signatures still need to be established from the pinned BFG virtual-filesystem/parser code and a test fixture made only from redistributable metadata. Until then, detection must remain a candidate result, not a launch-ready profile. The final scanner should:

- require a BFG-specific mandatory package set, including the verified core resource archive(s);
- validate the BFG resource archive header/index bounds using BFG-specific rules, not ZIP/PK4 parsing copied from dhewm3;
- reject path traversal, duplicate/case-colliding entries, symlinks, oversized files and partial package sets;
- preserve the complete required `base/` tree and optional BFG patch/language archives;
- copy data to an app-private profile directory such as `files/oagin/runtime-staging/doom3bfg/<profileId>/base/`;
- keep saves, config, cache and logs in separate app-private writable directories;
- reject unsupported external mods in the first version.

Commercial BFG game files are supplied by the user from a game installation they are entitled to use. No `.resources` archives, campaigns, textures, sounds, videos, executable assets or other retail content are bundled in the OAgin APK.

## Licensing and redistributable content

The reviewed BFG source tree contains both `LICENSE.md` and `LICENSE_EXCEPTIONS.md`. The source header refers to GPLv3 and additional id Software terms; the exception file documents third-party code with separate license conditions. A release must retain the full upstream and third-party notices and must not describe every source file as GPLv3 without checking the exception list.

Before importing the source into OAgin, inventory every vendored dependency and its license. Bundle only source or support assets that are demonstrably redistributable. Do not copy the commercial BFG `base/` game data into the source archive, native artifact or APK.

## Independent build and release policy

The dedicated workflow must expose a single `doom3bfg` engine choice and invoke only:

```bash
bash scripts/build_one_android_arm64.sh doom3bfg
```

The implementation should create:

- `scripts/build_doom3bfg_android_arm64.sh`
- `scripts/verify_doom3bfg_native.py`
- `scripts/write_doom3bfg_provenance.py`
- `:doom3bfg-runtime`
- `app/src/main/java/com/oagin/app/engine/doom3bfg/`
- a BFG-only runtime manifest with source commit, toolchain, native inventory, JNI/Java source hashes, license/source hashes, ELF and 16 KB results.

Publish the BFG native engine as its own immutable Release asset. A failed BFG build must not rebuild or overwrite the already verified dhewm3 or any other engine artifact. APK packaging should restore the separately verified BFG artefact and all existing engine artefacts, then run the complete matrix and APK checks.

## Required tests before launch is enabled

1. Source audit confirms the exact BFG version, source commit, license inventory and no unexpected submodules.
2. CMake configuration proves only the BFG OpenGL/GLES target is enabled.
3. NDK build creates the exact verified ARM64 shared-library set.
4. JNI relocation tests show no stale Q3E Java package or native callback names remain.
5. Native verifier confirms ELF64, little-endian AArch64, ET_DYN, SONAME uniqueness, complete dependency closure and 16 KB PT_LOAD alignment.
6. BFG data tests cover the valid owned-game directory, missing archives, truncated/corrupt resource indexes, path traversal, duplicate entries and symlink escapes.
7. App tests prove original DOOM 3 and BFG are detected as different profiles and route to different runtime adapters.
8. APK tests verify the BFG Java Activity, process, DEX package, native inventory, notices and absence of commercial game content.
9. On an ARM64 Android device: Activity startup, GLES3 renderer, sound, touch input, keyboard, pause/resume, base-game menu, campaign load, save/load and sustained play are recorded.
10. No multiplayer, online service or external-mod support is enabled until separately implemented and tested.

Until all mandatory CI and device gates pass, OAgin must not display BFG as launch-ready.
