# OAgin 0.5.79 — Quake Enhanced / FTEQW launch-data correction

Date: 2026-12-19

## Scope

Separate Quake Enhanced (KEX rerelease) profile and corrected FTEQW data staging. App versionCode 87 / versionName 0.5.79. Reuse the previously verified FTEQW ARM64 native artifact; no native engine is rebuilt.

## Device log evidence

The uploaded `oagin.log` records two Quake 1 attempts:

- Both were routed as `gameId=quake1 engineId=fteqw`, not as a distinct Quake Enhanced profile.
- The previous staging operation transferred 11 files totaling 263,378,540 bytes.
- OAgin then logged `ENGINE_ACTIVITY_HANDOFF engineId=fteqw gameId=quake1`.
- The file log does not include FTEQW native initialization output, so the exact native failure point cannot be established from this file alone.

## Root cause found in the OAgin launch path

The catalogue previously had only the generic `quake1` profile for `id1/pak0.pak`. Quake Enhanced's KEX rerelease uses a distinct data layout: `rerelease/id1/pak0.pak` together with the basedir-level `QuakeEX.kpf` support archive.

The old FTEQW launch path staged only recognized subdirectories such as `id1/` and `qw/`. Its remapper rejected basedir root files because it required at least two path components. Consequently, `QuakeEX.kpf` could be omitted even when it was present in the scanned installation. The generic `quake1` profile also did not distinguish rerelease PAK data from the classic Quake profile.

## Changes

- Added a dedicated `quake1-enhanced` catalogue entry using FTEQW and the existing Quake `game quake` manifest.
- Enhanced detection recognizes a `rerelease` path or a sibling `QuakeEX.kpf` beside `id1/pak0.pak`, and excludes that PAK from the classic `quake1` result.
- Added a strict per-profile `additionalRootFiles` allowlist; only `QuakeEX.kpf` is eligible at the FTEQW basedir root for this profile.
- The launch planner requires the KPF, validates it as a ZIP-compatible archive and rejects missing/empty support files.
- The runtime installer accepts only the allowlisted root file, copies it beside the FTEQW basedir manifest and refreshes it on subsequent imports.
- The FTEQW Activity now receives the game ID and emits Logcat markers for Activity start, native-library load, native initialization result, successful readiness and native error messages.

## Tests

- Game-catalogue regression: Enhanced rerelease data is separated from the classic Quake profile.
- FTEQW launch-plan regression: the enhanced profile uses the Quake manifest, requires `id1/pak0.pak` plus a valid `QuakeEX.kpf`, and rejects a missing KPF.
- Existing FTEQW lifecycle/source patch checks remain in place.
- Version regression expectations are updated to 0.5.79 / versionCode 87.

## Engine isolation

The existing FTEQW ARM64 build from workflow [#49090407738](https://github.com/Lacee5210/OAgin/actions/runs/49090407738) is reused. The combined package-only workflow is expected to restore the prior verified FTEQW, GZDoom, OpenJK, QuakeSpasm and other engine artifacts. Do not select `fteqw` in the isolated engine-build workflow and do not run `scripts/build_fteqw_native.sh` for this app/profile change.

## Validation still required

The new Android package must pass the full Python/JVM regression suite, FTEQW APK verification, complete native-library inventory checks and APK 16 KB alignment. After installing it, test Quake Enhanced on the target device. The uploaded file log did not contain FTEQW-native startup diagnostics; if it still fails, collect Android Logcat entries with tag `FTEDroid`, especially the `OAGIN_FTEQW_*` markers.

Do not mark Quake Enhanced playable or device-tested until the target-device retest succeeds.
