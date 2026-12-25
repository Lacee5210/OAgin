# OAgin 0.5.108 — Quake 4 touchscreen diagnostics

- Adds SDL3 native event-queue logging at level 2 for finger and mouse motion events.
- Preserves native touchscreen input, SDL touch-to-mouse synthesis and SurfaceView-local coordinate mapping.
- Identifies whether the remaining Quake 4 menu cursor/tap failure is in Android-to-SDL event delivery or openQ4's native menu router.
- Reuses Quake 4 Core #281 and all other independently verified Engine Core artifacts. No native engine is rebuilt.
- Device acceptance remains pending until the menu cursor follows a finger drag and a tap activates a visible menu item.
