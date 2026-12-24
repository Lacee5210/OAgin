#!/usr/bin/env python3
"""Give the Quake 4 SDL3 SurfaceView exact bounds inside OAginGameViewport.

The shared viewport constrains SDL's RelativeLayout. This patch makes the
native SurfaceView itself fill that constrained child with exact MATCH_PARENT
layout parameters, rather than relying on RelativeLayout's implicit defaults.
"""
from __future__ import annotations

import argparse
from pathlib import Path

OLD_ADD = "        mLayout.addView(mSurface);"
NEW_ADD = """        RelativeLayout.LayoutParams surfaceLayoutParams = new RelativeLayout.LayoutParams(
                RelativeLayout.LayoutParams.MATCH_PARENT,
                RelativeLayout.LayoutParams.MATCH_PARENT);
        surfaceLayoutParams.addRule(RelativeLayout.ALIGN_PARENT_START);
        surfaceLayoutParams.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        mLayout.addView(mSurface, surfaceLayoutParams);"""


def patch(activity: Path) -> None:
    if not activity.is_file():
        raise SystemExit(f"SDLActivity.java is missing: {activity}")
    source = activity.read_text(encoding="utf-8")
    original = source

    old_count = source.count(OLD_ADD)
    new_count = source.count(NEW_ADD)
    if old_count == 1 and new_count == 0:
        source = source.replace(OLD_ADD, NEW_ADD, 1)
    elif old_count == 0 and new_count == 1:
        pass
    else:
        raise SystemExit(
            f"Unexpected Quake 4 SDL SurfaceView insertion in {activity}: "
            f"implicit={old_count}, exact={new_count}."
        )

    if source.count(OLD_ADD) != 0 or source.count(NEW_ADD) != 1:
        raise SystemExit(f"Quake 4 SurfaceView exact layout patch did not apply once: {activity}.")
    if "import android.widget.RelativeLayout;" not in source:
        raise SystemExit(f"Quake 4 SDLActivity does not import RelativeLayout: {activity}.")
    if "RelativeLayout.LayoutParams.MATCH_PARENT" not in source:
        raise SystemExit(f"Quake 4 SurfaceView is not constrained to MATCH_PARENT: {activity}.")

    if source != original:
        activity.write_text(source, encoding="utf-8")
    print(f"PASS: Quake 4 SDL SurfaceView has explicit MATCH_PARENT bounds: {activity}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", required=True, type=Path, help="Quake 4 SDL3 SDLActivity.java")
    args = parser.parse_args()
    patch(args.activity.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
