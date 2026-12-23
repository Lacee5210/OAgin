# OAgin 0.5.96

## Shared Android touch input

- Allow a finger that is holding FIRE or AIM to continue sending relative camera deltas while the mouse button remains held.
- Keep keyboard-only action buttons from accidentally becoming camera-look pointers.
- Map HUD cursor coordinates and relative deltas to the actual SDL SurfaceView buffer, accounting for view position, scale and surface dimensions.
- Add pure-Java regression coverage for FIRE/AIM drag routing and transformed cursor coordinates.

## OASYS visual consistency

- Apply the OASYS near-black, copper, amber and cyan theme to Android AlertDialogs throughout the application.
- Replace bright platform-default dialog buttons with amber primary and dark/cyan secondary actions.

## Build and Engine Core policy

This is an application/shared-Java input and theme update. It does not modify
native engine source or any individual Engine Core. The final APK workflow
must restore and verify the previously successful ARM64 engine artifacts;
a failed application/package build must not trigger successful engine
rebuilds.
