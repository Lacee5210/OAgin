# OAgin 0.5.128

## Jedi Knight II: Jedi Outcast Multiplayer startup fix

- Fix Android GL procedure resolution so the renderer uses the app-private GL4ES library before any process-global `libGL.so`.
- Resolve legacy OpenGL extension entry points through GL4ES's `gl4es_GetProcAddress()` API first, then use direct symbol and SDL fallbacks.
- Treat `GL_EXT_compiled_vertex_array` as an optional optimization on Android. If either entry point is not returned, disable both pointers and continue with the renderer's legacy vertex submission path rather than aborting with `bad getprocaddress`.
- Apply the same correction to Jedi Outcast SP and the dedicated JK2MV multiplayer renderer.
- Rebuild only the OpenJK native Engine Core; preserve every other successful engine Release.
- Package app version **0.5.128** / versionCode **136** using the newly verified OpenJK Core and all other immutable Core Releases.

## Validation

Automated source, clean-patcher, native ELF, dependency, 16 KB alignment and APK provenance checks are required. No Android device success is claimed until the user installs this build and confirms Jedi Outcast Multiplayer launch, menu, server browser, server join, controls, audio and pause/resume.
