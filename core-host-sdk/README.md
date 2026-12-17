# OAgin Core Host SDK — ABI v1

The SDK defines the stable native connection between the OAgin APK and future Engine Cores.

- Header: [include/oagin/core_plugin_api_v1.h](include/oagin/core_plugin_api_v1.h)
- Full contract: [docs/CORE_HOST_API_V1.md](../docs/CORE_HOST_API_V1.md)
- Minimal C++ entry-point example: [examples/minimal_core_plugin.cpp](examples/minimal_core_plugin.cpp)
- Manifest example: [examples/oagin-core-plugin-manifest.example.json](examples/oagin-core-plugin-manifest.example.json)

## Requirements for a Core-only engine

1. Build for `arm64-v8a`, Android API 29+, with 16 KB ELF PT_LOAD alignment.
2. Package an engine-specific entrypoint named `lib<engine_id_with_underscores>_oagin_plugin.so`.
3. Export `oagin_core_query_v1(uint32_t)` with C linkage and default visibility.
4. Return a complete ABI v1 function table; never depend on an Activity or Java/Dex classes shipped in the Core.
5. Include an `oaginCorePlugin` object in the engine's existing `oagin-*-runtime.json` manifest.
6. Describe every supported game, required data file, staging directory and accepted mod extension.
7. Keep commercial game data out of the Core archive.

The base OAgin APK contains the generic Activity, input/surface/lifecycle bridge and native ABI loader. Once this host ABI is installed in OAgin, a new compatible engine is published as one Core Release and is discovered by the existing Core Store. No Gradle module, Java Activity, EngineRegistry entry or APK rebuild is required for that new engine.

A Core that has only native libraries and lacks the plugin contract remains installable for legacy adapters, but it is not automatically exposed as a new launchable engine.
