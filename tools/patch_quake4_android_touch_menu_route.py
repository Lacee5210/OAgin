#!/usr/bin/env python3
"""Route Android finger taps independently of desktop mouse visibility and trace native click delivery."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

PATCH_ID = "android-touch-menu-event-consumer-v7"
BACKEND = Path("src/sys/sdl3/sdl3_backend.cpp")
RETAINED_UI = Path("src/ui/RetainedUI.cpp")
MARKER = "// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V3"
V2_MARKER = "// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V2"
LEGACY_MARKER = "// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V1"
LOG_MARKER = "// OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V3"
V2_LOG_MARKER = "// OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V2"
LOG_TEXT = "OAGIN_TOUCH_ROUTE_V3"
V2_LOG_TEXT = "OAGIN_TOUCH_ROUTE_V2"
RETAINED_LOG_MARKER = "OAGIN_TOUCH_RETAINED_INPUT_V1"
QUEUE_MARKER = "// OAGIN_ANDROID_TOUCH_QUEUE_DIAGNOSTICS_V1"
EVENT_LOOP = Path("src/framework/EventLoop.cpp")
EVENT_LOOP_MARKER_V1 = "// OAGIN_ANDROID_TOUCH_EVENTLOOP_DIAGNOSTICS_V1"
EVENT_LOOP_MARKER = "// OAGIN_ANDROID_TOUCH_EVENTLOOP_DIAGNOSTICS_V2"
SESSION_MENU = Path("src/framework/Session_menu.cpp")
SESSION_HEADER = Path("src/framework/Session.h")
SESSION_LOCAL_HEADER = Path("src/framework/Session_local.h")
MENU_POINTER_TARGET_MARKER = "// OAGIN_MENU_POINTER_TARGET_V2"
MENU_POINTER_INTERFACE_MARKER = "// OAGIN_MENU_POINTER_INTERFACE_V1"
MENU_POINTER_IMPLEMENTATION_MARKER = "// OAGIN_MENU_POINTER_IMPLEMENTATION_V1"
SESSION_MENU_MARKER = "// OAGIN_ANDROID_TOUCH_MENU_DIAGNOSTICS_V1"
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
	// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V3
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
	return (session != NULL && session->IsGUIActive()) || (console != NULL && console->Active());
}
"""

LOG_HELPER = r"""

static void SDL3_LogAndroidTouchRoute(const char *stage, const SDL_TouchFingerEvent &event,
		bool predicate, bool routed, float windowX, float windowY) {
	// OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V3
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
			"OAGIN_TOUCH_ROUTE_V3 stage=%s event=%u touch=%lld finger=%lld "
			"eventWindow=%u activeWindow=%u flags=0x%x hidden=%d "
			"touchCvar=%d mouseCvar=%d gui=%d retained=%d console=%d "
			"predicate=%d routed=%d normalized=%.4f,%.4f windowPoint=%.1f,%.1f\n",
			stage, static_cast<unsigned int>(event.type),
			static_cast<long long>(event.touchID), static_cast<long long>(event.fingerID),
			static_cast<unsigned int>(event.windowID), static_cast<unsigned int>(activeWindow),
			static_cast<unsigned int>(flags), (flags & SDL_WINDOW_HIDDEN) != 0,
			in_touchscreen.GetBool(), win32.in_mouse.GetBool(),
			session != NULL && session->IsGUIActive(), RetainedUI_IsOpen(),
			console != NULL && console->Active(),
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
        f'{indent}SDL3_LogAndroidTouchRoute("route", event, touchRoute, routed, windowMouseX, windowMouseY);\n'
        f'{indent}if (!routed && (down || up)) {{ SDL3_LogAndroidTouchRoute("menu-route-rejected", event, touchRoute, routed, windowMouseX, windowMouseY); }}'
    )
    finger = ROUTE_LINE.sub(lambda _match: replacement, finger, count=1)

    # Instrument the actual queue call, not the surrounding if/else formatting.
    # Upstream has changed the menu acceptance block over time; wrapping the
    # unique K_MOUSE1 enqueue expression preserves its original condition and
    # records only calls that really execute.
    queue_calls = list(re.finditer(r"\bSDL3_QueueMouseButtonEvent\s*\(", finger))
    if len(queue_calls) != 1:
        raise ValueError(
            "Expected exactly one native K_MOUSE1 queue call in the finger handler; "
            f"found {len(queue_calls)}."
        )
    queue_match = queue_calls[0]
    opening = finger.find("(", queue_match.start())
    depth = 0
    quote = None
    escaped = False
    closing = -1
    for index in range(opening, len(finger)):
        char = finger[index]
        if quote is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                closing = index
                break
    if closing < 0:
        raise ValueError("Unclosed SDL3_QueueMouseButtonEvent call in the finger handler.")
    call = finger[queue_match.start():closing + 1]
    if "K_MOUSE1" not in call:
        raise ValueError("The unique native queue call is not a primary mouse-button event.")
    after_call = closing + 1
    while after_call < len(finger) and finger[after_call].isspace():
        after_call += 1
    if after_call >= len(finger) or finger[after_call] != ";":
        raise ValueError("The native mouse-button queue call is not a standalone statement.")
    wrapped_call = (
        '(SDL3_LogAndroidTouchRoute("click-queued", event, touchRoute, routed, '
        'windowMouseX, windowMouseY), ' + call + ')'
    )
    finger = finger[:queue_match.start()] + wrapped_call + finger[closing + 1:]


    return source[:start] + finger + source[end:]


def upgrade_v2_backend_source(source: str) -> str:
    """Upgrade the persisted v2 native patch without resetting its worktree."""
    if source.count(V2_MARKER) != 1 or source.count(V2_LOG_MARKER) != 1:
        raise ValueError("The previous Android touch-route v2 markers are missing or duplicated.")

    touch_start, touch_end = function_span(source, TOUCH_SIGNATURE)
    touch = source[touch_start:touch_end]
    touch = replace_once(
        touch,
        """\tif (SDL3_IsLoadingOrInitScreen()) {
\t\treturn false;
\t}
""",
        "",
        "obsolete v2 loading-state helper",
    )
    source = source[:touch_start] + touch + source[touch_end:]

    log_start, log_end = function_span(source, LOG_SIGNATURE)
    log = source[log_start:log_end]
    log = replace_once(
        log,
        '"touchCvar=%d mouseCvar=%d gui=%d retained=%d console=%d loading=%d "',
        '"touchCvar=%d mouseCvar=%d gui=%d retained=%d console=%d "',
        "obsolete v2 loading diagnostic field",
    )
    log = replace_once(
        log,
        "\t\t\tconsole != NULL && console->Active(), SDL3_IsLoadingOrInitScreen(),\n",
        "\t\t\tconsole != NULL && console->Active(),\n",
        "obsolete v2 loading diagnostic argument",
    )
    source = source[:log_start] + log + source[log_end:]

    source = replace_once(source, V2_MARKER, MARKER, "v2 touch-route marker")
    source = replace_once(source, V2_LOG_MARKER, LOG_MARKER, "v2 diagnostic marker")
    source = replace_once(source, V2_LOG_TEXT, LOG_TEXT, "v2 diagnostic log text")
    return source




def transform_session_header(source: str) -> str:
    """Expose the input GUI target through the idSession interface used by SDL."""
    anchor = "virtual idUserInterface *GetActiveGUI() const = 0;"
    if MENU_POINTER_INTERFACE_MARKER in source:
        if source.count(MENU_POINTER_INTERFACE_MARKER) != 1 or \
                "virtual idUserInterface *GetMenuInputGUI() const = 0;" not in source:
            raise ValueError("The idSession menu-input target interface is incomplete or duplicated.")
        return source
    replacement = (
        anchor + "\n"
        "\t// The native pointer must be positioned on the GUI that ProcessEvent routes K_MOUSE1 to.\n"
        f"\t{MENU_POINTER_INTERFACE_MARKER}\n"
        "\tvirtual idUserInterface *GetMenuInputGUI() const = 0;"
    )
    return replace_once(source, anchor, replacement, "idSession active-GUI interface")


def transform_session_local_header(source: str) -> str:
    """Resolve the same retained GUI target selected by idSessionLocal::MenuEvent."""
    anchor = (
        "virtual idUserInterface *GetActiveGUI() const "
        "{ return ( guiTest != NULL ) ? guiTest : guiActive; }"
    )
    if MENU_POINTER_IMPLEMENTATION_MARKER in source:
        required = (
            "virtual idUserInterface *GetMenuInputGUI() const",
            "if ( guiTest != NULL ) return guiTest;",
            "if ( guiRetainedHome != NULL && guiActive == guiMainMenu ) return guiRetainedHome;",
            "if ( RetainedMultiplayerCovers() && guiRetainedMultiplayer != NULL ) return guiRetainedMultiplayer;",
            "return guiActive;",
        )
        if source.count(MENU_POINTER_IMPLEMENTATION_MARKER) != 1 or any(item not in source for item in required):
            raise ValueError("The idSessionLocal menu-input target implementation is incomplete or duplicated.")
        return source

    accessor = (
        "\t// Keep pointer hit-testing on the same retained/legacy GUI that MenuEvent() dispatches to.\n"
        f"\t{MENU_POINTER_IMPLEMENTATION_MARKER}\n"
        "\tvirtual idUserInterface *GetMenuInputGUI() const {\n"
        "\t\tif ( guiTest != NULL ) return guiTest;\n"
        "\t\tif ( guiRetainedHome != NULL && guiActive == guiMainMenu ) return guiRetainedHome;\n"
        "\t\tif ( RetainedMultiplayerCovers() && guiRetainedMultiplayer != NULL ) return guiRetainedMultiplayer;\n"
        "\t\treturn guiActive;\n"
        "\t}"
    )
    return replace_once(source, anchor, anchor + "\n" + accessor, "idSessionLocal active-GUI accessor")



SESSION_ACTIVE_GUI_CALL = re.compile(r"\bsession\s*->\s*GetActiveGUI\s*\(\s*\)")


def transform_menu_pointer_target(source: str) -> str:
    """Redirect SDL's active-GUI pointer lookups to MenuEvent's actual input target.

    The pinned v0.15.0 source does not necessarily have the later
    SDL3_GetActiveMenuGui() wrapper, so patch the session getter at its real
    call sites instead of relying on that newer helper's name/signature.
    """
    matches = list(SESSION_ACTIVE_GUI_CALL.finditer(source))
    marker_count = source.count(MENU_POINTER_TARGET_MARKER)
    if marker_count:
        routed_count = source.count("session->GetMenuInputGUI()")
        if SESSION_ACTIVE_GUI_CALL.search(source) or marker_count != routed_count:
            raise ValueError("The SDL retained-menu pointer target migration is incomplete or duplicated.")
        return source

    if not matches:
        raise ValueError(
            "Expected at least one SDL session GetActiveGUI() pointer lookup "
            "in the pinned backend; found 0."
        )

    updated, replacements = SESSION_ACTIVE_GUI_CALL.subn(
        lambda _match: f"/* {MENU_POINTER_TARGET_MARKER} */ session->GetMenuInputGUI()",
        source,
    )
    if replacements != len(matches) or SESSION_ACTIVE_GUI_CALL.search(updated):
        raise ValueError("The SDL session active-GUI pointer lookup could not be migrated completely.")
    if updated.count(MENU_POINTER_TARGET_MARKER) != len(matches):
        raise ValueError("The SDL retained-menu pointer marker count does not match migrated lookups.")
    return updated


def transform_backend(source: str) -> str:
    source = transform_menu_pointer_target(source)
    if V2_MARKER in source:
        source = upgrade_v2_backend_source(source)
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
        if "#if !defined(__ANDROID__)" not in touch or "SDL3_IsLoadingOrInitScreen" in touch or "SDL3_IsLoadingOrInitScreen" in source[log_start:log_end]:
            raise ValueError("The Android-specific hidden-window policy is missing or references a non-existent loading-state API.")
        if len(TOUCH_ROUTE.findall(finger)) != 1 or "SDL3_ShouldRouteMenuMouse()" in finger:
            raise ValueError("The finger handler does not use the dedicated Android touch route.")
        if LOG_MARKER not in source[log_start:log_end]:
            raise ValueError("The native touch-route diagnostic helper is incomplete.")
        for stage in ('"route"', '"click-queued"', '"menu-route-rejected"'):
            if stage not in finger:
                raise ValueError(f"Missing native touch-route diagnostic stage: {stage}")
        return instrument_mouse_button_queue(source)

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
    return instrument_mouse_button_queue(instrument_finger_handler(source))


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



def instrument_mouse_button_queue(source: str) -> str:
    signature = "static void SDL3_QueueMouseButtonEvent(int key, bool down, int eventTime, bool pollState) {"
    start, end = function_span(source, signature)
    body = source[start:end]
    if QUEUE_MARKER in body:
        if body.count(QUEUE_MARKER) != 1 or "OAGIN_TOUCH_QUEUE_V1" not in body:
            raise ValueError("The Android mouse-button queue diagnostic is incomplete or duplicated.")
        return source
    old = """\tif (!SDL3_QueueRetainedKey(key,down,false,4096+key,eventTime))
\t\tSys_QueEvent(eventTime, SE_KEY, key, down ? 1 : 0, 0, NULL);"""
    new = """\tconst bool retainedKey = SDL3_QueueRetainedKey(key,down,false,4096+key,eventTime);
\tif (!retainedKey)
\t\tSys_QueEvent(eventTime, SE_KEY, key, down ? 1 : 0, 0, NULL);
#if defined(__ANDROID__)
\t// OAGIN_ANDROID_TOUCH_QUEUE_DIAGNOSTICS_V1
\tif (key == K_MOUSE1 && common != NULL) {
\t\tcommon->Printf(
\t\t\t\t"OAGIN_TOUCH_QUEUE_V1 path=%s key=%d down=%d pollState=%d eventTime=%d\\n",
\t\t\t\tretainedKey ? "retained-key" : "event-loop", key, down ? 1 : 0,
\t\t\t\tpollState ? 1 : 0, eventTime);
\t}
#endif"""
    body = replace_once(body, old, new, "mouse-button queue dispatch")
    return source[:start] + body + source[end:]


EVENT_LOOP_INSERTION_V1 = r"""#if defined(__ANDROID__)
    // OAGIN_ANDROID_TOUCH_EVENTLOOP_DIAGNOSTICS_V1
    const bool oaginTouchMouseKey = ev.evType == SE_KEY && ev.evValue == K_MOUSE1;
    const bool oaginSessionCurrent = NativeInput_SessionCurrent();
    if (oaginTouchMouseKey && common != NULL) {
        common->Printf("OAGIN_TOUCH_EVENTLOOP_V1 stage=dequeue key=%d down=%d current=%d\n",
            ev.evValue, ev.evValue2, oaginSessionCurrent ? 1 : 0);
    }
    if (!oaginSessionCurrent) {
        if (oaginTouchMouseKey && common != NULL)
            common->Printf("OAGIN_TOUCH_EVENTLOOP_V1 stage=session-rejected key=%d down=%d\n", ev.evValue, ev.evValue2);
        return;
    }
#else
    if (!NativeInput_SessionCurrent()) return;
#endif"""

EVENT_LOOP_INSERTION = (
    EVENT_LOOP_INSERTION_V1
    .replace("OAGIN_ANDROID_TOUCH_EVENTLOOP_DIAGNOSTICS_V1",
             "OAGIN_ANDROID_TOUCH_EVENTLOOP_DIAGNOSTICS_V2")
    .replace("OAGIN_TOUCH_EVENTLOOP_V1", "OAGIN_TOUCH_EVENTLOOP_V2")
)

EVENT_LOOP_DISPATCH = r"""\t\tsession->ProcessEvent( &ev );
#if defined(__ANDROID__)
\t\tif (oaginTouchMouseKey && common != NULL) {
\t\t\tcommon->Printf("OAGIN_TOUCH_EVENTLOOP_V2 stage=session-return down=%d\n", ev.evValue2);
\t\t}
#endif""".replace(r"\t", "\t")


def transform_event_loop(source: str) -> str:
    signature = "void idEventLoop::ProcessEvent( sysEvent_t ev ) {"
    start, end = function_span(source, signature)
    body = source[start:end]

    if EVENT_LOOP_MARKER in body:
        valid_dispatch = (
            body.count(EVENT_LOOP_MARKER) == 1
            and "OAGIN_TOUCH_EVENTLOOP_V2 stage=session-return down=%d" in body
            and "\t\tsession->ProcessEvent( &ev );" in body
            and r"\t\tsession->ProcessEvent( &ev );" not in body
            and "sessionHandled" not in body
        )
        if not valid_dispatch:
            raise ValueError("The Android EventLoop V2 diagnostic is incomplete or malformed.")
        return source

    if EVENT_LOOP_MARKER_V1 in body:
        if body.count(EVENT_LOOP_MARKER_V1) != 1:
            raise ValueError("The persistent Android EventLoop V1 marker is duplicated.")
        body = replace_once(
            body, EVENT_LOOP_INSERTION_V1, EVENT_LOOP_INSERTION,
            "event-loop diagnostics V1-to-V2 cache migration",
        )
        legacy_dispatch = re.compile(
            r"(?m)^(?:\\t|\t){2}(?:const bool sessionHandled = )?"
            r"session->ProcessEvent\( &ev \);\r?\n"
            r"#if defined\(__ANDROID__\)\r?\n.*?^#endif",
            re.DOTALL,
        )
        matches = list(legacy_dispatch.finditer(body))
        if len(matches) != 1:
            raise ValueError(
                "Expected exactly one cached EventLoop V1 session-dispatch block; "
                f"found {len(matches)}."
            )
        body = legacy_dispatch.sub(lambda _match: EVENT_LOOP_DISPATCH, body, count=1)
        if "sessionHandled" in body or r"\t\tsession->ProcessEvent" in body:
            raise ValueError("The EventLoop V1-to-V2 migration left stale generated C++.")
        return source[:start] + body + source[end:]

    anchor = "\tidScopedEventPayload payload( ev, true );\n    if (!NativeInput_SessionCurrent()) return;"
    replacement = "\tidScopedEventPayload payload( ev, true );\n" + EVENT_LOOP_INSERTION
    body = replace_once(body, anchor, replacement, "event-loop Session ownership gate")
    old_dispatch = "\t\tsession->ProcessEvent( &ev );"
    body = replace_once(body, old_dispatch, EVENT_LOOP_DISPATCH, "event-loop Session dispatch")
    return source[:start] + body + source[end:]


SESSION_MENU_HELPER = r"""
// OAGIN_ANDROID_TOUCH_MENU_DIAGNOSTICS_V1
static void Session_LogAndroidTouchMenuV1(const char *stage, const sysEvent_t *event,
        idUserInterface *target, bool blocked, bool command) {
#if defined(__ANDROID__)
    if (event == NULL || event->evType != SE_KEY || event->evValue != K_MOUSE1 || common == NULL) return;
    common->Printf(
            "OAGIN_TOUCH_MENU_V1 stage=%s down=%d blocked=%d command=%d target=%s cursor=%.1f,%.1f\n",
            stage, event->evValue2, blocked ? 1 : 0, command ? 1 : 0,
            target != NULL ? target->Name() : "-",
            target != NULL ? target->CursorX() : -1.0f,
            target != NULL ? target->CursorY() : -1.0f);
#else
    (void)stage; (void)event; (void)target; (void)blocked; (void)command;
#endif
}
"""

def transform_session_menu(source: str) -> str:
    signature = "void idSessionLocal::MenuEvent( const sysEvent_t *event ) {"
    start, end = function_span(source, signature)
    body = source[start:end]
    if SESSION_MENU_MARKER in body or SESSION_MENU_MARKER in source:
        if source.count(SESSION_MENU_MARKER) != 1 or 'Session_LogAndroidTouchMenuV1("legacy-result"' not in source:
            raise ValueError("The Android legacy-menu diagnostic is incomplete or duplicated.")
        return source
    source = replace_once(source, signature, SESSION_MENU_HELPER + "\n" + signature,
                          "legacy menu diagnostic helper anchor")
    start, end = function_span(source, signature)
    body = source[start:end]

    new = r"""#if defined(__ANDROID__)
    const bool oaginMenuSessionCurrent = NativeInput_SessionCurrent();
    Session_LogAndroidTouchMenuV1("entry", event, guiActive, !oaginMenuSessionCurrent, false);
    if (!oaginMenuSessionCurrent) {
        Session_LogAndroidTouchMenuV1("native-session-rejected", event, guiActive, true, false);
        return;
    }
#else
    if (!NativeInput_SessionCurrent()) return;
#endif"""
    # MenuEvent contains additional Session-current guards in nested input
    # paths. Instrument only the entry guard immediately after the function
    # signature; changing the later guards would alter native menu behavior.
    entry_guard = re.match(
        r"\A" + re.escape(signature)
        + r"(?P<newline>\r?\n)(?P<indent>[ \t]*)"
        + r"if \(!NativeInput_SessionCurrent\(\)\) return;",
        body,
    )
    if entry_guard is None:
        raise ValueError(
            "Expected the first MenuEvent statement to be the native Session ownership guard."
        )
    newline = entry_guard.group("newline")
    body = (
        body[:entry_guard.start()]
        + signature
        + newline
        + new.replace("\n", newline)
        + body[entry_guard.end():]
    )

    old = """\tif ( guiActive == NULL ) {
\t\treturn;
\t}"""
    new = """\tif ( guiActive == NULL ) {
\t\tSession_LogAndroidTouchMenuV1("no-active-gui", event, NULL, true, false);
\t\treturn;
\t}"""
    body = replace_once(body, old, new, "empty active-menu guard")

    old = """\tif ( RetainedSubpageEvent( event ) ) {
\t\treturn;
\t}"""
    new = """\tif ( RetainedSubpageEvent( event ) ) {
\t\tSession_LogAndroidTouchMenuV1("subpage-consumed", event, guiActive, true, false);
\t\treturn;
\t}"""
    body = replace_once(body, old, new, "retained subpage event guard")

    old = """\t\tif ( RetainedHomeInputBlocked() ) {
\t\t\treturn;
\t\t}"""
    new = """\t\tif ( RetainedHomeInputBlocked() ) {
\t\t\tSession_LogAndroidTouchMenuV1("home-handoff-blocked", event, guiRetainedHome, true, false);
\t\t\treturn;
\t\t}
\t\tSession_LogAndroidTouchMenuV1("home-dispatch", event, guiRetainedHome, false, false);"""
    body = replace_once(body, old, new, "retained home handoff guard")

    old = "\t\tmenuCommand = guiRetainedHome->HandleEvent( event, common->GetPresentationTime() );"
    new = old + "\n\t\tSession_LogAndroidTouchMenuV1(\"home-result\", event, guiRetainedHome, false, menuCommand != NULL && menuCommand[0] != '\\0');"
    body = replace_once(body, old, new, "retained home GUI dispatch")

    old = "\tif ( RetainedMultiplayerCovers() ) {"
    new = old + "\n\t\tSession_LogAndroidTouchMenuV1(\"multiplayer-dispatch\", event, guiRetainedMultiplayer, false, false);"
    body = replace_once(body, old, new, "retained multiplayer dispatch")

    old = "\t\tmenuCommand = card->HandleEvent( event, common->GetPresentationTime() );"
    new = old + "\n\t\tSession_LogAndroidTouchMenuV1(\"multiplayer-result\", event, card, false, menuCommand != NULL && menuCommand[0] != '\\0');"
    body = replace_once(body, old, new, "retained multiplayer GUI dispatch")

    old = """\tif ( RetainedControlsKey( event ) ) {
\t\treturn;
\t}"""
    new = """\tif ( RetainedControlsKey( event ) ) {
\t\tSession_LogAndroidTouchMenuV1("controls-capture-consumed", event, guiRetainedControls, true, false);
\t\treturn;
\t}"""
    body = replace_once(body, old, new, "retained controls capture branch")

    old = "\tmenuCommand = guiActive->HandleEvent( event, common->GetPresentationTime() );"
    new = """\tSession_LogAndroidTouchMenuV1("legacy-dispatch", event, guiActive, false, false);
\tmenuCommand = guiActive->HandleEvent( event, common->GetPresentationTime() );
\tSession_LogAndroidTouchMenuV1("legacy-result", event, guiActive, false, menuCommand != NULL && menuCommand[0] != '\\0');"""
    body = replace_once(body, old, new, "legacy GUI dispatch")
    return source[:start] + body + source[end:]



def write_atomically(path: Path, original: str, updated: str) -> None:
    if updated == original:
        return
    temporary = path.with_suffix(path.suffix + ".oagin-tmp")
    temporary.write_text(updated, encoding="utf-8")
    temporary.replace(path)


def patch(root: Path) -> None:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Unsafe or missing openQ4 source root: {root}")
    paths = (root / BACKEND, root / RETAINED_UI, root / EVENT_LOOP, root / SESSION_MENU, root / SESSION_HEADER, root / SESSION_LOCAL_HEADER)
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or unsafe openQ4 touch source: {path}")

    originals = {path: path.read_text(encoding="utf-8") for path in paths}
    updated = {
        paths[0]: instrument_mouse_button_queue(transform_backend(originals[paths[0]])),
        paths[1]: transform_retained_ui(originals[paths[1]]),
        paths[2]: transform_event_loop(originals[paths[2]]),
        paths[3]: transform_session_menu(originals[paths[3]]),
        paths[4]: transform_session_header(originals[paths[4]]),
        paths[5]: transform_session_local_header(originals[paths[5]]),
    }
    for path in paths:
        write_atomically(path, originals[path], updated[path])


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
        f"PASS: {PATCH_ID} applied; SDL cursor target now matches retained/legacy MenuEvent dispatch and K_MOUSE1 delivery remains traced."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
