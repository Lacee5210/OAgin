#!/usr/bin/env python3
"""Give Android native finger taps a menu route independent of physical mouse state."""
from __future__ import annotations
import argparse
from pathlib import Path
import re
import sys

PATCH_ID = "android-touch-menu-pointer-v1"
BACKEND = Path("src/sys/sdl3/sdl3_backend.cpp")
MARKER = "// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V1"
MOUSE_SIGNATURE = "static bool SDL3_ShouldRouteMenuMouse(void) {"
FINGER_SIGNATURE = "static void SDL3_HandleFingerEvent(const SDL_TouchFingerEvent &event, int eventTime) {"

MOUSE_ROUTE = re.compile(r"SDL3_ShouldRouteMenuMouse\(\)\\s*&&\\s*SDL3_SetRoutedCursorFromWindowPosition")
TOUCH_ROUTE = re.compile(r"SDL3_ShouldRouteMenuTouch\(\)\\s*&&\\s*SDL3_SetRoutedCursorFromWindowPosition")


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


def transform(source: str) -> str:
    if MARKER in source:
        _, mouse_end = function_span(source, MOUSE_SIGNATURE)
        touch_start, touch_end = function_span(source, "static bool SDL3_ShouldRouteMenuTouch(void) {")
        finger_start, finger_end = function_span(source, FINGER_SIGNATURE)
        mouse = source[source.find(MOUSE_SIGNATURE):mouse_end]
        touch = source[touch_start:touch_end]
        finger = source[finger_start:finger_end]
        if "!win32.in_mouse.GetBool()" not in mouse:
            raise ValueError("The original physical-mouse gate changed unexpectedly.")
        if MARKER not in touch or "in_mouse.GetBool()" in touch:
            raise ValueError("The Android touch route is incomplete or still depends on in_mouse.")
        if len(TOUCH_ROUTE.findall(finger)) != 1:
            raise ValueError("The finger handler does not use the dedicated Android touch route.")
        if "SDL3_ShouldRouteMenuMouse()" in finger:
            raise ValueError("The finger handler still uses the physical-mouse route.")
        return source

    mouse_start, mouse_end = function_span(source, MOUSE_SIGNATURE)
    finger_start, finger_end = function_span(source, FINGER_SIGNATURE)
    mouse = source[mouse_start:mouse_end]
    finger = source[finger_start:finger_end]
    if "!win32.in_mouse.GetBool()" not in mouse:
        raise ValueError("The original physical-mouse gate was not found.")
    if len(MOUSE_ROUTE.findall(finger)) != 1:
        raise ValueError("Expected exactly one menu-finger route using SDL3_ShouldRouteMenuMouse().")
    helper = """

static bool SDL3_ShouldRouteMenuTouch(void) {
\t// OAGIN_ANDROID_TOUCH_MENU_ROUTE_V1
\t// Touch is an independent pointer device. A saved in_mouse=0 preference
\t// must not disable taps on Android menus or the console.
\t// AndroidTouchControls_HandleFinger has already claimed gameplay contacts.
\tif (!s_sdlWindow || (SDL_GetWindowFlags(s_sdlWindow) & SDL_WINDOW_HIDDEN)) {
\t\treturn false;
\t}
\treturn ( session != NULL && session->IsGUIActive() ) || ( console != NULL && console->Active() );
}
"""
    source = source[:mouse_end] + helper + source[mouse_end:]
    finger_start, finger_end = function_span(source, FINGER_SIGNATURE)
    finger = source[finger_start:finger_end]
    if len(MOUSE_ROUTE.findall(finger)) != 1:
        raise ValueError("The finger route changed while adding the dedicated touch predicate.")
    finger, replacements = MOUSE_ROUTE.subn(
        "SDL3_ShouldRouteMenuTouch() && SDL3_SetRoutedCursorFromWindowPosition", finger, count=1
    )
    if replacements != 1:
        raise ValueError("The dedicated Android touch menu route could not be installed.")
    source = source[:finger_start] + finger + source[finger_end:]
    return transform(source)


def patch(root: Path) -> None:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Unsafe or missing openQ4 source root: {root}")
    path = root / BACKEND
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or unsafe SDL3 backend source: {path}")
    original = path.read_text(encoding="utf-8")
    updated = transform(original)
    if updated != original:
        temporary = path.with_suffix(path.suffix + ".oagin-tmp")
        temporary.write_text(updated, encoding="utf-8")
        temporary.replace(path)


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
    print(f"PASS: {PATCH_ID} applied to the pinned SDL3 Android input route.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
