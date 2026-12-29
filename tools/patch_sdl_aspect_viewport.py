#!/usr/bin/env python3
"""Wrap SDL's SurfaceView and touch HUD in an OAgin viewport.

The default mode is a centered 16:9 viewport. The optional --native-aspect mode
is reserved for engines whose gameplay FOV has been validated against ultrawide
drawables; Quake 4 currently uses the default centered 16:9 mode.
"""
from __future__ import annotations

import argparse
from pathlib import Path

IMPORT = "import com.oagin.touchcontrols.OaginGameViewport;"
OLD_CONTENT = "setContentView(mLayout);"
NEW_CONTENT = "setContentView(new OaginGameViewport(this, mLayout));"
NATIVE_ASPECT_CONTENT = "setContentView(new OaginGameViewport(this, mLayout, true));"
REQUIRED_SURFACE_LAYOUT = "RelativeLayout.LayoutParams.MATCH_PARENT"


def patch(activity: Path, *, native_aspect: bool = False) -> None:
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

    desired_content = NATIVE_ASPECT_CONTENT if native_aspect else NEW_CONTENT
    content_forms = (OLD_CONTENT, NEW_CONTENT, NATIVE_ASPECT_CONTENT)
    counts = {form: source.count(form) for form in content_forms}
    total = sum(counts.values())
    if total != 1:
        raise SystemExit(
            f"Unexpected SDL root content view in {activity}: "
            + ", ".join(f"{form!r}={count}" for form, count in counts.items())
        )
    existing_content = next(form for form, count in counts.items() if count == 1)
    if existing_content != desired_content:
        source = source.replace(existing_content, desired_content, 1)

    if source.count(IMPORT) != 1 or source.count(desired_content) != 1:
        raise SystemExit(f"SDL viewport patch did not apply exactly once: {activity}.")
    if sum(source.count(form) for form in content_forms) != 1:
        raise SystemExit(f"SDL Activity contains duplicate viewport roots: {activity}.")
    if REQUIRED_SURFACE_LAYOUT not in source:
        raise SystemExit(f"SDL SurfaceView must remain MATCH_PARENT inside the OAgin viewport: {activity}.")

    if source != original:
        activity.write_text(source, encoding="utf-8")
    mode = "full native display aspect" if native_aspect else "centered 16:9"
    print(f"PASS: SDL SurfaceView and HUD use the {mode} OAgin viewport: {activity}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", required=True, type=Path, help="OAgin SDLActivity.java")
    parser.add_argument(
        "--native-aspect",
        action="store_true",
        help="use the complete measured Android display aspect; this may widen gameplay FOV on ultrawide screens",
    )
    args = parser.parse_args()
    patch(args.activity.resolve(), native_aspect=args.native_aspect)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
