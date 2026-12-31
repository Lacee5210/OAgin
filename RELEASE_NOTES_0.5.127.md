# OAgin 0.5.127

## Jedi Knight II: Jedi Outcast Multiplayer runtime activation

- Package the verified OpenJK + dedicated JK2MV Android ARM64 Core from native workflow #488.
- Restore the Core's exact 19-library inventory, generated provenance manifest, pinned JK2MV/MVSDK source lock and generated menu/compatibility PK3 into the combined APK build.
- Activate the existing `jko-mp` runtime readiness gate from the packaged, hash-attested native manifest; the catalogue-only state in 0.5.126 is not treated as an engine-source failure.
- Keep the dedicated JK2MV client and modules separate from Jedi Academy Multiplayer.
- Reuse all thirteen already verified Engine Core Releases. This is a package-only APK build; no native engine is rebuilt.
- Publish a Jedi Outcast MP integration APK candidate as a non-latest prerelease after APK inventory, SHA-256, ELF/16 KB, DEX host and game-data-exclusion checks succeed.

App version: **0.5.127** / versionCode **135**.


## Published ARM64 debug candidate

The combined package-only workflow [#1415](https://github.com/Lacee5210/OAgin/actions/runs/52964849346) completed successfully using the verified native Core Releases without rebuilding engines. The non-latest prerelease is available at [oagin-apk-rc-jedi-outcast-mp-52964849346](https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-jedi-outcast-mp-52964849346).

APK: `OAgin-v0.5.127-Android-ARM64-debug.apk` (220,281,923 bytes).  
SHA-256: `3b8a000b69fbc441aa78ed883691a47755991b602446b9b5f942dc87f0465a90`.

The APK passed all package verifiers, contains the dedicated JK2MV client and all verified ARM64 libraries, and does not bundle commercial Jedi game data. Physical-device launch, server-browser, networking, controls, audio and suspend/resume testing remains pending.


## Device acceptance

Pending installation of the 0.5.127-debug APK on the target Android device:
- Jedi Outcast Multiplayer must no longer appear as catalogue-only when the #488 Core is present and provenance checks pass.
- The profile launch must stage the verified GPL `assetsmv.pk3` as the exact private `base/assetsmv.pk3` file.
- Confirm the JK2MV main menu, server browser, joining a multiplayer server, gameplay controls, audio, pause/resume and repeated launch.
- Jedi Outcast single-player and Jedi Academy single-player/multiplayer must remain operational.
