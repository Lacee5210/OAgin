#!/usr/bin/env python3
"""Route Android finger taps independently of desktop mouse visibility and trace native click delivery."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

PATCH_ID = "android-touch-menu-pointer-v2"
BACKEND = Path("src/sys/sdl3/sdl3_backend.cpp")
RETAINED_UI = Path("src/ui/RetainedUI.cpp")
MARKER = "// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V2"
LEGACY_MARKER = "// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V1"
LOG_MARKER = "// OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V2"
LOG_TEXT = "OAGIN_TOUCH_ROUTE_V2"
RETAINED_LOG_MARKER = "OAGIN_TOUCH_RETAINED_INPUT_V1"
MOUSE_SIGNATURE = "static bool SDL3_ShouldRouteMenuMouse(void) {"
TOUCH_SIGNATURE = "static bool SDL3_ShouldRouteMenuTouch(void) {"
LOG_SIGNATURE = "static void SDL3_LogAndroidTouchRoute("
FINGER_SIGNATURE = "static void SDL3_HandleFingerEvent(const SDL_TouchFingerEvent &event, int eventTime) {"

MOUSE_ROUTE = re.compile(r"SDL3_ShouldRouteMenuMouse\(\)\s*&&\s*SDL3_SetRoutedCursorFromWindowPosition")
TOUCH_ROUTE = re.compile(r"(?:SDL3_ShouldRouteMenuTouch\(\)|touchRoute)\s*&&\s*SDL3_SetRoutedCursorFromWindowPosition")
ROUTE_LINE = re.compile(
    r"(?m)^(?P<indent>[ \t]*)const bool routed = "
    r"(?:SDL3_ShouldRouteMenuMouse\(\)|SDL3_ShouldRouteMenuTouch\(\))\s*&&\s*"
    r"(?P<call>SDL3_SetRoutedCursorFromWindowPosition\([^;\n]+\));[ \t]*$"
)

TOUCH_HELPER = r"""

static bool SDL3_ShouldRouteMenuTouch(void) {
	// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V2
	// Android's visible SurfaceView is the visibility authority for native
	// finger events. SDL_WINDOW_HIDDEN is a desktop window-management state
	// and must not suppress touches delivered by the live Android SurfaceView.
	if (!s_sdlWindow) {
		return false;
	}
#if !defined(__ANDROID__)
	if (SDL_GetWindowFlags(s_sdlWindow) & SDL_WINDOW_HIDDEN) {
		return false;
	}
#endif
	if (SDL3_IsLoadingOrInitScreen()) {
		return false;
	}
	return (session != NULL && session->IsGUIActive()) || (console != NULL && console->Active());
}
"""

LOG_HELPER = r"""

static void SDL3_LogAndroidTouchRoute(const char *stage, const SDL_TouchFingerEvent &event,
		bool predicate, bool routed, float windowX, float windowY) {
	// OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V2
#if defined(__ANDROID__)
	if (event.type != SDL_EVENT_FINGER_DOWN && event.type != SDL_EVENT_FINGER_UP &&
			event.type != SDL_EVENT_FINGER_CANCELED) {
		return;
	}
	if (common == NULL) {
		return;
	}
	const SDL_WindowFlags flags = s_sdlWindow ? SDL_GetWindowFlags(s_sdlWindow) : 0;
	const SDL_WindowID activeWindow = s_sdlWindow ? SDL_GetWindowID(s_sdlWindow) : 0;
	common->Printf(
			"OAGIN_TOUCH_ROUTE_V2 stage=%s event=%u touch=%lld finger=%lld "
			"eventWindow=%u activeWindow=%u flags=0x%x hidden=%d "
			"touchCvar=%d mouseCvar=%d gui=%d retained=%d console=%d loading=%d "
			"predicate=%d routed=%d normalized=%.4f,%.4f windowPoint=%.1f,%.1f\n",
			stage, static_cast<unsigned int>(event.type),
			static_cast<long long>(event.touchID), static_cast<long long>(event.fingerID),
			static_cast<unsigned int>(event.windowID), static_cast<unsigned int>(activeWindow),
			static_cast<unsigned int>(flags), (flags & SDL_WINDOW_HIDDEN) != 0,
			in_touchscreen.GetBool(), win32.in_mouse.GetBool(),
			session != NULL && session->IsGUIActive(), RetainedUI_IsOpen(),
			console != NULL && console->Active(), SDL3_IsLoadingOrInitScreen(),
			predicate, routed, event.x, event.y, windowX, windowY);
#else
	(void)stage; (void)event; (void)predicate; (void)routed; (void)windowX; (void)windowY;
#endif
}
"""

RETAINED_ANCHOR = "\tif (!RetainedUI_IsOpen() || !runtime) return transport;"
RETAINED_INSERTION = r"""#if defined(__ANDROID__)
	if (transport && decoded.kind == retainedUIInput_t::KEY && decoded.key == K_MOUSE1 && common != NULL) {
		common->Printf(
				"OAGIN_TOUCH_RETAINED_INPUT_V1 down=%d source=%d generation=%u eventGeneration=%u "
				"ready=%d focused=%d suspended=%d resourceSuspended=%d open=%d runtime=%d\n",
				decoded.down, decoded.source, inputGeneration,
				static_cast<unsigned int>(event->evValue), ready,
				inputFocused, inputSuspended, inputResourceSuspended,
				RetainedUI_IsOpen(), runtime != NULL);
	}
#endif
"""


def function_span(source: str, signature: str) -> tuple[int, int]:
    start = source.find(signature)
    if start < 0 or source.find(signature, start + len(signature)) >= 0:
        raise ValueError(f"Expected exactly one function signature: {signature}")
    opening = source.find("{", start)
    if opening < 0:
        raise ValueError(f"Function body is missing: {signature}")
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return start, index + 1
    raise ValueError(f"Unclosed function body: {signature}")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ValueError(f"Expected exactly one {label}; found {count}.")
    return source.replace(old, new, 1)


def instrument_finger_handler(source: str) -> str:
    start, end = function_span(source, FINGER_SIGNATURE)
    finger = source[start:end]

    finger = replace_once(
        finger,
        """\tif (!in_touchscreen.GetBool() || !s_sdlWindow) {
\t\treturn;
\t}""",
        """\tif (!in_touchscreen.GetBool() || !s_sdlWindow) {
\t\tSDL3_LogAndroidTouchRoute("entry-rejected", event, false, false, -1.0f, -1.0f);
\t\treturn;
\t}""",
        "touch entry gate",
    )
    finger = replace_once(
        finger,
        """\tif (event.windowID != 0 && windowId != 0 && event.windowID != windowId) {
\t\treturn;
\t}""",
        """\tif (event.windowID != 0 && windowId != 0 && event.windowID != windowId) {
\t\tSDL3_LogAndroidTouchRoute("window-mismatch", event, false, false, -1.0f, -1.0f);
\t\treturn;
\t}""",
        "touch window-ID rejection",
    )
    finger = replace_once(
        finger,
        """\tif (AndroidTouchControls_HandleFinger(phase, static_cast<long long>(event.touchID),
\t\t\tstatic_cast<long long>(event.fingerID), event.x, event.y)) return;""",
        """\tif (AndroidTouchControls_HandleFinger(phase, static_cast<long long>(event.touchID),
\t\t\tstatic_cast<long long>(event.fingerID), event.x, event.y)) {
\t\tSDL3_LogAndroidTouchRoute("gameplay-consumed", event, false, false, -1.0f, -1.0f);
\t\treturn;
\t}""",
        "gameplay touch-control ownership branch",
    )
    finger = replace_once(
        finger,
        """\t\tif (s_touchscreenFingerActive) {
\t\t\treturn;
\t\t}""",
        """\t\tif (s_touchscreenFingerActive) {
\t\t\tSDL3_LogAndroidTouchRoute("another-finger-active", event, false, false, -1.0f, -1.0f);
\t\t\treturn;
\t\t}""",
        "second-finger ownership guard",
    )
    finger = replace_once(
        finger,
        """\t} else if (!s_touchscreenFingerActive || event.fingerID != s_touchscreenFingerId || event.touchID != s_touchscreenDeviceId) {
\t\treturn;
\t}""",
        """\t} else if (!s_touchscreenFingerActive || event.fingerID != s_touchscreenFingerId || event.touchID != s_touchscreenDeviceId) {
\t\tSDL3_LogAndroidTouchRoute("finger-owner-mismatch", event, false, false, -1.0f, -1.0f);
\t\treturn;
\t}""",
        "finger owner validation",
    )

    route_match = ROUTE_LINE.search(finger)
    if route_match is None or len(list(ROUTE_LINE.finditer(finger))) != 1:
        raise ValueError("Expected exactly one native menu-touch cursor routing line.")
    indent = route_match.group("indent")
    call = route_match.group("call")
    replacement = (
        f"{indent}const bool touchRoute = SDL3_ShouldRouteMenuTouch();\n"
        f"{indent}const bool routed = touchRoute && {call};\n"
        f'{indent}SDL3_LogAndroidTouchRoute("route", event, touchRoute, routed, windowMouseX, windowMouseY);'
    )
    finger = ROUTE_LINE.sub(lambda _match: replacement, finger, count=1)

    finger = replace_once(
        finger,
        """\t\tif (routed || acceptsLoadingInput || (up && wasPressed)) {
\t\t\tSDL3_QueueMouseButtonEvent(K_MOUSE1, down, eventTime, routed);
\t\t}""",
        """\t\tbool clickQueued = false;
\t\tif (routed || acceptsLoadingInput || (up && wasPressed)) {
\t\t\tSDL3_QueueMouseButtonEvent(K_MOUSE1, down, eventTime, routed);
\t\t\tclickQueued = true;
\t\t}
\t\tif (down || up) {
\t\t\tSDL3_LogAndroidTouchRoute(clickQueued ? "click-queued" : "click-suppressed",
\t\t\t\t\tevent, touchRoute, routed, windowMouseX, windowMouseY);
\t\t}""",
        "native mouse-button enqueue branch",
    )

    return source[:start] + finger + source[end:]


def transform_backend(source: str) -> str:
    if MARKER in source:
        touch_start, touch_end = function_span(source, TOUCH_SIGNATURE)
        finger_start, finger_end = function_span(source, FINGER_SIGNATURE)
        log_start, log_end = function_span(source, LOG_SIGNATURE)
        mouse_start, mouse_end = function_span(source, MOUSE_SIGNATURE)
        touch = source[touch_start:touch_end]
        finger = source[finger_start:finger_end]
        mouse = source[mouse_start:mouse_end]
        if "!win32.in_mouse.GetBool()" not in mouse:
            raise ValueError("The physical mouse route must remain unchanged.")
        if MARKER not in touch or "in_mouse.GetBool()" in touch:
            raise ValueError("The Android touch predicate is incomplete or coupled to the mouse preference.")
        if "#if !defined(__ANDROID__)" not in touch or "SDL3_IsLoadingOrInitScreen()" not in touch:
            raise ValueError("The Android-specific hidden-window policy or loading guard is missing.")
        if len(TOUCH_ROUTE.findall(finger)) != 1 or "SDL3_ShouldRouteMenuMouse()" in finger:
            raise ValueError("The finger handler does not use the dedicated Android touch route.")
        if LOG_MARKER not in source[log_start:log_end]:
            raise ValueError("The native touch-route diagnostic helper is incomplete.")
        for stage in ('"route"', '"click-queued"', '"click-suppressed"'):
            if stage not in finger:
                raise ValueError(f"Missing native touch-route diagnostic stage: {stage}")
        return source

    mouse_start, mouse_end = function_span(source, MOUSE_SIGNATURE)
    if LEGACY_MARKER in source:
        legacy_start, legacy_end = function_span(source, TOUCH_SIGNATURE)
        source = source[:legacy_start] + source[legacy_end:]
        mouse_start, mouse_end = function_span(source, MOUSE_SIGNATURE)
        finger_start, finger_end = function_span(source, FINGER_SIGNATURE)
        finger = source[finger_start:finger_end]
        if len(TOUCH_ROUTE.findall(finger)) != 1:
            raise ValueError("The previous Android touch route cannot be upgraded safely.")
    else:
        if TOUCH_SIGNATURE in source or LOG_SIGNATURE in source:
            raise ValueError("An unrecognized prior touch-route patch is present.")
        finger_start, finger_end = function_span(source, FINGER_SIGNATURE)
        finger = source[finger_start:finger_end]
        if len(MOUSE_ROUTE.findall(finger)) != 1:
            raise ValueError("Expected exactly one menu-finger route using SDL3_ShouldRouteMenuMouse().")
        finger, replacements = MOUSE_ROUTE.subn(
            "SDL3_ShouldRouteMenuTouch() && SDL3_SetRoutedCursorFromWindowPosition",
            finger,
            count=1,
        )
        if replacements != 1:
            raise ValueError("The dedicated Android touch menu route could not be installed.")
        source = source[:finger_start] + finger + source[finger_end:]

    _, mouse_end = function_span(source, MOUSE_SIGNATURE)
    source = source[:mouse_end] + TOUCH_HELPER + LOG_HELPER + source[mouse_end:]
    return instrument_finger_handler(source)


def transform_retained_ui(source: str) -> str:
    if RETAINED_LOG_MARKER in source:
        if source.count(RETAINED_LOG_MARKER) != 1:
            raise ValueError("Duplicate Retained UI Android touch diagnostic marker.")
        return source
    insertion = RETAINED_INSERTION
    return replace_once(
        source,
        RETAINED_ANCHOR,
        insertion + RETAINED_ANCHOR,
        "Retained UI mouse-button event point",
    )


def write_atomically(path: Path, original: str, updated: str) -> None:
    if updated == original:
        return
    temporary = path.with_suffix(path.suffix + ".oagin-tmp")
    temporary.write_text(updated, encoding="utf-8")
    temporary.replace(path)


def patch(root: Path) -> None:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Unsafe or missing openQ4 source root: {root}")
    backend = root / BACKEND
    retained = root / RETAINED_UI
    for path in (backend, retained):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or unsafe openQ4 touch source: {path}")

    backend_original = backend.read_text(encoding="utf-8")
    retained_original = retained.read_text(encoding="utf-8")
    backend_updated = transform_backend(backend_original)
    retained_updated = transform_retained_ui(retained_original)
    write_atomically(backend, backend_original, backend_updated)
    write_atomically(retained, retained_original, retained_updated)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path,
                        help="Detached, pinned openQ4 source worktree")
    args = parser.parse_args()
    try:
        patch(args.source.resolve())
    except (OSError, UnicodeError, ValueError) as error:
        print(f"ERROR: Android touch-menu patch failed: {error}", file=sys.stderr)
        return 2
    print(
        f"PASS: {PATCH_ID} applied; Android hidden-window gating is bypassed for touch "
        "and native click/Retained UI diagnostics are enabled."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
