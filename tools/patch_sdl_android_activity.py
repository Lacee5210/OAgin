#!/usr/bin/env python3
"""Patch OAgin's SDL Android host for stable touch-HUD, menu-cursor and click state.

SDL Java sources are re-imported during several engine builds. This patch is
idempotent and fails closed when an upstream source layout is not recognized.
Use --cursor-only for SDL-derived hosts with a custom relative-mouse callback.
"""
from __future__ import annotations

import argparse
from pathlib import Path


SURFACE_OLD = "mLayout.addView(mSurface);"
SURFACE_NEW = """mLayout.addView(mSurface, new RelativeLayout.LayoutParams(
                RelativeLayout.LayoutParams.MATCH_PARENT,
                RelativeLayout.LayoutParams.MATCH_PARENT));"""
MOUSE_OLD = "return SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);"
MOUSE_NEW = """boolean changed = SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);
        if (changed) {
            com.oagin.touchcontrols.OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled);
        }
        return changed;"""
LEGACY_MODE_HOOK = "OaginTouchControlsView.setGameplayModeForActiveView(enabled)"
RELATIVE_MODE_HOOK = "OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled)"


def method_bounds(source: str, signature: str, activity: Path) -> tuple[int, int]:
    start = source.find(signature)
    if start < 0:
        raise SystemExit(f"SDL cursor method is missing in {activity}: {signature}")
    opening = source.find("{", start)
    if opening < 0:
        raise SystemExit(f"SDL cursor method has no body in {activity}: {signature}")
    depth = 0
    for position in range(opening, len(source)):
        if source[position] == "{":
            depth += 1
        elif source[position] == "}":
            depth -= 1
            if depth == 0:
                return start, position + 1
    raise SystemExit(f"Unclosed SDL cursor method in {activity}: {signature}")


def patch_cursor_visibility(text: str, activity: Path) -> str:
    field = "    protected static int mLastCursorID;"
    hidden_field = "    private static final java.util.Set<Integer> OAGIN_HIDDEN_CURSOR_IDS = new java.util.HashSet<>();"
    if hidden_field not in text:
        if text.count(field) != 1:
            raise SystemExit(f"Unexpected SDL cursor-state field layout in {activity}.")
        text = text.replace(field, field + "\n" + hidden_field, 1)

    create_anchor = "        ++mLastCursorID;"
    create_patch = """        ++mLastCursorID;
        if (width == 1 && height == 1 && colors != null && colors.length > 0 && colors[0] == 0) {
            OAGIN_HIDDEN_CURSOR_IDS.add(mLastCursorID);
        } else {
            OAGIN_HIDDEN_CURSOR_IDS.remove(mLastCursorID);
        }"""
    if "OAGIN_HIDDEN_CURSOR_IDS.add(mLastCursorID)" not in text:
        if text.count(create_anchor) != 1:
            raise SystemExit(f"Unexpected SDL createCustomCursor layout in {activity}.")
        text = text.replace(create_anchor, create_patch, 1)

    destroy_signature = "public static void destroyCustomCursor(int cursorID) {"
    destroy_marker = "OAGIN_HIDDEN_CURSOR_IDS.remove(cursorID);"
    # SDL2_OpenTouch omits the destroy callback entirely. Standard SDL2 hosts
    # expose it, so remove tracked IDs there while allowing the OpenTouch variant.
    if destroy_signature in text and destroy_marker not in text:
        start, end = method_bounds(text, destroy_signature, activity)
        method = text[start:end]
        method = method.replace("{", "{\n        OAGIN_HIDDEN_CURSOR_IDS.remove(cursorID);", 1)
        text = text[:start] + method + text[end:]

    custom_signature = "public static boolean setCustomCursor(int cursorID) {"
    custom_marker = "OaginTouchControlsView.setCursorVisibleForActiveView(!OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID));"
    if custom_marker not in text:
        start, end = method_bounds(text, custom_signature, activity)
        method = text[start:end]
        if method.count("        return true;") != 1:
            raise SystemExit(f"Unexpected SDL setCustomCursor success path in {activity}.")
        method = method.replace(
            "        return true;",
            "        com.oagin.touchcontrols.OaginTouchControlsView.setCursorVisibleForActiveView(!OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID));\n        return true;",
            1,
        )
        text = text[:start] + method + text[end:]

    system_signature = "public static boolean setSystemCursor(int cursorID) {"
    system_marker = "OaginTouchControlsView.setCursorVisibleForActiveView(true);"
    if system_marker not in text:
        start, end = method_bounds(text, system_signature, activity)
        method = text[start:end]
        if method.count("        return true;") != 1:
            raise SystemExit(f"Unexpected SDL setSystemCursor success path in {activity}.")
        method = method.replace(
            "        return true;",
            "        com.oagin.touchcontrols.OaginTouchControlsView.setCursorVisibleForActiveView(true);\n        return true;",
            1,
        )
        text = text[:start] + method + text[end:]

    required = (
        "OAGIN_HIDDEN_CURSOR_IDS.add(mLastCursorID)",
        custom_marker,
        system_marker,
    )
    for marker in required:
        if marker not in text:
            raise SystemExit(f"SDL cursor visibility patch did not apply in {activity}: {marker}")
    return text


def patch(activity: Path, cursor_only: bool = False) -> None:
    if not activity.is_file():
        raise SystemExit(f"SDLActivity.java is missing: {activity}")
    text = activity.read_text(encoding="utf-8")

    if not cursor_only:
        surface_count = text.count(SURFACE_OLD)
        if surface_count == 1:
            text = text.replace(SURFACE_OLD, SURFACE_NEW, 1)
        elif surface_count == 0 and "RelativeLayout.LayoutParams.MATCH_PARENT" not in text:
            raise SystemExit(f"Unexpected SDL surface layout in {activity}; refusing to continue.")

        mouse_count = text.count(MOUSE_OLD)
        if mouse_count == 1:
            text = text.replace(MOUSE_OLD, MOUSE_NEW, 1)
        elif mouse_count == 0 and LEGACY_MODE_HOOK in text:
            text = text.replace(LEGACY_MODE_HOOK, RELATIVE_MODE_HOOK, 1)
        elif mouse_count == 0 and RELATIVE_MODE_HOOK not in text:
            raise SystemExit(f"Unexpected SDL relative-mouse callback in {activity}; refusing to continue.")

    text = patch_cursor_visibility(text, activity)

    if not cursor_only:
        if "RelativeLayout.LayoutParams.MATCH_PARENT" not in text:
            raise SystemExit(f"Fullscreen SDL layout patch did not apply to {activity}.")
        if RELATIVE_MODE_HOOK not in text:
            raise SystemExit(f"Relative-mouse HUD hook did not apply to {activity}.")

    activity.write_text(text, encoding="utf-8")
    mode = "cursor-only" if cursor_only else "fullscreen + relative-mouse + cursor"
    print(f"PASS: SDL {mode} patch: {activity}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", required=True, type=Path, help="Imported SDLActivity.java")
    parser.add_argument(
        "--cursor-only",
        action="store_true",
        help="patch cursor visibility methods without requiring the SDL2 relative-mouse callback",
    )
    args = parser.parse_args()
    patch(args.activity.resolve(), cursor_only=args.cursor_only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
