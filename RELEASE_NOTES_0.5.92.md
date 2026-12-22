# OAgin 0.5.92 — Return to Castle Wolfenstein Core integration

- Adds the OAgin Android single-player host and game-data integration for Return to Castle Wolfenstein.
- Publishes the ARM64 RTCW engine separately as Core `oagin-engine-rtcw-51050588562`; the base APK contains the SDL/Android host, not the RTCW engine libraries or game data.
- The Core uses pinned upstream 3DRTCW, iortcw, SDL2 and GL4ES revisions and includes the required license notices and SHA-256 provenance.
- Import the original game data from a legally obtained single-player installation. Commercial PK3 files are not bundled. Multiplayer and external-mod support are not claimed.
- Physical-device installation, first-launch, rendering, audio, touch/gamepad and lifecycle testing remain pending; CI verification alone does not establish gameplay.

No previously verified engine Core is rebuilt as part of the 0.5.92 package-only handoff.
