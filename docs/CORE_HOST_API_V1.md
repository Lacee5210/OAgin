# OAgin Core Host API v1

## Goal

The base OAgin APK contains one stable Android-to-native host. New engines that implement this contract can be published as independent Engine Core Releases. The already-installed APK discovers compatible Core releases from the public repository, downloads and verifies one Core, registers its engine/game metadata, stages the user's game files, and starts the generic Core Host Activity.

For a new ABI v1-compatible engine, the workflow is:

1. Build only that engine's ARM64 Core.
2. Include its native engine libraries, an OAgin plugin entrypoint library and the runtime manifest.
3. Publish the immutable Core Release to `Lacee5210/OAgin`.
4. The existing APK lists the release in CORES. After download and verification, the Core's games appear in the library and can launch through the shared host.

No new Java adapter, Android Activity, Gradle module, EngineRegistry entry or OAgin APK build is required for each subsequent compatible engine.

**Important boundary:** an arbitrary `.so` is not automatically a game engine. A Core must implement this documented native ABI and provide declarative game-data rules. Existing native Cores that do not contain `oaginCorePlugin` remain compatible with their current engine-specific APK adapters, but are not dynamically registered as new launch targets. Existing Activity/JNI integrations can be migrated one engine at a time.

## ABI location and versioning

Header:

`core-host-sdk/include/oagin/core_plugin_api_v1.h`

ABI version:

`OAGIN_CORE_HOST_ABI_V1 = 1`

Required exported symbol:

`oagin_core_query_v1(uint32_t requested_abi)`

The symbol must have C linkage and default ELF visibility. The query function returns a pointer to a static `OAginCorePluginApiV1` table only when the requested ABI is supported.

The ABI uses C-compatible structures and function pointers only. Do not expose C++ classes, STL containers, exceptions, Java objects, compiler-specific smart pointers or C++ name-mangled symbols across the boundary. All structs begin with `abi_version` and/or `struct_size` so later API revisions can append fields without reinterpreting ABI v1 layouts.

## Plugin entrypoint

For engine ID `<engine-id>`, the expected filename is:

`lib<engine-id-with-hyphens-replaced-by-underscores>_oagin_plugin.so`

Examples:

- `doom3bfg` → `libdoom3bfg_oagin_plugin.so`
- `my-new-engine` → `libmy_new_engine_oagin_plugin.so`

The entrypoint library must be part of `nativeLibrariesExpected`, `nativeLibrariesPackaged`, `nativeLibrarySha256`, and the Core archive. It is verified and loaded in the same dependency order as the other Core native libraries.

The APK-owned `liboagin_core_host.so` uses `dlopen(RTLD_NOW | RTLD_LOCAL)` on the verified absolute entrypoint path and resolves `oagin_core_query_v1`. The plugin API table must report ABI v1, a sufficient `struct_size`, the exact expected engine ID, and every mandatory callback. A mismatch fails closed before the game starts.

## Native callback contract

The SDK's `OAginCorePluginApiV1` exposes:

| Callback | Purpose |
|---|---|
| `create(host, launch_json, out_instance)` | Create one game/runtime instance. Return 0 and a non-null opaque handle on success. |
| `surface_created(instance, window)` | Attach the Android `ANativeWindow` supplied by the generic Activity. |
| `surface_changed(instance, window, width, height)` | Update the drawable size after resize/orientation changes. |
| `surface_destroyed(instance)` | Stop rendering against the old surface. |
| `input(instance, event)` | Receive touch, key and generic motion/gamepad events. Return nonzero when the engine handled a key or generic-motion event; return zero to let Android apply its normal fallback behavior. Touch events stay captured by the host for the duration of a touch gesture. |
| `pause(instance)` / `resume(instance)` | Follow the Android Activity lifecycle. |
| `destroy(instance)` | Stop/join engine-owned threads and release the instance. |
| `last_error(instance)` | Return an optional UTF-8 diagnostic string. After a failed `create()`, the host may call this with a null instance to retrieve the creation error. |

The generic Activity owns the Surface lifecycle and its `ANativeWindow` reference. The plugin may use the window while it is valid but must not release the host's reference. Surface callbacks arrive on the Android UI thread; plugins should queue work to their render thread rather than blocking Android callbacks.

The input structure carries pointer IDs and coordinates for touch, Android key/scan/unicode/meta/repeat data, and generic motion axes/button state for controllers. `input()` returns nonzero when a key or generic-motion event was consumed; zero allows Android's normal fallback path (including the Back action) to continue. The host retains active touch gestures so pointer-up/cancel events are not lost. The APK forwards Android events; engine-specific action mapping and any visual touch-control layout remain part of the engine plugin's implementation. A plugin must not assume that every device has a physical keyboard or controller.

## Launch request JSON

The generic adapter creates a bounded JSON document and passes it to `create()`. ABI v1 includes:

- `schemaVersion`: launch document schema, currently 1.
- `hostApiVersion`: 1.
- `engineId`, `gameId`, `coreBuildNumber`.
- `profileName`.
- `gameDirectory`: app-private staged game-data root.
- `primaryDataFile`: optional absolute path to the primary game data file.
- `baseGameDataFile`: optional base-game data path (for mission packs).
- `saveDirectory`: persistent app-private profile save directory.
- `cacheDirectory`: app-private cache directory.
- `enabledMods`: ordered array of absolute paths to staged, user-provided add-ons.
- Optional engine-specific fields may be added without changing the ABI version. The NFS Most Wanted PC plugin requires `networkIdentity`: a 16-character lowercase hexadecimal random identifier generated and persisted by OAgin for this app installation. It is not derived from Android ID, a hardware MAC address or another device identifier.

SAF document URIs, repository credentials and external-storage paths are never passed into native code. OAgin first copies selected files into its own app-private staging directory and validates the manifest's required paths.

## Runtime manifest: `oaginCorePlugin`

The plugin descriptor is added to the engine's existing `oagin-*-runtime.json` file. No separate unverified descriptor download is used: the descriptor is covered by the Core archive SHA-256 and is read from the installed, verified Core.

Required structure:

```json
{
  "oaginCorePlugin": {
    "schemaVersion": 1,
    "displayName": "Example Engine",
    "license": "GPL-3.0",
    "minimumAndroidApi": 29,
    "hostApi": { "minimum": 1, "maximum": 1 },
    "entrypointLibrary": "libexample_oagin_plugin.so",
    "games": [
      {
        "id": "example-game",
        "title": "Example Game",
        "family": "Example Engine",
        "description": "Original game data is required.",
        "libraryDirectory": "Example Game",
        "requiredFiles": ["base/pak0.pak"],
        "stageDirectories": ["base"],
        "stageFiles": [],
        "primaryDataFile": "base/pak0.pak",
        "baseGameDataFile": "",
        "modExtensions": ["pk3", "cfg"]
      }
    ]
  }
}
```

The complete sample, including the surrounding Core native-library inventory, is in [oagin-core-plugin-manifest.example.json](../core-host-sdk/examples/oagin-core-plugin-manifest.example.json).

A legacy Core that does not implement ABI v1 may declare a top-level `gameDataDirectories` array in its runtime manifest. Each entry is a safe path relative to `OAgin/Games`. When this array is absent, OAgin uses known engine-to-folder mappings and finally a readable folder derived from the engine ID.

Rules:

- `schemaVersion` must be 1. `hostApi.minimum` and `hostApi.maximum` must include ABI v1.
- `entrypointLibrary` must match the engine ID naming rule and be in `nativeLibrariesPackaged`.
- `games` must contain 1–64 unique game IDs.
- Every game must declare at least one safe relative `requiredFiles` path and one or more `stageDirectories` or `stageFiles` entries.
- Every required, primary and base-game data path must be covered by the staging allow-list.
- `libraryDirectory` is an optional path relative to `OAgin/Games`; when omitted, OAgin derives a safe folder name from the game title. OAgin creates this folder and every declared `stageDirectories` entry after successful Core activation.
- Paths are relative, forward-slash-only and reject absolute paths, empty segments, `.`, `..`, drive prefixes and control characters.
- Mod extensions are short alphanumeric suffixes; only extensions declared for that game are accepted.
- The APK never accepts manifest paths as arbitrary filesystem targets. It stages only listed directories/files beneath the game-data root.
- Commercial game content is not included in the Core. Users supply their own licensed data.

## Core archive layout

A Core archive contains the plugin entrypoint, engine library dependencies, its existing runtime manifest and optional non-commercial runtime resources. Example:

```text
payload/
  libexample_engine.so
  libexample_oagin_plugin.so
  oagin-example-runtime.json
```

Private/local Core archives can also be installed from a user-selected file with OAgin's `EngineCoreInstaller.installLocalArchive`. This path performs the same manifest, native inventory, per-library SHA-256, ELF64/AArch64, 16 KB load-segment and dependency-order checks, then activates the Core transactionally in app-private storage. It does not create a GitHub Release or upload the archive. Use this route for game-derived or otherwise private native builds whose outputs are not eligible for public redistribution.

The archive is published under the established immutable tag/name format:

- Tag: `oagin-engine-example-<build-number>`
- Archive: `OAgin-ARM64-example-<build-number>.tar.gz`
- Sidecar: same filename plus `.sha256`

OAgin's existing installer verifies SHA-256, archive paths and sizes, ELF64/AArch64 identity, dependency inventory and 16 KB `PT_LOAD` alignment before atomically making the Core active. Plugin metadata validation is an additional pre-activation gate.

## Minimal build integration

Use the SDK header and add the example wrapper to the engine's Android build:

```cmake
add_library(example_oagin_plugin SHARED
    example_oagin_plugin.cpp
)
target_include_directories(example_oagin_plugin PRIVATE
    ${OAGIN_CORE_HOST_SDK}/include
)
target_compile_features(example_oagin_plugin PRIVATE cxx_std_17)
target_compile_options(example_oagin_plugin PRIVATE -fvisibility=hidden)
target_link_options(example_oagin_plugin PRIVATE
    "-Wl,-z,max-page-size=16384"
    "-Wl,-z,common-page-size=16384"
)
```

Copy the resulting library to the Core archive as `libexample_oagin_plugin.so`, add it to the native manifest's exact inventory and calculate its SHA-256 with the other libraries. The [minimal plugin example](../core-host-sdk/examples/minimal_core_plugin.cpp) shows the required C entrypoint and ABI table.

The repository CI builds this example with the Android NDK for `arm64-v8a` and checks its exported `oagin_core_query_v1` symbol plus every ELF `PT_LOAD` alignment. To reproduce locally, use `core-host-sdk/examples/CMakeLists.txt` with the NDK CMake toolchain, `ANDROID_ABI=arm64-v8a` and `ANDROID_PLATFORM=android-29`, then run `scripts/verify_core_host_sdk_example.py` with the NDK `llvm-readelf` and resulting `libexample_oagin_plugin.so`.

## Catalogue metadata for every installed Core

A Core may also provide a top-level **oaginCatalog** object in its verified runtime manifest. This metadata is deliberately independent of **oaginCorePlugin**: it describes game titles, data-file signatures and user-visible game-data directories, but it does not grant native launch permission.

The descriptor uses schema version 1 and a games array. Each game may declare an id, title, family, description, libraryDirectory, dataPatterns, requiredFiles, stageDirectories, stageFiles and modExtensions. The installer validates IDs, text limits, duplicate entries and all relative paths before activating the Core. The manifest is inside the SHA-256-verified Core archive.

For already-installed legacy Cores that do not contain oaginCatalog, OAgin creates a backwards-compatible catalogue entry from the verified runtime manifest. It uses engineId, engineDisplayName, gameDataDirectories and known executable/primary-data path fields. For example, the existing Outlast manifest identifies the Outlast title, Unreal Engine 3 family, the Outlast folder and Binaries/Linux/OLGame.x86_64 data signature. An unknown engine receives a readable name and a default game-data folder.

The folder provisioner merges top-level gameDataDirectories with ABI v1 staging rules and explicit oaginCatalog paths. A top-level directory list no longer suppresses per-game nested directories.

**Catalogue-only is not launch-ready.** A legacy Core without oaginCorePlugin remains visible in the library but still requires an existing APK adapter to launch. OAgin does not load arbitrary native code just because a catalogue entry exists. ABI v1 Cores continue to register both game metadata and the generic launch adapter without a per-engine APK rebuild.

## Discovery and registration in OAgin

1. Opening the CORES tab triggers an automatic, unauthenticated scan of public GitHub Releases.
2. The release appears with the other independently published Core packages.
3. After the user downloads it, the existing transactional installer validates the archive and `oaginCorePlugin` descriptor before activation.
4. The installed-Core scanner finds `active-core.json`, loads the verified runtime manifest and registers the engine adapter in the dynamic registry.
5. The adapter contributes game definitions to the library catalogue; the library is rescanned so newly declared game signatures are visible.
6. On launch, the generic adapter stages the manifest-approved data files and mods, then opens the APK-owned Core Host Activity.
7. The Activity loads the active Core's native libraries, resolves ABI v1, creates the plugin instance and forwards Surface, touch, keyboard, controller and Activity lifecycle events.

A new compatible Core therefore does not need an APK rebuild. Publishing a Core without the plugin descriptor is intentionally not enough to create a new launcher target.

## Security and lifecycle boundaries

- Core archives are native executable code. OAgin installs them only from the configured public OAgin repository and verifies the complete SHA-256/ELF inventory.
- No Java class, DEX, APK, JAR, downloaded Activity or remote code loader is used.
- Plugins run in the dedicated `:oaginCoreHost` process, separate from the launcher UI.
- The host and plugin communicate only through ABI v1 C functions and the bounded launch JSON document.
- The plugin must stop its threads in `destroy()`; the dedicated process is terminated after the host Activity closes, releasing process-loaded native libraries before a later Core version is loaded.
- A Core update never replaces libraries in a process that has already loaded them.
- Game-specific rendering, audio, resource validation, touch-control mapping and gameplay correctness remain the plugin's responsibility and require device testing.

## Compatibility and migration

The generic host is a stable base for newly built engines. Legacy cores remain supported through their current APK adapters. To migrate a legacy engine, build a small adapter plugin that calls into its engine's existing C/C++ API and exposes the ABI v1 callbacks. If the engine can only start through a Java Activity/JNI stack that cannot be represented by its native wrapper, it needs a one-time migration to this SDK; future updates then remain Core-only.
