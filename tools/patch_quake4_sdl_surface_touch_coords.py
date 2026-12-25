#!/usr/bin/env python3
"""Patch SDL3 finger coordinates for Quake 4's centered 16:9 Android SurfaceView."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

PATCH_MARKER = "OAGIN_QUAKE4_NATIVE_TOUCH_COORDINATES_V1"
IMPORTS = (
    "import com.oagin.quake4.Quake4TouchCoordinates;",
    "import com.oagin.quake4.Quake4ProcessDiagnostics;",
)

OLD_METHODS_RE = re.compile(
    r"(?m)^(?P<indent>[ \t]*)private float getNormalizedX\(float x\)\r?\n"
    r"(?P=indent)\{\r?\n"
    r"(?P=indent)    if \(mWidth <= 1\) \{\r?\n"
    r"(?P=indent)        return 0\.5f;\r?\n"
    r"(?P=indent)    \} else \{\r?\n"
    r"(?P=indent)        return \(x / \(mWidth - 1\)\);\r?\n"
    r"(?P=indent)    \}\r?\n"
    r"(?P=indent)\}\r?\n\r?\n"
    r"(?P=indent)private float getNormalizedY\(float y\)\r?\n"
    r"(?P=indent)\{\r?\n"
    r"(?P=indent)    if \(mHeight <= 1\) \{\r?\n"
    r"(?P=indent)        return 0\.5f;\r?\n"
    r"(?P=indent)    \} else \{\r?\n"
    r"(?P=indent)        return \(y / \(mHeight - 1\)\);\r?\n"
    r"(?P=indent)    \}\r?\n"
    r"(?P=indent)\}"
)


NEW_METHODS = """    // OAGIN_QUAKE4_NATIVE_TOUCH_COORDINATES_V1
    private float getNormalizedWindowCoordinate(float coordinate, boolean horizontal) {
        View root = getRootView();
        int[] surfaceOrigin = new int[2];
        int[] windowOrigin = new int[2];
        getLocationOnScreen(surfaceOrigin);
        int windowExtent = 0;
        int screenOffset = 0;
        if (root != null) {
            root.getLocationOnScreen(windowOrigin);
            windowExtent = horizontal ? root.getWidth() : root.getHeight();
            screenOffset = horizontal
                    ? surfaceOrigin[0] - windowOrigin[0]
                    : surfaceOrigin[1] - windowOrigin[1];
        }
        if (windowExtent <= 1) {
            windowExtent = Math.max(1, Math.round(horizontal ? mWidth : mHeight));
            screenOffset = 0;
        }
        return Quake4TouchCoordinates.normalize(coordinate, screenOffset, windowExtent);
    }

    private float getNormalizedX(float x) {
        return getNormalizedWindowCoordinate(x, true);
    }

    private float getNormalizedY(float y) {
        return getNormalizedWindowCoordinate(y, false);
    }

    private void logOaginTouchEvent(MotionEvent event, int pointerIndex,
                                    float normalizedX, float normalizedY) {
        int[] surfaceOrigin = new int[2];
        int[] windowOrigin = new int[2];
        getLocationOnScreen(surfaceOrigin);
        View root = getRootView();
        int windowWidth = 0;
        int windowHeight = 0;
        if (root != null) {
            root.getLocationOnScreen(windowOrigin);
            windowWidth = root.getWidth();
            windowHeight = root.getHeight();
        }
        Quake4ProcessDiagnostics.info("QUAKE4_SDL_TOUCH_EVENT",
                "action=" + event.getActionMasked()
                        + " pointer=" + event.getPointerId(pointerIndex)
                        + " source=" + event.getSource()
                        + " tool=" + event.getToolType(pointerIndex)
                        + " raw=" + event.getX(pointerIndex) + "," + event.getY(pointerIndex)
                        + " normalized=" + normalizedX + "," + normalizedY
                        + " surfaceOrigin=" + surfaceOrigin[0] + "," + surfaceOrigin[1]
                        + " windowOrigin=" + windowOrigin[0] + "," + windowOrigin[1]
                        + " nativeWindow=" + windowWidth + "x" + windowHeight
                        + " surface=" + getWidth() + "x" + getHeight());
    }

"""

OLD_TOUCH_PAIR_RE = re.compile(
    r"(?m)^(?P<indent>[ \t]*)x = getNormalizedX\(event\.getX\(i\)\);\r?\n"
    r"(?P=indent)y = getNormalizedY\(event\.getY\(i\)\);[ \t]*$"
)


TOUCH_LOG_INSERTION = """                x = getNormalizedX(event.getX(i));
                y = getNormalizedY(event.getY(i));
                if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_UP
                        || action == MotionEvent.ACTION_POINTER_DOWN
                        || action == MotionEvent.ACTION_POINTER_UP
                        || action == MotionEvent.ACTION_CANCEL) {
                    logOaginTouchEvent(event, i, x, y);
                }
"""

def add_imports(source: str) -> str:
    package = re.search(r"(?m)^package [^;]+;[ \t]*\r?\n", source)
    if package is None:
        raise ValueError("Pinned SDL3 SDLSurface.java has no package declaration.")
    for statement in IMPORTS:
        count = source.count(statement)
        if count > 1:
            raise ValueError(f"Duplicate SDL3 touch coordinate import: {statement}")
        if count == 0:
            package = re.search(r"(?m)^package [^;]+;[ \t]*\r?\n", source)
            assert package is not None
            source = source[:package.end()] + "\n" + statement + source[package.end():]
    return source

def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ValueError(f"Expected exactly one {label}; found {count}.")
    return source.replace(old, new, 1)

def replace_methods(source: str) -> str:
    updated, count = OLD_METHODS_RE.subn(lambda match: NEW_METHODS, source, count=1)
    if count != 1:
        raise ValueError(f"Expected exactly one SDL3 normalized finger coordinate block; found {count}.")
    return updated


def replace_touch_dispatch(source: str) -> str:
    def replacement(match: re.Match[str]) -> str:
        indent = match.group("indent")
        return (
            f"{indent}x = getNormalizedX(event.getX(i));\n"
            f"{indent}y = getNormalizedY(event.getY(i));\n"
            f"{indent}if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_UP\n"
            f"{indent}        || action == MotionEvent.ACTION_POINTER_DOWN\n"
            f"{indent}        || action == MotionEvent.ACTION_POINTER_UP\n"
            f"{indent}        || action == MotionEvent.ACTION_CANCEL) {{\n"
            f"{indent}    logOaginTouchEvent(event, i, x, y);\n"
            f"{indent}}}"
        )
    updated, count = OLD_TOUCH_PAIR_RE.subn(replacement, source, count=1)
    if count != 1:
        raise ValueError(f"Expected exactly one SDL3 native finger dispatch block; found {count}.")
    return updated


def validate(source: str) -> None:
    required = (
        PATCH_MARKER,
        "Quake4TouchCoordinates.normalize(coordinate, screenOffset, windowExtent)",
        "root.getWidth()",
        "root.getHeight()",
        'Quake4ProcessDiagnostics.info("QUAKE4_SDL_TOUCH_EVENT"',
        "logOaginTouchEvent(event, i, x, y)",
        "SDLActivity.onNativeTouch(touchDevId, pointerId, action, x, y, p)",
    )
    missing = [item for item in required if item not in source]
    if missing:
        raise ValueError(f"Quake 4 native SDL touch integration is incomplete: {missing}")
    for method in ("getNormalizedX(float x)", "getNormalizedY(float y)"):
        if source.count(method) != 1:
            raise ValueError(f"Expected one normalized coordinate method: {method}")

def patch(source: str) -> str:
    if PATCH_MARKER in source:
        validate(source)
        return source

    source = add_imports(source)
    source = replace_methods(source)
    source = replace_touch_dispatch(source)
    validate(source)
    return source

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--surface", required=True, type=Path,
                        help="Pinned SDL3 3.4.18 Android SDLSurface.java")
    args = parser.parse_args()
    path = args.surface
    if not path.is_file() or path.is_symlink():
        print(f"ERROR: SDL3 surface source is missing or unsafe: {path}", file=sys.stderr)
        return 2
    try:
        original = path.read_text(encoding="utf-8")
        updated = patch(original)
    except (OSError, ValueError) as error:
        print(f"ERROR: Quake 4 SDL native touch patch failed: {error}", file=sys.stderr)
        return 2
    if updated != original:
        temporary = path.with_suffix(path.suffix + ".oagin-tmp")
        temporary.write_text(updated, encoding="utf-8")
        temporary.replace(path)
    print("PASS: Quake 4 menu/gameplay finger events now reach native SDL3 in full-window coordinates.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
