#!/usr/bin/env python3
"""Patch the pinned openQ4 SDL3 backend for Android's Activity-owned Surface.

Android SDL3 does not implement SetWindowPosition, SetWindowSize or window
border callbacks. OAgin owns orientation, fullscreen and the 16:9 SurfaceView
in Quake4Activity/OaginGameViewport. This patch makes the pinned engine honor
that host contract and keeps desktop/Wayland behavior unchanged.
"""
from __future__ import annotations

import argparse
from pathlib import Path

BACKEND_RELATIVE = Path("src/sys/sdl3/sdl3_backend.cpp")
STRICT_TEST_RELATIVE = Path("tools/tests/sdl3_strict_window.py")
MULTIDISPLAY_TEST_RELATIVE = Path("tools/tests/sdl3_multidisplay_windowing.py")
PATCH_ID = "android-activity-owned-surface-v9"


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one source anchor, found {count}.")
    return source.replace(old, new, 1)


def require_once(source: str, needle: str, label: str) -> None:
    count = source.count(needle)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one occurrence, found {count}.")


def patch_fullscreen_state_assignments(source: str) -> str:
    """Patch the two pinned openQ4 fullscreen bookkeeping call sites.

    The legacy startup branch has a space after the function name, while the
    strict display-settings branch does not. Keep both exact forms explicit:
    treating them as one shared text anchor silently misses the strict path.
    """
    legacy_old = (
        "\twin32.cdsFullscreen = parms.fullScreen;\n"
        "\tSDL3_SetFullscreenState( parms.fullScreen );"
    )
    strict_old = (
        "\twin32.cdsFullscreen = parms.fullScreen;\n"
        "\tSDL3_SetFullscreenState(parms.fullScreen);"
    )
    legacy_new = (
        "\twin32.cdsFullscreen = parms.fullScreen || SDL3_IsAndroidActivityWindow();\n"
        "\tSDL3_SetFullscreenState( parms.fullScreen || SDL3_IsAndroidActivityWindow() );"
    )
    strict_new = (
        "\twin32.cdsFullscreen = parms.fullScreen || SDL3_IsAndroidActivityWindow();\n"
        "\tSDL3_SetFullscreenState(parms.fullScreen || SDL3_IsAndroidActivityWindow());"
    )

    legacy_new_count = source.count(legacy_new)
    strict_new_count = source.count(strict_new)
    legacy_old_count = source.count(legacy_old)
    strict_old_count = source.count(strict_old)
    if legacy_new_count == 1 and strict_new_count == 1 and not legacy_old_count and not strict_old_count:
        return source
    if legacy_new_count or strict_new_count:
        raise SystemExit(
            "Partial Android fullscreen bookkeeping patch: "
            f"legacy-new={legacy_new_count}, strict-new={strict_new_count}, "
            f"legacy-old={legacy_old_count}, strict-old={strict_old_count}."
        )
    if legacy_old_count != 1 or strict_old_count != 1:
        raise SystemExit(
            "Unexpected legacy/strict fullscreen-state anchor counts: "
            f"legacy={legacy_old_count}, strict={strict_old_count}; expected one of each."
        )

    source = source.replace(legacy_old, legacy_new, 1)
    source = source.replace(strict_old, strict_new, 1)
    if source.count(legacy_new) != 1 or source.count(strict_new) != 1:
        raise SystemExit("Android fullscreen bookkeeping did not patch both exact SDL call-site forms.")
    return source


def transform_backend(source: str) -> str:
    marker = "static bool SDL3_IsAndroidActivityWindow(void)"
    if marker in source:
        required = (
            "SDL3_SetWindowSizeCompat(int width, int height)",
            "SDL3_SetWindowAspectRatioCompat(float minAspect, float maxAspect)",
            "SDL3_SetWindowVisibilityCompat(bool visible)",
            "SDL3_SetWindowFullscreenCompat(bool fullscreen)",
            "SDL3_SetFullscreenState( parms.fullScreen || SDL3_IsAndroidActivityWindow() );",
            "SDL3_SetFullscreenState(parms.fullScreen || SDL3_IsAndroidActivityWindow());"
            "SDL3_SetWindowFullscreenModeCompat(const SDL_DisplayMode *mode)",
            "SDL3_SetFullscreenState( parms.fullScreen || SDL3_IsAndroidActivityWindow() );",
            "state.fullscreen = SDL3_IsAndroidActivityWindow()",
            "androidActivityWindow || (parms.fullScreen && !spannedDesktop)",
            "androidActivityWindow || request->fullscreenDesktop",
            "!androidActivityWindow && before.fullscreen",
            "OAGIN_ANDROID_IGNORE_SAVED_DESKTOP_VISIBILITY_V1",
            "request->restorePlacement && !androidActivityWindow && !SDL3_UseAbsoluteWindowPlacement()",
            "!androidActivityWindow && request->maximized && !SDL_MaximizeWindow(s_sdlWindow)",
            "androidActivityWindow ? before.logicalWidth",
            "!androidActivityWindow && !SDL_SetWindowPosition",
        )
        for item in required:
            if item not in source:
                raise SystemExit(f"Partially applied Android SDL3 patch: missing {item!r}.")
        if source.count("SDL_SetWindowSize(s_sdlWindow,") != 1:
            raise SystemExit("Patched SDL3 backend has an unexpected direct window-size call count.")
        if source.count("SDL_SetWindowAspectRatio(s_sdlWindow,") != 1:
            raise SystemExit("Patched SDL3 backend has an unexpected direct aspect-ratio call count.")
        if source.count("SDL_SetWindowFullscreen(s_sdlWindow,") != 1:
            raise SystemExit("Patched SDL3 backend has an unexpected direct fullscreen call count.")
        if source.count("SDL_SetWindowFullscreenMode(s_sdlWindow,") != 1:
            raise SystemExit("Patched SDL3 backend has an unexpected direct fullscreen-mode call count.")
        if source.count("SDL3_SetFullscreenState( parms.fullScreen || SDL3_IsAndroidActivityWindow() );") != 1:
            raise SystemExit("Patched SDL3 legacy fullscreen-state write is missing or duplicated.")
        if source.count("SDL3_SetFullscreenState(parms.fullScreen || SDL3_IsAndroidActivityWindow());") != 1:
            raise SystemExit("Patched SDL3 strict fullscreen-state write is missing or duplicated.")
        return source

    size_calls = source.count("SDL_SetWindowSize(s_sdlWindow,")
    aspect_calls = source.count("SDL_SetWindowAspectRatio(s_sdlWindow,")
    if size_calls != 9 or aspect_calls != 3:
        raise SystemExit(
            "Pinned openQ4 SDL3 call-site contract changed: "
            f"window-size={size_calls}, aspect-ratio={aspect_calls}."
        )

    source = source.replace("SDL_SetWindowSize(s_sdlWindow,", "SDL3_SetWindowSizeCompat(")
    source = source.replace("SDL_SetWindowAspectRatio(s_sdlWindow,", "SDL3_SetWindowAspectRatioCompat(")

    source = replace_once(
        source,
        """static bool SDL3_UseAbsoluteWindowPlacement(void) {
\treturn !SDL3_IsNativeWaylandVideoDriver();
}""",
        """static bool SDL3_IsAndroidActivityWindow(void) {
#if defined(OPENQ4_SDL3_ANDROID_HOST)
\t// Android's Activity owns the native Surface. SDL's Android backend does
\t// not implement SetWindowPosition, SetWindowSize or window decorations.
\treturn true;
#else
\treturn false;
#endif
}

static bool SDL3_UseAbsoluteWindowPlacement(void) {
\treturn !SDL3_IsAndroidActivityWindow() && !SDL3_IsNativeWaylandVideoDriver();
}

static bool SDL3_SetWindowSizeCompat(int width, int height) {
\tif (!s_sdlWindow) {
\t\treturn false;
\t}
\t// The Android SurfaceView/Activity determines its own drawable extent.
\t// OAgin's Activity constrains that surface to the 16:9 game viewport.
\tif (SDL3_IsAndroidActivityWindow()) {
\t\treturn true;
\t}
\treturn SDL_SetWindowSize(s_sdlWindow, width, height);
}

static bool SDL3_SetWindowAspectRatioCompat(float minAspect, float maxAspect) {
\tif (!s_sdlWindow) {
\t\treturn false;
\t}
\t// SDL's generic aspect-ratio setter calls SetWindowSize, which Android
\t// does not implement. The Activity-owned Surface already has its aspect.
\tif (SDL3_IsAndroidActivityWindow()) {
\t\treturn true;
\t}
\treturn SDL_SetWindowAspectRatio(s_sdlWindow, minAspect, maxAspect);
}

static bool SDL3_SetWindowVisibilityCompat(bool visible) {
\tif (!s_sdlWindow) {
\t\treturn false;
\t}
\t// Android's Activity owns Surface visibility; SDL has no Show/Hide callback.
\tif (SDL3_IsAndroidActivityWindow()) {
\t\treturn true;
\t}
\treturn visible ? SDL_ShowWindow(s_sdlWindow) : SDL_HideWindow(s_sdlWindow);
}""",
        "install Android Activity window policy",
    )
    source = replace_once(
        source,
        """static bool SDL3_SetWindowBorderedCompat(bool bordered) {
\tconst bool borderless = (SDL_GetWindowFlags(s_sdlWindow) & SDL_WINDOW_BORDERLESS) != 0;
\treturn bordered != borderless || SDL_SetWindowBordered(s_sdlWindow, bordered);
}""",
        """static bool SDL3_SetWindowBorderedCompat(bool bordered) {
\tif (SDL3_IsAndroidActivityWindow()) {
\t\t// Android's Activity owns immersive/window decoration flags.
\t\treturn true;
\t}
\tconst bool borderless = (SDL_GetWindowFlags(s_sdlWindow) & SDL_WINDOW_BORDERLESS) != 0;
\treturn bordered != borderless || SDL_SetWindowBordered(s_sdlWindow, bordered);
}""",
        "make Android window decorations Activity-owned",
    )
    source = replace_once(
        source,
        """static bool SDL3_SetWindowPositionCompat(int frameX, int frameY, SDL_DisplayID display, bool centerOnWayland, const char *description) {
\tif (!s_sdlWindow) {
\t\treturn false;
\t}

\tif (SDL3_IsNativeWaylandVideoDriver()) {""",
        """static bool SDL3_SetWindowPositionCompat(int frameX, int frameY, SDL_DisplayID display, bool centerOnWayland, const char *description) {
\tif (!s_sdlWindow) {
\t\treturn false;
\t}

\tif (SDL3_IsAndroidActivityWindow()) {
\t\t// Android's Activity/SurfaceView is the native window manager.
\t\treturn true;
\t}

\tif (SDL3_IsNativeWaylandVideoDriver()) {""",
        "skip unsupported Android window placement",
    )
    source = replace_once(
        source,
        """static void SDL3_EnableWindowAspectSnapFromCurrentSize(void) {
\tif (!s_sdlWindow || win32.cdsFullscreen || r_borderless.GetBool()) {""",
        """static void SDL3_EnableWindowAspectSnapFromCurrentSize(void) {
\tif (!s_sdlWindow || SDL3_IsAndroidActivityWindow() || win32.cdsFullscreen || r_borderless.GetBool()) {""",
        "disable SDL aspect snapping on Activity-owned surface",
    )

    # The legacy startup path is deliberately best-effort, but it must not
    # issue SDL Show/Hide calls on Android's Activity-owned native window.
    source = replace_once(
        source,
        "if (!SDL_HideWindow(s_sdlWindow)) {",
        "if (!SDL3_SetWindowVisibilityCompat(false)) {",
        "route legacy startup hide through Android compatibility",
    )
    source = replace_once(
        source,
        "if (!SDL_ShowWindow(s_sdlWindow)) {",
        "if (!SDL3_SetWindowVisibilityCompat(true)) {",
        "route legacy startup show through Android compatibility",
    )

    source = replace_once(
        source,
        """\tconst renderWindowParms_t parms = request->parms;
\tif (parms.width < 320 || parms.width > 16384 || parms.height < 240 || parms.height > 16384 ||""",
        """\tconst renderWindowParms_t parms = request->parms;
\tconst bool androidActivityWindow = SDL3_IsAndroidActivityWindow();
\t// OAGIN_ANDROID_IGNORE_SAVED_DESKTOP_VISIBILITY_V1
\t// Hidden/maximized flags are saved desktop-window state, not commands for
\t// Android. The Activity and its SurfaceView own visibility and maximize.
\t// Ignore these fields while applying the remaining renderer settings.
\tif (parms.width < 320 || parms.width > 16384 || parms.height < 240 || parms.height > 16384 ||""",
        "ignore saved desktop visibility/maximization on Android",
    )
    # Match the semantic condition without depending on the upstream file's
    # indentation style; preserve the original diagnostic and body verbatim.
    source = replace_once(
        source,
        "if (request->restorePlacement && !SDL3_UseAbsoluteWindowPlacement())",
        "if (request->restorePlacement && !androidActivityWindow && !SDL3_UseAbsoluteWindowPlacement())",
        "let Android ignore saved desktop restore coordinates",
    )
    source = replace_once(
        source,
        """\tconst int targetWidth = borderless ? bounds.w : parms.width;
\tconst int targetHeight = borderless ? bounds.h : parms.height;""",
        """\tconst int targetWidth = androidActivityWindow ? before.logicalWidth : (borderless ? bounds.w : parms.width);
\tconst int targetHeight = androidActivityWindow ? before.logicalHeight : (borderless ? bounds.h : parms.height);""",
        "use actual Android Surface dimensions",
    )
    source = replace_once(
        source,
        """\tif (before.maximized || before.minimized) {
\t\tif (!SDL_RestoreWindow(s_sdlWindow) || !SDL_SyncWindow(s_sdlWindow))
\t\t\treturn SDL3_StrictWindowFailure("Cannot restore the previous window state",error,errorSize,true);
\t}""",
        """\tif (!androidActivityWindow && (before.maximized || before.minimized)) {
\t\tif (!SDL_RestoreWindow(s_sdlWindow) || !SDL_SyncWindow(s_sdlWindow))
\t\t\treturn SDL3_StrictWindowFailure("Cannot restore the previous window state",error,errorSize,true);
\t}""",
        "skip unsupported Android desktop restore state",
    )
    source = replace_once(
        source,
        """\tif (!SDL_SetWindowPosition(s_sdlWindow,x,y) && SDL3_UseAbsoluteWindowPlacement())
\t\treturn SDL3_StrictWindowFailure("Cannot place the window on the requested display",error,errorSize,true);""",
        """\tif (!androidActivityWindow && !SDL_SetWindowPosition(s_sdlWindow,x,y) && SDL3_UseAbsoluteWindowPlacement())
\t\treturn SDL3_StrictWindowFailure("Cannot place the window on the requested display",error,errorSize,true);""",
        "skip strict Android position call",
    )
    source = replace_once(
        source,
        """\tif (parms.hiddenWindow ? !SDL_HideWindow(s_sdlWindow) : !SDL_ShowWindow(s_sdlWindow))
\t\treturn SDL3_StrictWindowFailure("Cannot apply window visibility",error,errorSize,true);
\tif (request->maximized && !SDL_MaximizeWindow(s_sdlWindow))
\t\treturn SDL3_StrictWindowFailure("Cannot restore the maximized window state",error,errorSize,true);""",
        """\tif (!androidActivityWindow && !SDL3_SetWindowVisibilityCompat(!parms.hiddenWindow))
\t\treturn SDL3_StrictWindowFailure("Cannot apply window visibility",error,errorSize,true);
\tif (!androidActivityWindow && request->maximized && !SDL_MaximizeWindow(s_sdlWindow))
\t\treturn SDL3_StrictWindowFailure("Cannot restore the maximized window state",error,errorSize,true);""",
        "leave Android Activity visibility untouched during strict recovery",
    )
    source = replace_once(
        source,
        """\tif (actual.fullscreen != fullscreen || (fullscreen && actual.fullscreenDesktop != request->fullscreenDesktop) ||
\t\t(!fullscreen && actual.borderless != borderless) || actual.hidden != parms.hiddenWindow || actual.minimized || actual.maximized != request->maximized ||
\t\t(!span && actual.displayId != display))""",
        """\tif (actual.fullscreen != fullscreen || (fullscreen && actual.fullscreenDesktop != request->fullscreenDesktop) ||
\t\t(!fullscreen && !androidActivityWindow && actual.borderless != borderless) ||
\t\t(!androidActivityWindow && (actual.hidden != parms.hiddenWindow || actual.minimized || actual.maximized != request->maximized)) ||
\t\t(!span && actual.displayId != display))""",
        "validate only Android-observable Activity state",
    )
    source = replace_once(
        source,
        """\tif (!fullscreen && (actual.logicalWidth != targetWidth || actual.logicalHeight != targetHeight))""",
        """\tif (!fullscreen && !androidActivityWindow && (actual.logicalWidth != targetWidth || actual.logicalHeight != targetHeight))""",
        "skip Android desktop-window size comparison",
    )
    source = replace_once(
        source,
        """\tif (request->restorePlacement && (!actual.positionValid || actual.windowX != request->windowX || actual.windowY != request->windowY))""",
        """\tif (request->restorePlacement && !androidActivityWindow &&
\t\t(!actual.positionValid || actual.windowX != request->windowX || actual.windowY != request->windowY))""",
        "skip Android desktop restore-coordinate comparison",
    )

    # Android's Activity owns the actual immersive display mode. Keep SDL's
    # fullscreen bookkeeping aligned with that host, but never attempt PC-style
    # exclusive modes or a second native fullscreen transition on Android.
    fullscreen_calls = source.count("SDL_SetWindowFullscreen(s_sdlWindow,")
    fullscreen_mode_calls = source.count("SDL_SetWindowFullscreenMode(s_sdlWindow,")
    if fullscreen_calls != 5 or fullscreen_mode_calls != 7:
        raise SystemExit(
            "Pinned openQ4 fullscreen call-site contract changed: "
            f"fullscreen={fullscreen_calls}, fullscreen-mode={fullscreen_mode_calls}."
        )
    source = source.replace("SDL_SetWindowFullscreen(s_sdlWindow,", "SDL3_SetWindowFullscreenCompat(")
    source = source.replace("SDL_SetWindowFullscreenMode(s_sdlWindow,", "SDL3_SetWindowFullscreenModeCompat(")
    source = replace_once(
        source,
        """\tif (before.fullscreen) {
\t\tif (!SDL3_SetWindowFullscreenCompat(false) || !SDL_SyncWindow(s_sdlWindow))
\t\t\treturn SDL3_StrictWindowFailure("Cannot leave the previous fullscreen mode",error,errorSize,true);
\t}""",
        """\tif (!androidActivityWindow && before.fullscreen) {
\t\tif (!SDL3_SetWindowFullscreenCompat(false) || !SDL_SyncWindow(s_sdlWindow))
\t\t\treturn SDL3_StrictWindowFailure("Cannot leave the previous fullscreen mode",error,errorSize,true);
\t}""",
        "do not exit Activity-owned Android fullscreen before settings apply",
    )

    source = replace_once(
        source,
        """static bool SDL3_SetWindowVisibilityCompat(bool visible) {
\tif (!s_sdlWindow) {
\t\treturn false;
\t}
\t// Android's Activity owns Surface visibility; SDL has no Show/Hide callback.
\tif (SDL3_IsAndroidActivityWindow()) {
\t\treturn true;
\t}
\treturn visible ? SDL_ShowWindow(s_sdlWindow) : SDL_HideWindow(s_sdlWindow);
}""",
        """static bool SDL3_SetWindowVisibilityCompat(bool visible) {
\tif (!s_sdlWindow) {
\t\treturn false;
\t}
\t// Android's Activity owns Surface visibility; SDL has no Show/Hide callback.
\tif (SDL3_IsAndroidActivityWindow()) {
\t\treturn true;
\t}
\treturn visible ? SDL_ShowWindow(s_sdlWindow) : SDL_HideWindow(s_sdlWindow);
}

static bool SDL3_SetWindowFullscreenCompat(bool fullscreen) {
\tif (!s_sdlWindow) return false;
\t// Android's immersive Activity owns fullscreen state. Do not request a
\t// second fullscreen transition from SDL's Activity-owned native window.
\tif (SDL3_IsAndroidActivityWindow()) return true;
\treturn SDL_SetWindowFullscreen(s_sdlWindow, fullscreen);
}

static bool SDL3_SetWindowFullscreenModeCompat(const SDL_DisplayMode *mode) {
\tif (!s_sdlWindow) return false;
\t// Android has no PC-style exclusive display modes in this host contract.
\tif (SDL3_IsAndroidActivityWindow()) return true;
\treturn SDL_SetWindowFullscreenMode(s_sdlWindow, mode);
}""",
        "install Android fullscreen compatibility helpers",
    )
    source = replace_once(
        source,
        """\tstate.fullscreen = (flags & SDL_WINDOW_FULLSCREEN) != 0;
\tstate.fullscreenDesktop = state.fullscreen && SDL_GetWindowFullscreenMode(s_sdlWindow) == NULL;""",
        """\tstate.fullscreen = SDL3_IsAndroidActivityWindow() || (flags & SDL_WINDOW_FULLSCREEN) != 0;
\tstate.fullscreenDesktop = SDL3_IsAndroidActivityWindow() ||
\t\t(state.fullscreen && SDL_GetWindowFullscreenMode(s_sdlWindow) == NULL);""",
        "report Activity-owned fullscreen in strict window state",
    )
    source = replace_once(
        source,
        """\tif (parms.width < 320 || parms.width > 16384 || parms.height < 240 || parms.height > 16384 ||
\t\tparms.displayHz < 0 || parms.displayHz > 1000 || (!request->displayId && request->displayIndex < -1) ||
\t\t(parms.hiddenWindow && (parms.fullScreen || parms.borderless)))""",
        """\tif (parms.width < 320 || parms.width > 16384 || parms.height < 240 || parms.height > 16384 ||
\t\tparms.displayHz < 0 || parms.displayHz > 1000 || (!request->displayId && request->displayIndex < -1) ||
\t\t(parms.hiddenWindow && !androidActivityWindow && (parms.fullScreen || parms.borderless)))""",
        "ignore stale Android hidden desktop-window state",
    )
    source = replace_once(
        source,
        """\tconst bool spannedDesktop = parms.fullScreen && request->fullscreenDesktop && request->spanDisplays;
\tconst bool borderless = (!parms.fullScreen && parms.borderless) || spannedDesktop;
\tconst bool span = borderless && request->spanDisplays;""",
        """\tconst bool spannedDesktop = !androidActivityWindow && parms.fullScreen && request->fullscreenDesktop && request->spanDisplays;
\tconst bool borderless = !androidActivityWindow && ((!parms.fullScreen && parms.borderless) || spannedDesktop);
\tconst bool span = !androidActivityWindow && borderless && request->spanDisplays;""",
        "ignore Android desktop windowed/borderless/span modes",
    )
    source = replace_once(
        source,
        """\tconst bool exclusive = parms.fullScreen && !request->fullscreenDesktop;""",
        """\tconst bool exclusive = !androidActivityWindow && parms.fullScreen && !request->fullscreenDesktop;""",
        "disable Android exclusive display modes",
    )
    source = replace_once(
        source,
        """\tconst bool desktopFullscreen = parms.fullScreen && request->fullscreenDesktop && !span;""",
        """\tconst bool desktopFullscreen = !androidActivityWindow && parms.fullScreen && request->fullscreenDesktop && !span;""",
        "disable Android SDL desktop fullscreen readback",
    )
    source = replace_once(
        source,
        """\tconst bool fullscreen = parms.fullScreen && !spannedDesktop;
\tif (actual.fullscreen != fullscreen || (fullscreen && actual.fullscreenDesktop != request->fullscreenDesktop) ||""",
        """\tconst bool fullscreen = androidActivityWindow || (parms.fullScreen && !spannedDesktop);
\tif (actual.fullscreen != fullscreen || (fullscreen && actual.fullscreenDesktop != (androidActivityWindow || request->fullscreenDesktop)) ||""",
        "validate the Activity-owned fullscreen state",
    )
    # Patch legacy startup and strict settings recovery independently because the
    # pinned v0.15.0 source uses different whitespace at those two call sites.
    source = patch_fullscreen_state_assignments(source)

    if source.count("SDL_SetWindowSize(s_sdlWindow,") != 1:
        raise SystemExit("Android SDL3 patch left unexpected direct SDL_SetWindowSize call sites.")
    if source.count("SDL_SetWindowAspectRatio(s_sdlWindow,") != 1:
        raise SystemExit("Android SDL3 patch left unexpected direct SDL_SetWindowAspectRatio call sites.")
    if "Cannot place the window on the requested display" not in source:
        raise SystemExit("Strict display-position diagnostic unexpectedly disappeared.")
    return source


def transform_strict_test(source: str) -> str:
    if "static void AndroidActivitySurface()" in source:
        required = (
            "static bool wayland=false,androidActivityWindow=false",
            "Android Activity Surface: position/size/borders/visibility stay Activity-owned",
            "SDL3_SetWindowVisibilityCompat(bool visible)",
            "SDL3_SetWindowFullscreenCompat(bool fullscreen)",
            "SDL3_SetWindowFullscreenModeCompat(const SDL_DisplayMode *mode)",
            "!androidActivityWindow && before.fullscreen",
            "auto baseline=Applied(Request());",
            "assert(hidden.hidden==baseline.hidden);",
            "assert(maximized.maximized==baseline.maximized);",
        )
        for item in required:
            if item not in source:
                raise SystemExit(f"Partially patched strict-window test: missing {item!r}.")
        return source

    source = replace_once(
        source,
        "static bool wayland=false,emulatedModes=false,s_screenParmTransitionActive=false,s_windowAspectSnapActive=false;",
        "static bool wayland=false,androidActivityWindow=false,emulatedModes=false,s_screenParmTransitionActive=false,s_windowAspectSnapActive=false;",
        "add Android strict harness state",
    )
    source = replace_once(
        source,
        """static bool SDL3_UseAbsoluteWindowPlacement() { return !wayland; }
static bool SDL3_IsNativeWaylandVideoDriver() { return wayland; }""",
        """static bool SDL3_IsAndroidActivityWindow() { return androidActivityWindow; }
static bool SDL3_UseAbsoluteWindowPlacement() { return !androidActivityWindow && !wayland; }
static bool SDL3_IsNativeWaylandVideoDriver() { return wayland; }""",
        "model Android platform capabilities in strict harness",
    )
    source = replace_once(
        source,
        "wayland=emulatedModes=noModes=noCurrentMode=noDesktopMode=silentSize=silentFullscreen=silentBorder=silentMove=failQueryAfterMutation=noBorders=false;",
        "wayland=androidActivityWindow=emulatedModes=noModes=noCurrentMode=noDesktopMode=silentSize=silentFullscreen=silentBorder=silentMove=failQueryAfterMutation=noBorders=false;",
        "reset Activity capability in harness",
    )
    android_test = """static void AndroidActivitySurface() {
    // Every operation SDL's Android video driver does not implement must be
    // absent from strict recovery. The existing Activity Surface dimensions
    // remain authoritative even when stale saved desktop dimensions differ.
    for(const char* fail:{"position","size","border","show"}) {
        Reset();androidActivityWindow=true;noBorders=true;failure=fail;
        auto request=Request();request.parms.borderless=true;
        const int originalWidth=window.w,originalHeight=window.h;
        auto output=Applied(request);
        assert(output.logicalWidth==originalWidth && output.logicalHeight==originalHeight);
        assert(output.displayId==window.display && !output.positionValid && !output.borderless);
        assert(window.w==originalWidth && window.h==originalHeight);
    }
    Reset();androidActivityWindow=true;auto request=Request();request.restorePlacement=true;
    auto restored=Applied(request);
    assert(!restored.positionValid && restored.logicalWidth==window.w && restored.logicalHeight==window.h);
    Reset();androidActivityWindow=true;request=Request();
    auto baselineHidden=Applied(request);
    request=Request();request.parms.hiddenWindow=true;
    auto hidden=Applied(request);
    assert(hidden.hidden==baselineHidden.hidden);
    assert(hidden.maximized==baselineHidden.maximized);
    assert(hidden.minimized==baselineHidden.minimized);
    assert(hidden.logicalWidth==baselineHidden.logicalWidth && hidden.logicalHeight==baselineHidden.logicalHeight);
    Reset();androidActivityWindow=true;request=Request();
    auto baselineMaximized=Applied(request);
    request=Request();request.maximized=true;
    auto maximized=Applied(request);
    assert(maximized.hidden==baselineMaximized.hidden);
    assert(maximized.maximized==baselineMaximized.maximized);
    assert(maximized.minimized==baselineMaximized.minimized);
    assert(maximized.logicalWidth==baselineMaximized.logicalWidth && maximized.logicalHeight==baselineMaximized.logicalHeight);
    std::puts("strict SDL Android Activity Surface: saved hidden/maximized requests do not mutate Activity-owned window state or dimensions passed");
}
"""
    android_display_test = """static void AndroidActivityDisplayModes() {
    // Android is always presented through the Activity's immersive Surface.
    // Saved desktop window sizes, fullscreen flags and exclusive display modes
    // must not reach SDL or resize the Activity-owned native-aspect Surface.
    for (bool fullscreen : {false,true}) {
        for (bool fullscreenDesktop : {false,true}) {
            Reset();androidActivityWindow=true;
            window.w=1280;window.h=720;
            window.flags|=SDL_WINDOW_HIDDEN|SDL_WINDOW_MAXIMIZED;
            auto androidRequest=Request();
            androidRequest.parms.width=800;androidRequest.parms.height=600;
            androidRequest.parms.displayHz=60;
            androidRequest.parms.fullScreen=fullscreen;
            androidRequest.parms.hiddenWindow=true;
            androidRequest.parms.borderless=true;
            androidRequest.fullscreenDesktop=fullscreenDesktop;
            androidRequest.spanDisplays=true;
            androidRequest.maximized=true;
            const auto initialFlags=window.flags;
            const int initialWidth=window.w,initialHeight=window.h;
            auto output=Applied(androidRequest);
            assert(output.fullscreen && output.fullscreenDesktop);
            assert(output.logicalWidth==initialWidth && output.logicalHeight==initialHeight);
            assert(output.pixelWidth==initialWidth && output.pixelHeight==initialHeight);
            assert(window.flags==initialFlags && window.w==initialWidth && window.h==initialHeight);
            assert(mutations==1);
            assert(win32.cdsFullscreen && engineWindowState.isFullscreen);
        }
    }
    Reset();androidActivityWindow=true;auto androidRequest=Request();
    renderWindowState_t actual={};
    assert(SDL3_WindowServices_QueryWindowState(&actual));
    assert(actual.fullscreen && actual.fullscreenDesktop);
    std::puts("strict SDL Android display policy: requested desktop modes are ignored; Activity fullscreen and native-aspect Surface remain authoritative passed");
}
"""
    # Both functions are called from main(); inject both definitions before
    # Failures() so the standalone C++ harness cannot reference a missing test.
    source = replace_once(
        source,
        "static void Failures() {",
        android_test + android_display_test + "static void Failures() {",
        "add Android Activity Surface and display-mode regressions",
    )
    source = replace_once(
        source,
        "int main() { Query();Preflight();Success();Failures();WaylandEmulation();VideoLifetime();FocusRequest();assert(allocations==0); }",
        "int main() { Query();Preflight();Success();AndroidActivitySurface();AndroidActivityDisplayModes();Failures();WaylandEmulation();VideoLifetime();FocusRequest();assert(allocations==0); }",
        "run Android Activity strict regression",
    )
    source = replace_once(
        source,
        """        'static bool SDL3_SetWindowBorderedCompat(',
""",
        """        'static bool SDL3_SetWindowBorderedCompat(',
        'static bool SDL3_SetWindowFullscreenCompat(bool fullscreen) {',
        'static bool SDL3_SetWindowFullscreenModeCompat(const SDL_DisplayMode *mode) {',
        'static bool SDL3_SetWindowSizeCompat(int width, int height) {',
        'static bool SDL3_SetWindowAspectRatioCompat(float minAspect, float maxAspect) {',
        'static bool SDL3_SetWindowVisibilityCompat(bool visible) {',
""",
        "compile production Android compatibility helpers in strict harness",
    )
    return source


def patch_multidisplay_fullscreen_assertions(source: str) -> str:
    """Replace raw SDL fullscreen assertions with the Activity-aware wrappers."""
    assertions = (
        (
            'require(screen_parms, "SDL_SetWindowFullscreenMode(s_sdlWindow, NULL)", "desktop fullscreen mode")',
            'require(screen_parms, "SDL3_SetWindowFullscreenModeCompat( NULL)", "desktop fullscreen mode")',
            "fullscreen-mode assertion",
        ),
        (
            'require(screen_parms, "SDL_SetWindowFullscreen(s_sdlWindow, true)", "fullscreen transition")',
            'require(screen_parms, "SDL3_SetWindowFullscreenCompat( true)", "fullscreen transition")',
            "fullscreen-entry assertion",
        ),
        (
            'require(leave_fullscreen, "SDL_SetWindowFullscreen(s_sdlWindow, false)", "fullscreen exit")',
            'require(leave_fullscreen, "SDL3_SetWindowFullscreenCompat( false)", "fullscreen exit")',
            "fullscreen-exit assertion",
        ),
    )
    for old, new, label in assertions:
        old_count = source.count(old)
        new_count = source.count(new)
        if old_count == 1 and new_count == 0:
            source = source.replace(old, new, 1)
        elif old_count == 0 and new_count == 1:
            continue
        else:
            raise SystemExit(
                f"Unexpected SDL multi-display {label} state: old={old_count}, new={new_count}; expected exactly one form."
            )
    return source


def patch_multidisplay_visibility_assertion(source: str) -> str:
    """Align the pinned SDL multi-display contract test with patched wrappers."""
    legacy = (
        'require_before(screen_parms, "SDL_SetWindowFullscreen(s_sdlWindow, true)", '
        '"SDL_ShowWindow(s_sdlWindow)", '
        '"fullscreen startup shows window only after mode transition")'
    )
    compatible = (
        'require_before(screen_parms, "SDL3_SetWindowFullscreenCompat( true)", '
        '"SDL3_SetWindowVisibilityCompat(true)", '
        '"fullscreen startup routes visibility through platform compatibility after mode transition")'
    )
    if compatible in source:
        if legacy in source:
            raise SystemExit("Patched SDL3 test contains both legacy and Activity-aware visibility assertions.")
        return source
    return replace_once(
        source,
        legacy,
        compatible,
        "align fullscreen visibility ordering assertion with Android compatibility helper",
    )


def transform_multidisplay_test(source: str) -> str:
    source = patch_multidisplay_fullscreen_assertions(source)
    source = patch_multidisplay_visibility_assertion(source)

    # Upstream wraps this assertion across lines, but whitespace/indentation
    # has changed between revisions. Match the semantic call with a bounded
    # whitespace-tolerant expression rather than a formatting-sensitive anchor.
    import re

    legacy_splash_pattern = re.compile(
        r'require_before\(screen_parms,\s*"SDL_ShowWindow\(s_sdlWindow\)",\s*'
        r'"Sys_KeepSplashAboveWindow\(SDL3_NativeWindowForSplash\(\)\);",\s*'
        r'"splash is stacked above the shown render window"\)'
    )
    compatible_splash_assertion = (
        'require_before(screen_parms, "SDL3_SetWindowVisibilityCompat(true)", '
        '"Sys_KeepSplashAboveWindow(SDL3_NativeWindowForSplash());", '
        '"splash is stacked above the Activity-aware visible render window")'
    )
    if compatible_splash_assertion in source:
        if legacy_splash_pattern.search(source):
            raise SystemExit("Patched SDL3 test contains both legacy and Activity-aware splash assertions.")
    else:
        source, splash_replacements = legacy_splash_pattern.subn(
            lambda _match: compatible_splash_assertion,
            source,
            count=1,
        )
        if splash_replacements != 1:
            raise SystemExit(
                "align splash stacking assertion with Android visibility compatibility helper: "
                f"expected exactly one semantic source anchor, found {splash_replacements}."
            )

    required_fullscreen_assertions = (
        'require(screen_parms, "SDL3_SetWindowFullscreenModeCompat( NULL)", "desktop fullscreen mode")',
        'require(screen_parms, "SDL3_SetWindowFullscreenCompat( true)", "fullscreen transition")',
        'require(leave_fullscreen, "SDL3_SetWindowFullscreenCompat( false)", "fullscreen exit")',
    )
    for assertion in required_fullscreen_assertions:
        if source.count(assertion) != 1:
            raise SystemExit(f"SDL multi-display test must contain exactly one Activity-aware fullscreen assertion: {assertion!r}")
    if 'require(screen_parms, "SDL_SetWindowFullscreenMode(s_sdlWindow, NULL)"' in source:
        raise SystemExit("Legacy raw SDL fullscreen-mode assertion remains in the patched multi-display test.")
    if 'require(screen_parms, "SDL_SetWindowFullscreen(s_sdlWindow, true)"' in source:
        raise SystemExit("Legacy raw SDL fullscreen-entry assertion remains in the patched multi-display test.")
    if 'require(leave_fullscreen, "SDL_SetWindowFullscreen(s_sdlWindow, false)"' in source:
        raise SystemExit("Legacy raw SDL fullscreen-exit assertion remains in the patched multi-display test.")

    if "Android Activity-owned SDL window detection" in source:
        return source
    anchor = '    require(position_compat, "SDL3_IsNativeWaylandVideoDriver()", "Wayland-aware window placement")\n'
    checks = """    android_window = function_body(source, "static bool SDL3_IsAndroidActivityWindow(void) {")
    absolute_placement = function_body(source, "static bool SDL3_UseAbsoluteWindowPlacement(void) {")
    size_compat = function_body(source, "static bool SDL3_SetWindowSizeCompat(int width, int height) {")
    aspect_compat = function_body(source, "static bool SDL3_SetWindowAspectRatioCompat(float minAspect, float maxAspect) {")
    visibility_compat = function_body(source, "static bool SDL3_SetWindowVisibilityCompat(bool visible) {")
    strict_apply = function_body(source, "static bool SDL3_WindowServices_ApplyScreenParmsStrict(")
    require(android_window, "OPENQ4_SDL3_ANDROID_HOST", "Android Activity-owned SDL window detection")
    require(absolute_placement, "!SDL3_IsAndroidActivityWindow()", "Android is not an absolute-positioned desktop window")
    require(size_compat, "SDL3_IsAndroidActivityWindow()", "Activity-owned native surface sizing")
    require(aspect_compat, "SDL3_IsAndroidActivityWindow()", "Activity-owned native surface aspect ratio")
    require(visibility_compat, "SDL3_IsAndroidActivityWindow()", "Activity-owned native surface visibility")
    require(position_compat, "if (SDL3_IsAndroidActivityWindow())", "skip unsupported Android SDL position API")
    require(strict_apply, "androidActivityWindow ? before.logicalWidth", "Android strict recovery uses actual surface width")
    require(strict_apply, "androidActivityWindow ? before.logicalHeight", "Android strict recovery uses actual surface height")
    require(strict_apply, "!androidActivityWindow && !SDL_SetWindowPosition", "Android strict recovery skips position API")
    require(strict_apply, "!androidActivityWindow && !SDL3_SetWindowVisibilityCompat", "Android strict recovery skips visibility API")
"""
    return replace_once(source, anchor, checks + anchor, "add Android SDL3 source-contract assertions")


def patch_source_tree(root: Path) -> None:
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise SystemExit(f"openQ4 source root is not a directory: {root}")
    backend_path = root / BACKEND_RELATIVE
    strict_path = root / STRICT_TEST_RELATIVE
    multidisplay_path = root / MULTIDISPLAY_TEST_RELATIVE
    for path in (backend_path, strict_path, multidisplay_path):
        if not path.is_file():
            raise SystemExit(f"Pinned openQ4 source file is missing: {path}")

    backend_original = backend_path.read_text(encoding="utf-8")
    strict_original = strict_path.read_text(encoding="utf-8")
    multidisplay_original = multidisplay_path.read_text(encoding="utf-8")

    backend = transform_backend(backend_original)
    strict = transform_strict_test(strict_original)
    multidisplay = transform_multidisplay_test(multidisplay_original)

    if "SDL_SetWindowSize(s_sdlWindow," not in backend or "return SDL_SetWindowSize(s_sdlWindow, width, height);" not in backend:
        raise SystemExit("Android SDL3 size compatibility wrapper is incomplete.")
    if "return SDL_SetWindowAspectRatio(s_sdlWindow, minAspect, maxAspect);" not in backend:
        raise SystemExit("Android SDL3 aspect compatibility wrapper is incomplete.")
    if "return visible ? SDL_ShowWindow(s_sdlWindow) : SDL_HideWindow(s_sdlWindow);" not in backend:
        raise SystemExit("Android SDL3 visibility compatibility wrapper is incomplete.")
    if "OAGIN_ANDROID_IGNORE_SAVED_DESKTOP_VISIBILITY_V1" not in backend:
        raise SystemExit("Android saved desktop visibility/maximization policy is missing.")
    if "Android Activity owns window visibility and maximization" in backend:
        raise SystemExit("Obsolete fatal rejection of saved Android hidden/maximized state remains.")
    if backend.count("if (!androidActivityWindow && request->maximized && !SDL_MaximizeWindow(s_sdlWindow))") != 1:
        raise SystemExit("Android strict recovery must skip the saved desktop maximize request exactly once.")
    if "if (request->maximized && !SDL_MaximizeWindow(s_sdlWindow))" in backend:
        raise SystemExit("Unguarded SDL maximize request remains in the Android strict recovery path.")

    # Only write after all three transformations and all postconditions passed.
    for path, before, after in (
        (backend_path, backend_original, backend),
        (strict_path, strict_original, strict),
        (multidisplay_path, multidisplay_original, multidisplay),
    ):
        if after != before:
            path.write_text(after, encoding="utf-8")

    print(f"PASS: {PATCH_ID} applied to the pinned openQ4 SDL3 backend and regression tests.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Pinned openQ4 source checkout")
    args = parser.parse_args()
    patch_source_tree(args.source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
