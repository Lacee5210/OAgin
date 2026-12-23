# OAgin 0.5.99

## Quake 4 Android rendering / orientation correction

- Keep the Quake 4 SDL3 Activity in sensor landscape when SDL creates its resizable native window; SDL's default Android callback can otherwise request unrestricted orientation.
- Match the official openQ4 Android host by using r_fullscreen=0. Android still presents OAgin's immersive fullscreen Activity Surface, without a second SDL fullscreen display-mode transition.
- Add diagnostics for SDL orientation requests and Android configuration dimensions.
- Add regression coverage for the Quake 4 Android landscape and renderer-window contract.

## Upgrade notes

Install OAgin 0.5.99 / versionCode 107. Keep the existing Quake 4 Core installed; its seven verified ARM64 libraries and runtime overlay are reused unchanged. No Quake 4 or other native engine rebuild is required.

The new APK must still be checked on the HONOR CRT-NX1 for repeated launch, a single-player map, camera movement and an in-game cinematic. CI success alone does not establish device graphics acceptance.
