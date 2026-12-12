# Return to Castle Wolfenstein — Android ARM64 port analysis

**Status: research and integration plan only. The RTCW runtime is not yet registered in OAgin and is not playable from OAgin.**

## Recommended source baseline

Use the single-player implementation from [iortcw](https://github.com/iortcw/iortcw), pinned to commit
438e7d413b5f7277187c35b032eb0ef9093ae778. For the Android platform layer, use the public
[3DRTCW reference port](https://github.com/Noneawe/3DsbsRTCW), reviewed at commit
a96888bbd3c1ac42e7300d2526c4f71194371ed2. Its setup script pins:

- iortcw: 438e7d413b5f7277187c35b032eb0ef9093ae778
- GL4ES: a025615bc79ac43ec911dced8fe5b8eb45a0b72d
- SDL: 0aef2c3612294b8ed4fb9626b8426f4c9c835c6d

The 3DRTCW Android build is a useful implementation reference, not a drop-in OAgin module. It carries an SDL Activity,
a first-run PK3 checker, a dedicated CMake build, and engine patches for the Android entrypoint and native game modules.
It targets arm64, uses GL4ES over SDL's GLES context, and links a fixed-function OpenGL renderer. Its documented
feature scope is single-player first; multiplayer and Ogg music are not built in that reference port.

## OAgin-specific compatibility work

The reference build's default native names and Java package cannot be copied unchanged into the combined OAgin APK.
OAgin packages twelve runtimes (after integration) side by side under the same ABI directory. The RTCW build must have
its own SONAMEs, Java/JNI namespace and native entrypoint names; Gradle pickFirst rules must not be used to conceal collisions.

Proposed OAgin namespace and native naming:

| Component | OAgin name | Purpose |
|---|---|---|
| SDL shared library | libRTCWSL.so / loader token RTCWSL | Unique SDL SONAME |
| GL4ES shared library | libRTCWGL.so | Unique GL4ES SONAME |
| Engine entrypoint | libRTCWMain.so | Single-player iortcw client |
| cgame module | libRTCWCG.so | Native client game module |
| qagame module | libRTCWQG.so | Native server/game module used by SP |
| UI module | libRTCWUI.so | Native user-interface module |
| SDL Java/JNI package | com.oagin.rtcw.sdl | Isolated Java package and JNI prefix |
| Android process | :iortcw | Isolates SDL/native global state |

These are proposed names, not built outputs. The CMake target output names, ELF DT_SONAME, every DT_NEEDED
reference, dlopen names, SDL Java loader token and SDL_JAVA_PREFIX must all be updated together. The final
verifier must inspect the actual ARM64 ELF files rather than trusting filenames or Gradle ABI filters.

The existing OAgin native C++ runtime unifier may provide the one common libc++_shared.so, but only after verifying
that the selected NDK runtime exports every required ABI symbol. Other cross-engine native basename collisions must
remain fatal.

## Data handling and launch contract

Keep the first integration single-player only. The reference Android port expects the user's own RTCW game data in a
main/ directory and does not bundle commercial PK3 files. Its README lists pak0.pk3 and the single-player
sp_pak*.pk3 archives. Before implementing the final installer, verify the exact required archive set against the
pinned iortcw source and supported retail data versions; do not hard-code a requirement based solely on a launcher
README.

OAgin should import selected game files through its existing Storage Access Framework workflow, validate PK3 ZIP
structure and path safety, then stage the data into OAgin-private profile storage. The runtime must not extract
untrusted archive paths to shared storage. Reject malformed central directories, path traversal, absolute paths,
case-colliding entries, symlinks, oversized metadata and incomplete required game data. Do not include game data,
patch data or user mods in the APK.

A game launch plan should pass an argv array with validated arguments, not a shell command string. The engine adapter
must fail closed unless the native manifest is verified and the game profile contains all required data.

## Integration sequence

1. Add :rtcw-runtime as an Android library module with an isolated manifest, process and SDL Java package.
2. Port the SDL host and first-run game-data flow from the reference project into an OAgin runtime Activity. Do not
   add a second launcher icon or standalone app entrypoint.
3. Add RtcwRuntimeAdapter, RtcwRuntimeStatus, RtcwLaunchPlan and a private-data installer following the
   existing ioquake3 / dhewm3 adapter contracts.
4. Register the RTCW game profile and the iortcw engine in GameCatalog and EngineRegistry.
5. Add a reproducible source preparation script, pinned source/dependency hashes, NDK CMake build script, native
   provenance manifest and strict ELF/SONAME/dependency/16 KB verifier.
6. Extend the eleven-engine matrix, the per-engine build workflow, the native collision audit, the APK verifier and
   the combined packaging workflow. Make the full matrix fail if any RTCW library or attestation is missing.
7. Add JVM launch-plan and hostile-PK3 tests. Then test install, graphics, audio, touch, controller input, resume,
   suspend and quit on a physical ARM64 Android device.

## Acceptance gates

- A clean checkout can fetch the pinned sources, apply all patches and reproduce the native build.
- Every shipped RTCW library is ELF64, little-endian AArch64, ET_DYN, has a unique expected SONAME and 16 KB
  PT_LOAD alignment.
- All non-system DT_NEEDED dependencies resolve inside the package; SDL JNI symbols and Java package agree.
- The manifest contains the exact expected inventory and SHA-256 for each library.
- The merged APK has no native basename conflict and passes the global 16 KB APK check.
- Launch-plan, malformed-archive and path-containment tests pass.
- A physical-device smoke test passes before the runtime is described as playable.

## License and attribution

The reference port identifies itself as GPL-3.0 and lists iortcw (GPLv3 and GPLv2 portions), SDL2 (zlib) and GL4ES
(MIT) as dependencies. Preserve upstream copyright and license notices, retain the exact source and OAgin patches
needed to satisfy applicable source-distribution obligations, and review the combined distribution before shipping.
Game assets remain the user's responsibility and are not licensed by the engine repositories.

## Current OAgin status

The preliminary `rtcw` catalogue entry and metadata-only `iortcw` engine descriptor are now registered.
The app can recognize a `main/pak0.pk3` filename signature, but that is not proof of a complete or valid installation.
No rtcw-runtime Gradle module, RTCW Android JNI Activity, native ARM64 libraries, provenance manifest or verified APK
payload has been added. The details screen must continue to report the runtime as catalogued only and must not offer
PLAY until all acceptance gates pass.
