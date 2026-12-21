# OAgin in-app APK updates

## Discovery

The launcher scans the public GitHub Releases list when it starts and also provides a manual **CHECK FOR OAGIN UPDATES** action in Settings. Because the same repository contains separate Engine Core Releases, OAgin filters for stable `vMAJOR.MINOR.PATCH` application tags and selects the highest semantic version; a newer motor Core release cannot hide an APK update. Draft and prerelease releases are ignored.

The public asset contract is:

- APK: `OAgin-v<version>-Android-ARM64-debug.apk`
- Checksum: the exact APK filename followed by `.sha256`

The API asset URLs must point to numeric release-asset IDs under `api.github.com/repos/Lacee5210/OAgin/releases/assets/`. The Android client does not send a GitHub token or other account credential.

## Download and verification

The APK is downloaded to OAgin's private `files/app-updates` directory, not to shared storage. A failed or interrupted download is kept as a disposable `.part` file and is removed on failure.

Before the Install action is enabled, OAgin verifies:

1. Downloaded byte count against the GitHub Release asset size.
2. SHA-256 against the release's separately published checksum asset.
3. APK package name against the currently installed OAgin package (including its build variant).
4. APK versionName against the release tag and versionCode against the installed package.
5. The APK signing certificate against the currently installed application's signing certificate.

An APK that fails any check is not passed to Android PackageInstaller. The current installed application and engine Cores are left untouched.

## User-controlled installation

Downloading does not install or replace the running app. The user must tap **INSTALL OAGIN**. Android may first require the user to permit OAgin to request package installs for this source; OAgin opens the relevant system settings screen. It then stages the verified APK in an Android PackageInstaller session and opens Android's own confirmation UI. The user can approve or cancel there.

OAgin does not silently install, downgrade, install a different package, bypass Android's confirmation screen or change the device's unknown-app settings without consent. The system installer performs the actual package replacement, preserving Android's signing and package-manager rules.

## Release and signing requirements

The release pipeline must upload the debug ARM64 APK and its SHA-256 sidecar under the exact names above. The APK must retain the same application ID/build variant and signing certificate as the installed distribution. OAgin rejects a release built with a different package ID or signing key rather than risking a failed update or a different app being installed.

The updater itself is part of the application APK. Updating it does not rebuild or replace any separately published ARM64 Engine Core. The existing Core packages remain installed across an app-only update.

## Automatic removal of obsolete APK downloads

On application startup, OAgin scans only its private `files/app-updates` directory and deletes obsolete files matching its own versioned ARM64 APK filename contract, including abandoned `.part` downloads. Unrelated files and all shared-storage content are left untouched. This removes a downloaded installer after the new OAgin version has been installed and started; it does not attempt to remove the currently installed application.
