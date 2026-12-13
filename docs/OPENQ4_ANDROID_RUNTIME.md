# openQ4 / Quake 4 Android ARM64 runtime

## State and scope

OAgin integrates the upstream `themuffinator/openQ4` engine at tag `v0.15.0`,
commit `0fc858e6e7ea771859c122249a255a402f9c6363`. It is a real id Tech 4
runtime, not a renamed `dhewm3` engine and not a repackaged third-party APK.

The target is `arm64-v8a`, Android API 29+, SDL 3.4.18, GLES 3 and OpenAL Soft
1.25.2. The native engine and its dependencies are built separately from every
other OAgin engine with NDK `30.0.16248370`. The module has an isolated
`com.oagin.openq4.sdl` Java/JNI namespace and runs in `com.oagin.app:openq4`.
The upstream NDK C++ runtime is renamed to `libc++_q4.so` so it cannot collide
with OAgin's shared NDK-r28 `libc++_shared.so`.

## User-owned game data

OAgin does not package retail Quake 4 data. The user must import the complete
1.4.2 retail installation. The `q4base` directory must contain all 22
officially required archives, `pak001.pk4` through `pak022.pk4`. The first
matching filename is only a catalogue signature; it is not launch readiness.

Before launch, OAgin copies supported PK4 files into the profile-private
`files/oagin/runtime-staging/idtech4_quake4/<profile>/game-incoming/q4base/`
directory. The upstream openQ4 `RetailData` scanner then checks the complete
retail checksum/payload set. Missing or modified packages fail closed. No PK4
is unpacked by the app. User saves, screenshots, logs and cache are stored in
separate private per-profile directories.

Only single-player is exposed. Multiplayer and external mod profiles are
disabled until openQ4 network, server and Android search-path behavior can be
qualified independently. The upstream support overlay under `baseoq4/` is
engine-owned support content and is not the commercial retail game data.

## Per-engine build

Run only this engine:

```bash
bash scripts/build_one_android_arm64.sh openq4
```

This routes to `scripts/build_openq4_android_arm64.sh`, which pins the Git
commit and OpenAL archive SHA-256, imports SDL3 Android Java/C JNI sources,
prepares SDL3/OpenAL dependencies, compiles the native libraries, isolates
the C++ SONAME, imports the Android host/support files, and runs the native
ELF, dependency-closure, 16 KB segment-alignment and package-asset verifier.

A successful engine build publishes an immutable `oagin-engine-openq4-<run>`
Release asset. The later APK packaging job restores that artifact; it does not
recompile openQ4 or any previously successful engine.

## Verification levels

- **Source integrated:** the pinned openQ4 source, SDL host and OAgin adapter
  exist in the repository.
- **Native build verified:** all seven ARM64 libraries pass ELF/SONAME,
  dependency closure and 16 KB checks.
- **APK packaged:** the runtime manifest, helper Java, support assets and all
  seven hash-attested libraries are present in the merged APK.
- **Device playable:** only after a real device confirms SDL activity startup,
  GLES3 rendering, game-data scan, sound, touch input, save/load, suspend/resume
  and clean exit.

The `androidDeviceSmokeTested` field intentionally remains `false` until that
last step. A successful source import or native build must never be reported as
proven gameplay.

## Upstream and notices

- Engine/source: https://github.com/themuffinator/openQ4/tree/v0.15.0
- Android GLES port credits are retained from the upstream source history.
- SDL3 is included with its upstream licence notice.
- OpenAL Soft 1.25.2 is a separately built LGPL-2.0-or-later dependency;
  the build downloads the pinned source archive and verifies its checksum.
- The upstream engine licence and relevant dependency notices are copied into
  the engine-owned APK assets. The native engine release also records the exact
  source commit and immutable artifact checksum.
- Commercial Quake 4 retail archives are not redistributed by OAgin.

## CI status

The independent ARM64 build is initiated through the `openq4` choice in
`.github/workflows/android-arm64-per-engine.yml`. It is not part of an
`all-pending` batch. A passing build is stored as its own immutable engine
Release asset. The combined APK workflow waits for a successful run ID and
restores that asset; it does not recompile openQ4 or the other engine modules.

Do not set `androidDeviceSmokeTested` to true until this APK has been installed
on a physical Android device and the full single-player smoke test has passed.
