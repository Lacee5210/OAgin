#!/usr/bin/env python3
"""Wrap SDL's SurfaceView and touch HUD in the measured Android display area.

The game surface keeps the Activity's full available landscape bounds. The
native renderer can therefore derive its FOV from the real device aspect;
this patch does not crop, letterbox or stretch the drawable.
"""
from __future__ import annotations

import argparse
from pathlib import Path

IMPORT = "import com.oagin.touchcontrols.OaginGameViewport;"
OLD_CONTENT = "setContentView(mLayout);"
NEW_CONTENT = "setContentView(new OaginGameViewport(this, mLayout));"
REQUIRED_SURFACE_LAYOUT = "RelativeLayout.LayoutParams.MATCH_PARENT"


def patch(activity: Path) -> None:
    if not activity.is_file():
        raise SystemExit(f"SDLActivity.java is missing: {activity}")
    source = activity.read_text(encoding="utf-8")
    original = source

    package_start = source.find("package ")
    if package_start < 0:
        raise SystemExit(f"Java package declaration is missing: {activity}")
    package_end = source.find("\n", package_start)
    if package_end < 0:
        raise SystemExit(f"Java package declaration is incomplete: {activity}")

    import_count = source.count(IMPORT)
    if import_count == 0:
        source = source[:package_end + 1] + "\n" + IMPORT + source[package_end + 1:]
    elif import_count != 1:
        raise SystemExit(f"Expected one OaginGameViewport import in {activity}; found {import_count}.")

    old_count = source.count(OLD_CONTENT)
    new_count = source.count(NEW_CONTENT)
    if old_count == 1 and new_count == 0:
        source = source.replace(OLD_CONTENT, NEW_CONTENT, 1)
    elif old_count == 0 and new_count == 1:
        pass
    else:
        raise SystemExit(
            f"Unexpected SDL root content view in {activity}: "
            f"direct={old_count}, viewport={new_count}."
        )

    if source.count(IMPORT) != 1 or source.count(NEW_CONTENT) != 1:
        raise SystemExit(f"SDL aspect viewport patch did not apply exactly once: {activity}.")
    if REQUIRED_SURFACE_LAYOUT not in source:
        raise SystemExit(f"SDL SurfaceView must remain MATCH_PARENT inside the aspect viewport: {activity}.")
    if "OaginGameViewport" not in source:
        raise SystemExit(f"SDL root is not wrapped by OaginGameViewport: {activity}.")

    if source != original:
        activity.write_text(source, encoding="utf-8")
    print(f"PASS: SDL SurfaceView and HUD use the full measured OAgin viewport: {activity}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", required=True, type=Path, help="OAgin SDLActivity.java")
    args = parser.parse_args()
    patch(args.activity.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
