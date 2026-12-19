# OAgin 0.5.82 — FTEQW landscape Surface startup gate and current BFG Core pin

Date: 2026-12-19

## Device evidence

Device: HONOR CRT-NX1, Android 15 / API 35. The supplied screenshot still shows the Quake/FTEQW game menu rotated 90 degrees inside the landscape display.

The uploaded log records app version 0.5.81-debug. FTEQW requests SCREEN_ORIENTATION_LANDSCAPE (requestedOrientation=0), but native startup returns before Android completes the orientation transition. Surface callbacks report 1080x1755 with configuration orientation 1, then 1080x2388 with orientation 1, and finally 2388x1080 with orientation 2. The previous Activity called native startup from onCreate(), before the final landscape Surface existed.

## Quake/FTEQW correction

OAgin 0.5.82 separates private-data validation from native initialization. onCreate() validates the private FTEQW data root and stores the native-library directory, but does not call System.loadLibrary("ftedroid") or startup(). Both surfaceChanged() and onResume() call maybeStartNativeOnLandscapeSurface(). Native startup is allowed only after the Activity is resumed and there is a valid Surface with width greater than height while Android reports Configuration.ORIENTATION_LANDSCAPE. The exact confirmed Surface is attached after startup. The import hardener generates the same gate, and regression tests verify the ordering.

The existing manifest gl_screenangle 0 override and packaged sys_orientation landscape remain active. No native FTEQW binary or source changed; reuse verified Core #49090407738.

## DOOM 3 BFG Core activation

Core #50529736283 was built and published by isolated BFG-only workflow #50529736283. The uploaded device log records ENGINE_CORE_INSTALL_COMPLETE at 20:51:20 with archive SHA-256 62d7259a748181febf15c6bfce740360185e0a2928c878a40855f6cb53bb2143. The next two launches (20:53:19 and 20:55:39) were made without restarting the OAgin main process. Doom3BfgCoreLoader correctly rejected in-process native-library replacement with: A newer DOOM 3 BFG Core is installed. Restart OAgin to activate it. Those attempts still referenced cached Core #50504228365 and do not test #50529736283.

The app-only artifact manifest now pins BFG Core workflow run #50529736283. No second BFG native build is selected.

## Package matrix

Version: 0.5.82 / versionCode 90. The build marker selects engine=package. CI restores previously verified ARM64 Core artifacts, including FTEQW #49090407738 and DOOM 3 BFG #50529736283, without running native engine builders. The package must pass regression tests, JVM/Gradle compilation, all Core manifests and library SHA-256 checks, and APK 16 KB alignment.

## Device acceptance after installing 0.5.82

1. FTEQW log shows FTEQW_WAITING_FOR_LANDSCAPE_SURFACE for any portrait/transitional callbacks.
2. FTEQW_LANDSCAPE_SURFACE_READY reports width greater than height and configuration orientation 2 before OAGIN_FTEQW_LIBRARY_LOAD_BEGIN.
3. Quake 1 menu and gameplay render upright in landscape with working touch controls.
4. After the Core update, fully stop/restart OAgin before launching BFG. Confirm the loader resolves Core #50529736283.
5. BFG reaches renderer/title screen; verify audio, touch, pause/resume and process exit.

CI and package success do not substitute for these physical-device checks.
