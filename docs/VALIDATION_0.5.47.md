# OAgin 0.5.47 — OpenJK HID JNI namespace correction

Date: 2026-12-13
Android package target: versionName=0.5.47, versionCode=55

## Device evidence

The supplied OAgin/Logs/oagin.log records successful discovery, profile staging and Activity hand-off for all three integrated OpenJK variants: Jedi Outcast single-player (jko), Jedi Academy single-player (jka) and Jedi Academy multiplayer (jka-mp).

Each reaches OPENJK_SDL_CREATE_BEGIN and logs its expected native library plan. All three then fail at the same Java native-method invocation:

    java.lang.UnsatisfiedLinkError:
    No implementation found for void
    com.oagin.openjk.sdl.HIDDeviceManager.HIDDeviceRegisterCallback()
    (tried Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceRegisterCallback
    and Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceRegisterCallback__)

This is the first observed failure in the current startup sequence; the engine's SDL_main has not been entered.

## Confirmed root cause

The SDL Java sources are imported from upstream package org.libsdl.app and relocated to com.oagin.openjk.sdl to avoid collisions with other SDL integrations in the APK.

The earlier namespace patch updated SDL2/src/core/android/SDL_android.c, including SDLActivity's JNI registration table, but did not update SDL2/src/hidapi/android/hid.cpp. That second source still defined:

    #define SDL_JAVA_PREFIX org_libsdl_app

Its HID_DEVICE_MANAGER_JAVA_INTERFACE macro therefore exported Java_org_libsdl_app_HIDDeviceManager_* symbols, while the relocated Java class requested Java_com_oagin_openjk_sdl_HIDDeviceManager_* symbols. Android could load the libraries and still fail to resolve this method.

## Implemented source correction

- Extend tools/patch_openjk_sdl_jni.py to process both the core SDL JNI registration source and the hidapi callback source.
- Make the patcher accept repeated --source arguments, validate each source's expected upstream structure, reject any stale upstream namespace, and remain idempotent.
- Update scripts/bootstrap_openjk_android_dependencies.sh to patch SDL_android.c and hid.cpp on every clean dependency bootstrap.
- Add a regression fixture that patches both files twice and verifies the SDLActivity and HID callback namespaces agree.
- Extend the final APK verifier to inspect libOJK2.so's dynamic symbol table and require both relocated HIDDeviceManager JNI exports, rejecting the stale org.libsdl.app callbacks.
- Update the OpenJK/SDL namespace documentation and increment the app package version to 0.5.47 / versionCode 55.

## Isolated build preflight finding

The first isolated OpenJK workflow attempt (run 49139581663, job 151161482380) stopped before native compilation in the repository regression gate. Six checks reported SHA-256 mismatches or missing source archives for unrelated engines (uHexen2, Chocolate Doom, dhewm3, ioquake3 and Yamagi). The OpenJK-specific HID JNI regression itself passed in the same suite. This was not an OpenJK compiler error and no engine binary was produced by that attempt.

The passing general Python workflow explicitly fetched Git LFS objects for the exact branch ref and ran git lfs checkout. The isolated engine workflow previously relied on actions/checkout with implicit LFS smudging. The latter produced non-matching upstream source archive bytes on the persistent runner. The isolated workflow now disables implicit smudging and explicitly fetches, materializes, fsck-verifies and checks every tracked LFS path for leftover pointer content before running tests. A regression test requires this LFS integrity gate to remain in the per-engine workflow.

## Native build isolation

The HID callback is compiled into OpenJK's SDL native library. Therefore this correction requires a new OpenJK ARM64 native build and a new attested OpenJK runtime bundle.

- Rebuild only openjk using the isolated per-engine workflow.
- Preserve the previously verified artifacts for FTEQW, GZDoom, Xash3D, Chocolate Doom, uHexen2, Serious Sam, QuakeSpasm, ioquake3, dhewm3 and Yamagi.
- Keep the package artifact manifest fail-closed until the new OpenJK build succeeds; only then update its run ID and start the combined APK package workflow.

## Isolated OpenJK artifact

The corrected OpenJK ARM64 runtime was built and published independently in workflow 49140667702:

- Release: https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-openjk-49140667702
- Archive: OAgin-ARM64-openjk-49140667702.tar.gz (42,350,561 bytes).
- Archive SHA-256: b4678207a689d3e0040557a568a69bdc8494effa8bad940bd1406fc5d32e52d0.
- The package artifact manifest now points only the OpenJK entry to run 49140667702; the ten other engine run IDs are unchanged.

## Validation status

- [x] Python regression suite: 319 tests passed, 2 skipped (run 49140556291); isolated per-engine pre-build regression suite also passed.
- [x] OpenJK ARM64 native build completed in isolated run 49140667702. The bootstrap verified both SDL_android.c and hid.cpp JNI namespace rewrites. CMake configuration passed, all thirteen native libraries passed ELF64/AArch64 and 16 KB PT_LOAD checks, and DT_NEEDED closure plus native provenance validation passed. Final APK symbol-table export inspection passed in workflow 49141823570 for both relocated HID callbacks in libOJK2.so.
- [x] OpenJK native runtime manifest, AArch64 dependency closure, SHA-256 and 16 KB ELF validation.
- [x] Combined APK assembly and full 11-engine matrix / APK 16 KB verification (workflow 49141823570): 11/11 engine runtimes passed, native-library provenance/SHA-256 checks passed, and the final APK ZIP alignment passed for 16 KB page sizes.
- [x] Release publication for OAgin 0.5.47 (release 480653181, published 2026-12-13 17:49:57 UTC).
- [ ] Physical-device launch of Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP.

A successful CI native build or APK verification is not a physical-device gameplay attestation. Do not mark the Jedi variants playable until the device log reaches OPENJK_NATIVE_MAIN_ENTER and OPENJK_NATIVE_MAIN_RETURN, and the game displays its own menu/gameplay. If native main is entered but does not return, collect Android logcat for native crash/signal information.

## Published APK

- Release: https://github.com/Lacee5210/OAgin/releases/tag/v0.5.47
- APK: https://github.com/Lacee5210/OAgin/releases/download/v0.5.47/OAgin-v0.5.47-Android-ARM64-debug.apk
- SHA-256 file: https://github.com/Lacee5210/OAgin/releases/download/v0.5.47/OAgin-v0.5.47-Android-ARM64-debug.apk.sha256
- Version: 0.5.47 / versionCode 55.
- APK size: 483,630,997 bytes.
- APK SHA-256 (publisher log and GitHub asset digest): 026309a57c596c52b83eaa7d1539fabc576ab5d5860f77ed7afb7f941c4e8deb.

The final packaged ELF gate passed for both relocated HID callbacks in libOJK2.so: Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceRegisterCallback and Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceReleaseCallback. The release workflow completed successfully. Physical-device launch remains unverified.
