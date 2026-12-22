#!/usr/bin/env python3
"""Relocate SDL2 and HID JNI symbols to the RTCW-specific Java package."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

UPSTREAM_PREFIX = "org_libsdl_app"
UPSTREAM_PATH = "org/libsdl/app/"


def patch_file(source: Path, package: str) -> None:
    if not source.is_file():
        raise SystemExit(f"SDL2 JNI source is missing: {source}")
    text = source.read_text(encoding="utf-8")
    sdl_registration = "register_methods(" in text and "SDLActivity" in text
    hid_backend = "HID_DEVICE_MANAGER_JAVA_INTERFACE" in text
    if not (sdl_registration or hid_backend):
        raise SystemExit(f"Unsupported SDL2 JNI source layout: {source}")
    prefix = package.replace(".", "_")
    path = package.replace(".", "/") + "/"
    patched = text.replace(UPSTREAM_PREFIX, prefix).replace(UPSTREAM_PATH, path)
    if UPSTREAM_PREFIX in patched or UPSTREAM_PATH in patched:
        raise SystemExit(f"Upstream JNI namespace remains in {source}")
    macros = [line.split() for line in patched.splitlines() if line.lstrip().startswith("#define SDL_JAVA_PREFIX")]
    if len(macros) != 1 or macros[0][:3] != ["#define", "SDL_JAVA_PREFIX", prefix]:
        raise SystemExit(f"SDL_JAVA_PREFIX mismatch in {source}")
    if sdl_registration:
        for class_name in ("SDLActivity", "SDLInputConnection", "SDLAudioManager", "SDLControllerManager"):
            if f'"{path}{class_name}"' not in patched:
                raise SystemExit(f"SDL2 JNI registration is missing {class_name} in {source}")
    if hid_backend and "HID_DEVICE_MANAGER_JAVA_INTERFACE(function)" not in patched:
        raise SystemExit(f"SDL2 HID JNI registration is incomplete in {source}")
    if patched != text:
        source.write_text(patched, encoding="utf-8")
    print(f"PASS: SDL2 JNI namespace is {prefix} ({source.name}).")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java-package", default="com.oagin.rtcw.sdl")
    parser.add_argument("--source", action="append", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+", args.java_package):
        raise SystemExit("Invalid Java package name")
    for source in args.source:
        patch_file(source.resolve(), args.java_package)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
