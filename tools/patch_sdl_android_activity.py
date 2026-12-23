#!/usr/bin/env python3
"""Apply OAgin's fullscreen and menu-aware touch-HUD integration to SDLActivity.java.

The upstream SDL Java sources are re-imported during several engine builds. This
patch must be applied after every import so an upstream copy cannot restore the
small default SurfaceView layout or leave the mobile FPS HUD over menus.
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


def patch(activity: Path) -> None:
    if not activity.is_file():
        raise SystemExit(f"SDLActivity.java is missing: {activity}")
    text = activity.read_text(encoding="utf-8")

    surface_count = text.count(SURFACE_OLD)
    if surface_count == 1:
        text = text.replace(SURFACE_OLD, SURFACE_NEW, 1)
    elif surface_count == 0 and "RelativeLayout.LayoutParams.MATCH_PARENT" not in text:
        raise SystemExit(f"Unexpected SDL surface layout in {activity}; refusing to continue.")

    mouse_count = text.count(MOUSE_OLD)
    legacy_mode_hook = "OaginTouchControlsView.setGameplayModeForActiveView(enabled)"
    relative_mode_hook = "OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled)"
    if mouse_count == 1:
        text = text.replace(MOUSE_OLD, MOUSE_NEW, 1)
    elif mouse_count == 0 and legacy_mode_hook in text:
        text = text.replace(legacy_mode_hook, relative_mode_hook, 1)
    elif mouse_count == 0 and relative_mode_hook not in text:
        raise SystemExit(f"Unexpected SDL relative-mouse callback in {activity}; refusing to continue.")

    # SDL_ShowCursor() reaches one of these Java bridges. An empty 1x1 transparent
    # cursor is SDL's hidden cursor; a system or non-empty custom cursor is visible.
    # This additional signal prevents a menu that retains relative mode from showing
    # the FPS touch HUD over its own cursor/menu.
    if "private static final java.util.Set<Integer> OAGIN_HIDDEN_CURSOR_IDS" not in text:
        anchor = "    protected static int mLastCursorID;"
        if text.count(anchor) != 1:
            raise SystemExit(f"Unexpected SDL cursor-state field layout in {activity}.")
        text = text.replace(anchor, anchor + "\\n    private static final java.util.Set<Integer> OAGIN_HIDDEN_CURSOR_IDS = new java.util.HashSet<>();", 1)

    cursor_create_anchor = "        ++mLastCursorID;"
    cursor_create_new = """        ++mLastCursorID;
        if (width == 1 && height == 1 && colors != null && colors.length > 0 && colors[0] == 0) {
            OAGIN_HIDDEN_CURSOR_IDS.add(mLastCursorID);
        } else {
            OAGIN_HIDDEN_CURSOR_IDS.remove(mLastCursorID);
        }"""
    if "OAGIN_HIDDEN_CURSOR_IDS.add(mLastCursorID)" not in text:
        if text.count(cursor_create_anchor) != 1:
            raise SystemExit(f"Unexpected SDL createCustomCursor layout in {activity}.")
        text = text.replace(cursor_create_anchor, cursor_create_new, 1)

    destroy_anchor = "    public static void destroyCustomCursor(int cursorID) {"
    if destroy_anchor not in text:
        raise SystemExit(f"SDL destroyCustomCursor is missing in {activity}.")
    destroy_body = "        OAGIN_HIDDEN_CURSOR_IDS.remove(cursorID);"
    if destroy_body not in text:
        text = text.replace(destroy_anchor, destroy_anchor + "\\n" + destroy_body, 1)

    custom_anchor = "    public static boolean setCustomCursor(int cursorID) {"
    system_anchor = "    public static boolean setSystemCursor(int cursorID) {"
    if custom_anchor not in text or system_anchor not in text:
        raise SystemExit(f"SDL cursor selection methods are missing in {activity}.")
    def method_bounds(source, signature):
        start = source.index(signature)
        opening = source.index("{", start)
        depth = 0
        for position in range(opening, len(source)):
            if source[position] == "{":
                depth += 1
            elif source[position] == "}":
                depth -= 1
                if depth == 0:
                    return start, position + 1
        raise SystemExit(f"Unclosed SDL cursor method in {activity}: {signature}")

    custom_marker = "OaginTouchControlsView.setCursorVisibleForActiveView(!OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID));"
    if custom_marker not in text:
        start, end = method_bounds(text, custom_anchor)
        method = text[start:end]
        method = method.replace("        return true;", "        com.oagin.touchcontrols.OaginTouchControlsView.setCursorVisibleForActiveView(!OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID));\\n        return true;", 1)
        if custom_marker not in method:
            raise SystemExit(f"Could not add SDL custom cursor visibility hook in {activity}.")
        text = text[:start] + method + text[end:]

    system_marker = "OaginTouchControlsView.setCursorVisibleForActiveView(true);"
    if system_marker not in text:
        start, end = method_bounds(text, system_anchor)
        method = text[start:end]
        method = method.replace("        return true;", "        com.oagin.touchcontrols.OaginTouchControlsView.setCursorVisibleForActiveView(true);\\n        return true;", 1)
        if system_marker not in method:
            raise SystemExit(f"Could not add SDL system cursor visibility hook in {activity}.")
        text = text[:start] + method + text[end:]

    if "RelativeLayout.LayoutParams.MATCH_PARENT" not in text:
        raise SystemExit(f"Fullscreen SDL layout patch did not apply to {activity}.")
    if relative_mode_hook not in text:
        raise SystemExit(f"Relative-mouse HUD hook did not apply to {activity}.")
    if custom_marker not in text or system_marker not in text:
        raise SystemExit(f"Cursor visibility hooks did not apply to {activity}.")

    activity.write_text(text, encoding="utf-8")
    print(f"PASS: fullscreen SDL SurfaceView and menu-aware OAgin HUD: {activity}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", required=True, type=Path, help="Imported SDLActivity.java")
    args = parser.parse_args()
    patch(args.activity.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
