# OAgin 0.5.47

## OpenJK startup fix

- Fix the Android JNI namespace used by SDL2's hidapi HIDDeviceManager callbacks.
- Ensure both SDLActivity JNI registration and HID callback exports match the relocated com.oagin.openjk.sdl Java package.
- Add clean-bootstrap, idempotency and regression checks for both native source files.
- Rebuild only the OpenJK ARM64 runtime; reuse all other independently verified engine artifacts.

This release does not bundle commercial Jedi game data. Actual Jedi Outcast and Jedi Academy launch/gameplay still requires physical-device validation.
