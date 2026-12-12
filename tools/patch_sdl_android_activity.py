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
            com.oagin.touchcontrols.OaginTouchControlsView.setGameplayModeForActiveView(enabled);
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
    if mouse_count == 1:
        text = text.replace(MOUSE_OLD, MOUSE_NEW, 1)
    elif mouse_count == 0 and "OaginTouchControlsView.setGameplayModeForActiveView(enabled)" not in text:
        raise SystemExit(f"Unexpected SDL relative-mouse callback in {activity}; refusing to continue.")

    if "RelativeLayout.LayoutParams.MATCH_PARENT" not in text:
        raise SystemExit(f"Fullscreen SDL layout patch did not apply to {activity}.")
    if "OaginTouchControlsView.setGameplayModeForActiveView(enabled)" not in text:
        raise SystemExit(f"Menu/gameplay HUD hook did not apply to {activity}.")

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
