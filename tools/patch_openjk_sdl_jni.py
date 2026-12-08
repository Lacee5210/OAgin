#!/usr/bin/env python3
"""Relocate SDL2 Android JNI registrations to OAgin's private Java package.

SDLActivity is imported into com.oagin.openjk.sdl to avoid duplicate Java
classes from another runtime in the merged APK. SDL's native JNI registration
must use the same package. This patch is version-checked, idempotent, and
fails closed when upstream SDL source changes unexpectedly.
"""
from __future__ import annotations

import argparse
from pathlib import Path

UPSTREAM_PREFIX = "org_libsdl_app"
OAGIN_PREFIX = "com_oagin_openjk_sdl"
UPSTREAM_PATH = "org/libsdl/app/"
OAGIN_PATH = "com/oagin/openjk/sdl/"
REQUIRED_CLASSES = (
    "SDLActivity", "SDLInputConnection", "SDLAudioManager", "SDLControllerManager",
)


def patch_file(source: Path) -> None:
    if not source.is_file():
        raise SystemExit(f"SDL2 native JNI source is missing: {source}")
    text = source.read_text(encoding="utf-8")
    if OAGIN_PREFIX in text and OAGIN_PATH in text and UPSTREAM_PREFIX not in text and UPSTREAM_PATH not in text:
        patched = text
    else:
        if UPSTREAM_PREFIX not in text or UPSTREAM_PATH not in text:
            raise SystemExit(
                "SDL2 JNI source does not match the expected upstream package anchors; "
                "refusing an unverified patch."
            )
        patched = text.replace(UPSTREAM_PREFIX, OAGIN_PREFIX)
        patched = patched.replace(UPSTREAM_PATH, OAGIN_PATH)
    if UPSTREAM_PREFIX in patched or UPSTREAM_PATH in patched:
        raise SystemExit("SDL2 JNI source still contains upstream package identifiers.")
    # Upstream SDL aligns macro values with several spaces; compare tokens,
    # not a single literal whitespace layout.
    prefix_macros = [
        line.split()
        for line in patched.splitlines()
        if line.lstrip().startswith("#define SDL_JAVA_PREFIX")
    ]
    if len(prefix_macros) != 1 or prefix_macros[0][:3] != ["#define", "SDL_JAVA_PREFIX", OAGIN_PREFIX]:
        raise SystemExit("SDL2 JNI prefix macro does not match the relocated Java package.")
    for java_class in REQUIRED_CLASSES:
        if f'"{OAGIN_PATH}{java_class}"' not in patched:
            raise SystemExit(f"SDL2 JNI registration is missing {java_class}.")
    if patched != text:
        source.write_text(patched, encoding="utf-8")
    print(f"PASS: SDL2 native JNI registration matches {OAGIN_PATH} ({source.name}).")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path,
                        help="SDL2 src/core/android/SDL_android.c")
    args = parser.parse_args()
    patch_file(args.source.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
