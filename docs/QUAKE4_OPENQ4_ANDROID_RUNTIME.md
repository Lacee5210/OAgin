# Quake 4 Android runtime — openQ4 0.15.0

## Status

The OAgin 0.5.49 test candidate was assembled and passed the 12-runtime APK/ELF/provenance checks in workflow 49231640207. The first device log then exposed a packaging/runtime contract mismatch: openQ4 calls `dlopen()` for `librenderer-gles_arm64.so` and the SP/MP game modules using `OPENQ4_NATIVE_LIBS`, which is set to Android's `nativeLibraryDir`. The candidate used `useLegacyPackaging = false`; therefore the APK verifier could find the ELF entries inside the APK even when those files were not extracted as ordinary files under `nativeLibraryDir`.

The 0.5.50 correction switches the application and Quake 4 runtime packaging to `useLegacyPackaging = true`, requires the seven Quake 4 libraries to exist in `nativeLibraryDir` before launch, and checks that all seven Q4 ELF entries are ZIP-compressed for install-time extraction. The combined 0.5.51 package additionally restores the independently verified DOOM 3 BFG native-only bundle from run #125. This is package-only work: Quake 4 #120 and BFG #125 are both reused from their own Releases and neither engine is rebuilt.

The user has reported that Quake 4 launches successfully on the target device with the corrected extracted-native-library packaging. The 0.5.51 candidate retains the same Quake 4 module and native artifact; the additional BFG libraries are packaged as a separate native-only preview and do not alter the Quake 4 launch adapter.

## Upstream and build pin

- Engine: themuffinator/openQ4
- Release: v0.15.0
- Source commit: 0fc858e6e7ea771859c122249a255a402f9c6363
- Android ABI: arm64-v8a
- Minimum OAgin API level: 29; native toolchain API level: 24.
- NDK: 30.0.16248370
- Renderer: SDL3 with GLES3.
- SDL3: 3.4.18, source archive SHA-256 9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3.
- OpenAL Soft: 1.25.2, source archive SHA-256 fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894.

The builder checks out the pinned upstream commit, verifies the OpenAL source archive checksum, prepares SDL3/OpenAL for Android, and runs the upstream Meson build. It does not modify or rebuild any other OAgin engine module.

The upstream stable version generator also requires the complete Git commit history to derive savegame build numbers. Do not fetch the pinned commit with `--depth 1`: a shallow checkout fails during Meson configuration before native compilation starts. The OAgin builder fetches all upstream branch/tag refs, unshallows an existing persistent runner cache when needed, verifies that the pinned commit is present, and explicitly rejects a shallow checkout before configuring Meson.

## Native runtime isolation

The openQ4 build uses NDK r30 and its own C++ shared runtime. Its OpenAL Soft DSO is renamed to libOQ4OpenAL.so because GZDoom already packages libopenal.so; all Quake 4 DT_NEEDED links are rewritten and audited. Android places same-ABI native libraries in one APK namespace, so packaging another file named libc++_shared.so would be unsafe. OAgin renames the Quake 4 copy to libOQ4Cxx.so, rewrites the matching DT_NEEDED entries and SONAMEs, and launches the runtime in the dedicated :quake4 Android process.

The expected Quake 4 native inventory is exactly:

- libOQ4Cxx.so
- libSDL3.so
- libquake4.so
- librenderer-gles_arm64.so
- libgame-sp_arm64.so
- libgame-mp_arm64.so
- libOQ4OpenAL.so

All seven files must be ELF64/AArch64 shared objects, have matching SONAMEs and a closed dependency graph, and pass the 16 KB PT_LOAD alignment check. The application must set `useLegacyPackaging = true`: Android must extract these files into `ApplicationInfo.nativeLibraryDir`, because openQ4 resolves the GLES renderer and SP/MP game modules by filesystem path and loads them with `dlopen()`. An APK entry or successful `System.loadLibrary()` alone is not sufficient.

### SDL3 Java/JNI namespace

Xash3D already includes SDL2 classes under org.libsdl.app. Copying SDL3's default Java package into the same APK would create duplicate DEX class names. The Quake 4 builder therefore relocates the SDL3 Java package to com.oagin.quake4.sdl and changes the native SDL3 JNI registration prefix to com_oagin_quake4_sdl. It hashes the patched SDL Java and native source inputs and records these hashes in the runtime provenance manifest. The APK verifier confirms that Quake4Activity extends the relocated SDL3 Activity.

## Game data and profile storage

Commercial Quake 4 data is not included in the APK. The application scans for the real q4base/pak001.pk4 signature, finds the corresponding q4base directory independent of the parent folder name, and requires the official base media set pak001.pk4 through pak022.pk4 (the openQ4 v0.15.0 retail scanner's required 1.4.2 set). It also stages optional direct q4base/*.pk4 media archives found in the selected installation, including later pak files, q4cmp multiplayer content and language zpak files. It intentionally ignores obsolete game000/game100/game200/game300 and gamex*.pk4 retail game-code archives, matching the upstream Android scanner.

Before launch, OAgin copies all 22 required archives and all discovered optional media PK4s into the selected private profile:

    files/oagin/runtime-staging/quake4_quake4/<profileId>/game-incoming/q4base/

The primary data file is q4base/pak001.pk4. The launch plan checks the canonical paths, file readability and ZIP/PK4 central directories for all staged archives, rejects unsafe archive entry names, and refuses partial or duplicate package sets. A hard limit of 128 q4base PK4 archives prevents unbounded input. Saves, configuration and logs are stored separately under the profile's user-data directory. The native log path is user-data/logs/openq4.log.

The upstream redistributable runtime overlay (`baseoq4`) and upstream license notices are packaged separately from commercial retail data. Its deterministic package manifest records SHA-256 and size for every file. The overlay is distributed inside the independently versioned Quake 4 Engine Core, not in the base APK. The runtime reads the files directly from the installed Core payload and verifies every file against the package manifest before launch; it does not extract or duplicate the overlay into another private directory.

For OAgin 0.5.60, the dedicated Quake 4 engine Release bundle (native libraries, the redistributable overlay, package manifests, attribution and relocated Java host) is 769,058,152 bytes. The resulting combined APK is 1,004,612,363 bytes. The overlay contributes substantially to the large APK size; it is not the commercial retail `q4base/*.pk4` data, which remains user-provided and is staged by the app from the user's installation. The published 0.5.60 asset is available at https://github.com/Lacee5210/OAgin/releases/tag/v0.5.60.

This packaged runtime and overlay passing CI does not replace physical-device testing of the GLES3 renderer, audio, input and game launch.

## Launch behavior and current limitations

The Quake 4 profile provides separate Single Player and Multiplayer actions. Both use the same validated retail data and isolated runtime Activity, with the respective game mode passed to the native host. Optional q4base media PK4 archives are retained so language, compatibility and multiplayer assets are not silently omitted; obsolete retail game-code PK4s are excluded per upstream.

- The native runtime is not considered ready until all seven native libraries and the complete provenance manifest are verified.
- External profile mods are disabled until Android game search paths and mod compatibility are validated.
- Multiplayer is integrated as a launch mode but remains unverified on a physical device; no network compatibility claim is made.
- Native touch support uses the openQ4 Android input bridge. Actual touch layout, sensitivity and gameplay behavior still require device testing.
- A successful CI build, ELF audit or APK assembly does not establish that the game reaches the menu or gameplay on a phone.

## Independent build and artifact reuse

Run the Quake 4 engine build on its own:

    bash scripts/build_one_android_arm64.sh quake4

The workflow selects NDK r30 only for this engine and publishes a dedicated OAgin-ARM64-quake4-<run-id>.tar.gz artifact/Release asset containing its native files, runtime overlay, licenses and relocated SDL3 host Java sources. The combined APK workflow restores this artifact alongside the previously verified engine artifacts; it must not invoke those engines' native builders.

To restore a published Quake 4 engine artifact during package assembly:

    python3 scripts/download_engine_release_artifact.py quake4 <successful-quake4-run-id>

The final package gates are scripts/verify_arm64_runtime_matrix.py --require-all, scripts/verify_oagin_arm64_apk.py <apk-path>, and the Android APK alignment checks in the package workflow. Publication is permitted only after those checks pass.

## Required validation before release

1. Dedicated Quake 4 NDK r30 build succeeds from the pinned source commit.
2. All seven native libraries pass architecture, SONAME, dependency-closure and 16 KB segment-alignment checks.
3. The Quake 4 asset and SDL3 Java/JNI source inventories match the SHA-256 provenance manifest.
4. App unit tests, the Quake 4 regression tests, the 12-runtime matrix, the APK DEX hierarchy checks and APK ZIP alignment all pass.
5. The release asset is downloaded again and its SHA-256 sidecar is independently verified.
6. On the target ARM64 Android device: SDL3 host startup, GLES3 renderer, audio, retail data loading, single-player menu/gameplay, touch controls and multiplayer connection are tested. Record device model, Android version, logs and screenshots before changing the device-smoke-test flag.

Until the corrected 0.5.50 package passes CI and the target-device renderer/gameplay retest, retain OAgin 0.5.48 as the latest stable APK.


## Combined Quake 4 + DOOM 3 BFG preview package

The OAgin 0.5.51 candidate uses the same successful Quake 4 native bundle from isolated run [49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681). The package workflow also restores the separately verified DOOM 3 BFG native bundle from run [49277208672](https://github.com/Lacee5210/OAgin/actions/runs/49277208672). Neither engine is recompiled during APK assembly.

Quake 4 retains its dedicated SDL3 Activity, Java/JNI namespace, isolated `:quake4` process, retail-data staging and existing launch adapter. The BFG module is included only as a native library bundle; the Q3E Activity/JNI host, data staging and BFG launcher adapter remain future work. The package is a prerelease candidate and does not replace the stable APK until all combined package checks pass.


## Quake 4 SDL3 Android host source in the OAgin repository — 2026-12-16

The 12 Android Java host classes from the pinned SDL3 3.4.18 release are now present under
`quake4-runtime/src/main/java/com/oagin/quake4/sdl/` so Gradle/JVM unit-test compilation does
not depend on a preceding download of the 769 MB Quake 4 native Release archive.

- SDL source: `libsdl-org/SDL`, ref `release-3.4.18`.
- SDL zlib license: `third_party/licenses/SDL3-3.4.18-LICENSE.txt`.
- All Java packages and source references are relocated to `com.oagin.quake4.sdl`.
- The matching native SDL3 JNI prefix remains `com_oagin_quake4_sdl`.
- The independent Quake 4 native Release continues to contain its own source hash and the same relocated Java host. During normal APK packaging, `download_engine_release_artifact.py quake4 <run-id>` restores the verified Java source alongside the seven native libraries and overlay; no Quake 4 native compiler is invoked during this restore.

This is a Java host source availability/verification correction only. It does not rebuild Quake 4, alter its seven existing native libraries, modify its launch adapter, or change any other engine artifact.


## Quake 4 redistributable assets moved to Engine Core — 2026-12-17

The Quake 4 Engine Core already contains the \`baseoq4\` overlay, its package version/manifest files, upstream licenses, SDL3 Java host and seven ARM64 native libraries. The base APK no longer needs the \`baseoq4\` files, the Quake 4 provenance asset or the openQ4 package manifest/version assets.

The Quake 4 Gradle module now retains its Java source and native-library source sets but sets its Android asset source set to empty. This removes the redistributable overlay from APK assembly while keeping the existing SDL3 host and the seven native libraries available under Android's \`nativeLibraryDir\`. Those libraries remain in the APK in this phase because openQ4 loads the GLES renderer and SP/MP game modules by filesystem path from that directory.

At launch, \`Quake4PackageStorage.verifyInstalledCoreContent()\` resolves \`files/oagin/engine-cores/quake4/<build>/payload/quake4-runtime/src/main/assets\` from the active Core pointer. It validates the installed Core metadata, the exact runtime-manifest path, the overlay revision hash, the package-manifest SHA-256, the runtime asset hashes for the package metadata and every required \`baseoq4\` file, each file size, and canonical path containment. The resulting asset root is passed to \`OPENQ4_CONTENT_ROOT\`. No APK asset extraction or second 700+ MB overlay copy is performed.

The app-level Quake 4 runtime status now blocks launch until a Quake 4 Core is installed and reads the provenance/asset inventory from that Core. It checks that required Core assets exist without hashing the entire overlay during every UI status refresh; the full overlay hashes are checked again by the runtime host immediately before openQ4 starts. APK verification still checks the restored Core source files against their provenance hashes and explicitly fails if \`assets/baseoq4/\`, \`assets/quake4/\`, or the openQ4 package manifest/version files are present in the APK.

This is a package-only change. The existing independent Quake 4 ARM64 Release artifact is restored and reused; Quake 4 and all other native engines are not rebuilt. The new path is not considered device-tested until the next candidate is installed on the target Android device and a Quake 4 launch is confirmed. The expected APK reduction is dominated by the removed redistributable overlay (over 700 MB in the previous package layout); the exact new APK size must be taken from the successful package output rather than estimated.


## Quake 4 host environment error handling — 2026-12-17

The first 0.5.68 package attempt (workflow 50002972424) restored and validated all twelve independent ARM64 engine artifacts, then failed during Java compilation of `quake4-runtime`. Android's `Os.setenv()` declares the checked `ErrnoException`; the Quake 4 Activity had not handled it at its three environment-variable assignments. The host now routes those assignments through one helper that converts `ErrnoException` to an `IOException`, which is already handled by the launch preparation failure path. Environment setup failures therefore remain fail-closed instead of being ignored. A source-level regression test covers the three assignments and exception conversion. This fix changes only the Java host/package source; it does not rebuild or modify any native engine artifact. The corrected candidate still requires a successful package workflow, APK verification and target-device testing.


## Core Store archive compatibility correction — 2026-12-20

The Quake 4 Core Store installer intentionally accepts only regular-file and directory TAR records. The original isolated workflow used the host GNU \`tar\` default format; GNU extension records (for example, long-name records) are outside that Android extractor contract and cause the visible \`Core archive contains an unsupported TAR entry type\` installation failure. The original device error does not expose the exact offending record, so this is recorded as a TAR-format incompatibility rather than attributing it to a specific header.

\`scripts/package_quake4_core.py\` now builds the archive with Python \`tarfile.USTAR_FORMAT\`, strips owner/time metadata, rejects links and special files, and inspects the raw 512-byte TAR records as well as the parsed member list. It also rechecks the seven library hashes, the complete runtime-asset hash inventory and the relocated SDL3 Java-source digest against the original Quake 4 provenance manifest before writing the new sidecar.

The normal per-engine build path uses this packager after the Quake 4 compiler/verifier succeeds. For the already completed native build \`49219816681\`, the dedicated \`republish-quake4-core-ustar.yml\` workflow restores the existing Release asset, validates its provenance, and publishes a new, numerically versioned Core Release. That workflow must not run the Quake 4 build script or compile any other engine. OAgin APK code and the strict Android extractor remain unchanged.

A successful republish/CI check proves package-format and provenance correctness, not a successful phone installation or Quake 4 launch. The replacement Core still requires installation on the target device followed by launch, renderer, audio, input and lifecycle smoke tests.


### Duplicate manifest hardlink recovery

The original successful Quake 4 build Release \`oagin-engine-quake4-49219816681\` contains the provenance manifest path twice in the TAR member stream: first as a regular file and again as a hardlink entry whose link target is that exact same path. The earlier one-off repackaging helper rejected the second entry as a duplicate link path and therefore never produced a replacement archive.

The shared \`scripts/download_engine_release_artifact.py\` restore path permits only this narrow case: a same-path hardlink duplicate is ignored only after the same path has already been extracted as a regular file. A hardlink to any different path, a forward link, a symlink or a special file is still rejected. Regression tests cover both the accepted self-link and rejected cross-path hardlink.

After restore, \`scripts/package_quake4_core.py\` reads the verified workspace files rather than copying TAR records. It emits the provenance manifest exactly once, rejects all duplicate output paths, and checks the raw USTAR headers for regular-file/directory record types. The dedicated workflow now runs automatically when the Quake4 packaging fix branch is updated, defaulting to the already successful native build \`49219816681\`; it does not invoke any engine compiler.

The incomplete Release \`oagin-engine-quake4-50556588031\` currently contains only the checksum sidecar and is not installable. The next successful republish must upload both the new \`.tar.gz\` and matching \`.tar.gz.sha256\` assets. Do not select or pin the incomplete Release in OAgin.

### Checksum working-directory regression

The first automated republish attempt successfully restored the original verified build and created the full-size strict USTAR archive, but the workflow ran the SHA-256 check from the repository root. The sidecar intentionally records only the archive basename, and the archive lives in release-assets/, so the checksum verifier could not locate it and correctly stopped publication. The workflow now enters release-assets/ for the checksum check, preserving the standard sidecar format expected by Core Store clients. A focused regression test requires this working-directory contract. The native Quake 4 build is reused unchanged.
