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


def patch_hid_source(source: Path) -> None:
    """Relocate HIDAPI JNI callbacks to the same package as HIDDeviceManager.java."""
    if not source.is_file():
        raise SystemExit(f"SDL2 Android HIDAPI JNI source is missing: {source}")
    text = source.read_text(encoding="utf-8")
    macro_lines = [
        line.split()
        for line in text.splitlines()
        if line.lstrip().startswith("#define SDL_JAVA_PREFIX")
    ]
    if len(macro_lines) != 1 or len(macro_lines[0]) < 3:
        raise SystemExit("SDL2 HIDAPI JNI source has no unique SDL_JAVA_PREFIX macro.")
    prefix = macro_lines[0][2]
    if prefix == UPSTREAM_PREFIX:
        patched = text.replace(UPSTREAM_PREFIX, OAGIN_PREFIX)
    elif prefix == OAGIN_PREFIX and UPSTREAM_PREFIX not in text:
        patched = text
    else:
        raise SystemExit(
            "SDL2 HIDAPI JNI source does not match the expected upstream package anchor; "
            "refusing an unverified patch."
        )
    patched_macros = [
        line.split()
        for line in patched.splitlines()
        if line.lstrip().startswith("#define SDL_JAVA_PREFIX")
    ]
    if (len(patched_macros) != 1
            or patched_macros[0][:3] != ["#define", "SDL_JAVA_PREFIX", OAGIN_PREFIX]):
        raise SystemExit("SDL2 HIDAPI JNI prefix does not match the relocated Java package.")
    required_callbacks = (
        "HIDDeviceRegisterCallback", "HIDDeviceReleaseCallback", "HIDDeviceConnected",
        "HIDDeviceOpenPending", "HIDDeviceOpenResult", "HIDDeviceDisconnected",
        "HIDDeviceInputReport", "HIDDeviceFeatureReport",
    )
    if "HID_DEVICE_MANAGER_JAVA_INTERFACE" not in patched:
        raise SystemExit("SDL2 HIDAPI JNI interface macro is missing.")
    for callback in required_callbacks:
        if f"HID_DEVICE_MANAGER_JAVA_INTERFACE({callback})" not in patched:
            raise SystemExit(f"SDL2 HIDAPI JNI registration is missing {callback}.")
    if patched != text:
        source.write_text(patched, encoding="utf-8")
    print(f"PASS: SDL2 HIDAPI JNI registration matches {OAGIN_PREFIX} ({source.name}).")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path,
                        help="SDL2 src/core/android/SDL_android.c")
    parser.add_argument("--hid-source", type=Path,
                        help="SDL2 src/hidapi/android/hid.cpp")
    args = parser.parse_args()
    patch_file(args.source.resolve())
    if args.hid_source is not None:
        patch_hid_source(args.hid_source.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
