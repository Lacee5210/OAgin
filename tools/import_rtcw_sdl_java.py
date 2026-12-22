#!/usr/bin/env python3
"""Copy the pinned SDL2 Android Java bridge into RTCW's private Java namespace."""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

UPSTREAM_PACKAGE = "org.libsdl.app"
REQUIRED = {"SDL.java", "SDLActivity.java", "SDLAudioManager.java", "SDLControllerManager.java", "SDLSurface.java"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--package", default="com.oagin.rtcw.sdl")
    args = parser.parse_args()
    source = args.source.resolve()
    destination = args.destination.resolve()
    if not source.is_dir():
        raise SystemExit(f"SDL2 Android Java source directory is missing: {source}")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+", args.package):
        raise SystemExit("Invalid destination Java package")
    files = sorted(source.glob("*.java"))
    names = {path.name for path in files}
    missing = sorted(REQUIRED - names)
    if missing:
        raise SystemExit("SDL2 Java bridge is incomplete; missing: " + ", ".join(missing))
    temporary = destination.with_name(destination.name + ".importing")
    if temporary.exists():
        shutil.rmtree(temporary)
    temporary.mkdir(parents=True)
    for path in files:
        if path.name == "PakCheckActivity.java":
            continue  # The upstream launcher is not used; OAgin performs the data gate.
        text = path.read_text(encoding="utf-8")
        if not re.search(rf"(?m)^\s*package\s+{re.escape(UPSTREAM_PACKAGE)}\s*;", text):
            raise SystemExit(f"Unexpected SDL Java package in {path.name}")
        text = re.sub(rf"(?m)^(\s*package\s+){re.escape(UPSTREAM_PACKAGE)}(\s*;)",
                      rf"\g<1>{args.package}\g<2>", text, count=1)
        text = text.replace(UPSTREAM_PACKAGE + ".", args.package + ".")
        if UPSTREAM_PACKAGE in text:
            raise SystemExit(f"Unrelocated SDL Java package reference remains in {path.name}")
        (temporary / path.name).write_text(text, encoding="utf-8")
    activity = temporary / "SDLActivity.java"
    text = activity.read_text(encoding="utf-8")
    for marker in ("public class SDLActivity", "nativeSetenv", "getLibraries", "getMainSharedObject"):
        if marker not in text:
            raise SystemExit(f"SDLActivity is missing required Android host API: {marker}")
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary.rename(destination)
    print(f"PASS: imported {len(list(destination.glob('*.java')))} SDL2 Java files into {args.package}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
