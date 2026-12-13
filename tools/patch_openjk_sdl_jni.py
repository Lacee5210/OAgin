#!/usr/bin/env python3
"""Relocate every SDL2 Android JNI entry point to OAgin's private Java package.

SDLActivity and HIDDeviceManager are both imported into com.oagin.openjk.sdl.
The core SDL JNI registration and the separate hidapi JNI exports must use
that same namespace. The patch is version-checked, idempotent and fails
closed when an unexpected upstream source layout is encountered.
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
REQUIRED_HID_METHODS = ("HIDDeviceRegisterCallback", "HIDDeviceReleaseCallback")


def patch_file(source: Path) -> None:
    if not source.is_file():
        raise SystemExit(f"SDL2 native JNI source is missing: {source}")
    original = source.read_text(encoding="utf-8")
    is_sdl_registration = "register_methods(" in original and "SDLActivity" in original
    is_hid_backend = "HID_DEVICE_MANAGER_JAVA_INTERFACE" in original
    if not (is_sdl_registration or is_hid_backend):
        raise SystemExit(
            f"Unsupported SDL2 JNI source layout in {source.name}; "
            "expected SDLActivity registration or HIDDeviceManager JNI exports."
        )

    patched = original.replace(UPSTREAM_PREFIX, OAGIN_PREFIX)
    patched = patched.replace(UPSTREAM_PATH, OAGIN_PATH)
    if UPSTREAM_PREFIX in patched or UPSTREAM_PATH in patched:
        raise SystemExit(f"SDL2 JNI source still contains upstream package identifiers: {source}")

    prefix_macros = [
        line.split()
        for line in patched.splitlines()
        if line.lstrip().startswith("#define SDL_JAVA_PREFIX")
    ]
    if len(prefix_macros) != 1 or prefix_macros[0][:3] != ["#define", "SDL_JAVA_PREFIX", OAGIN_PREFIX]:
        raise SystemExit(
            f"SDL2 JNI prefix macro in {source.name} does not match the relocated Java package."
        )

    if is_sdl_registration:
        for java_class in REQUIRED_CLASSES:
            if f'"{OAGIN_PATH}{java_class}"' not in patched:
                raise SystemExit(f"SDL2 JNI registration is missing {java_class} in {source.name}.")

    if is_hid_backend:
        if "HID_DEVICE_MANAGER_JAVA_INTERFACE(function)" not in patched:
            raise SystemExit(f"SDL2 HID JNI interface macro is missing in {source.name}.")
        for method in REQUIRED_HID_METHODS:
            if method not in patched:
                raise SystemExit(f"SDL2 HID JNI export {method} is missing in {source.name}.")

    if patched != original:
        source.write_text(patched, encoding="utf-8")
    print(f"PASS: SDL2 JNI namespace matches {OAGIN_PREFIX} ({source.name}).")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source", required=True, action="append", type=Path,
        help="SDL2 native JNI source; repeat for SDL_android.c and hidapi/android/hid.cpp",
    )
    args = parser.parse_args()
    for source in args.source:
        patch_file(source.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
