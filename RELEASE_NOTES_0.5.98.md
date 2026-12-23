# OAgin 0.5.98

## Quake 4 startup fix

- Fix the false symbolic-link rejection of Android's trusted private `Context.getFilesDir()` path when its system-managed parent path is canonicalized.
- Reject a symlink at the final app-private files-directory entry, canonicalize the trusted root once, and continue rejecting symlinks and path escapes below that root throughout Quake 4 Core verification.
- Log the original and canonical private files-directory paths in the isolated Quake 4 process.
- Add Quake 4 storage JVM tests for Android-style parent aliases, final-root symlinks and invalid non-directory roots.

## Upgrade notes

Install OAgin 0.5.98 / versionCode 106. Keep the existing Quake 4 Core installed; its seven native libraries and redistributable overlay are reused unchanged. No Quake 4 or other native engine rebuild is required.

Physical-device validation is still required: confirm that Quake 4 reaches its menu and a single-player map on the HONOR CRT-NX1.
