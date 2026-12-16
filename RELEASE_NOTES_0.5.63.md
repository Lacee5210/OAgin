# OAgin 0.5.63 — DOOM 3 BFG isolated-process exit diagnostics

## DOOM 3 BFG Edition

- Add a main-process diagnostic reporter for the isolated `:doom3bfg` Android process.
- Query Android historical process-exit records when OAgin returns to the foreground.
- Record the process exit reason/name/code, status or signal, PID, timestamp, importance, sampled PSS/RSS and system-provided description.
- Record whether Android still lists the isolated BFG process as running.
- Save an available process trace atomically under `OAgin/Logs/bfg-exit-trace-<timestamp>-<pid>.pb` and record its SHA-256. Android API 31+ may provide a protobuf tombstone for a native crash; trace availability is not guaranteed.
- Keep BFG marked device-unverified. This change gathers evidence; it does not claim to fix game startup or prove an audio/renderer defect.

## Other engines and native build policy

- Reuse the user-confirmed working GZDoom artifact from build 49753493713.
- Reuse immutable DOOM 3 BFG #130, Quake 4 #120 and all other independently verified engine artifacts.
- No native engine source, native library, NDK configuration or per-engine build ID is changed in this package-only update.

## Package and validation boundary

- App version: versionCode 71 / versionName 0.5.63.
- This is a package-only diagnostics candidate. Native engines are restored from their existing immutable releases; no engine compiler is selected.
- BFG remains unverified until the captured exit reason/tombstone identifies the native startup failure and a subsequent physical-device test reaches renderer, menu and gameplay.
