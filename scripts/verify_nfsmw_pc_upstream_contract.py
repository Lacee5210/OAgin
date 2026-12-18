#!/usr/bin/env python3
"""Fail-closed audit of the pinned upstream PC NFS MW Android host contract."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List


EXPECTED_JNI_METHODS = frozenset({
    "nativeGamepadUsed",
    "nativeKey",
    "nativeDrivingControls",
    "nativeTakeNotice",
    "nativePointer",
    "nativeTypeText",
    "nativeLanguage",
    "nativeResolution",
    "nativeFrameLimit",
    "nativeGamepadConnected",
    "nativeGamepadDevices",
    "nativeWidescreen",
    "nativeMods",
    "nativeNetworkIdentity",
    "nativeOnlineServer",
    "nativeMinimapTop",
    "nativeBackBuffers",
    "nativeCpuTextures",
    "nativeGpuDriver",
})

EXPECTED_GAME_DIRECTORIES = (
    "CARS",
    "FRONTEND",
    "GLOBAL",
    "LANGUAGES",
    "MOVIES",
    "NIS",
    "SOUND",
    "TRACKS",
)

JNI_PREFIX = "Java_com_nfsmw_androidevolved_GameActivity_"


def _read(path: Path, label: str, errors: List[str]) -> str:
    if not path.is_file():
        errors.append("missing upstream source file: " + label)
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as failure:
        errors.append("cannot read upstream source file " + label + ": " + str(failure))
        return ""


def inspect_source_tree(source_root: Path) -> List[str]:
    """Return all upstream host-contract violations; an empty list means the pin matches."""
    root = Path(source_root)
    cpp = root / "android/app/src/main/cpp"
    java = root / "android/app/src/main/java/com/nfsmw/androidevolved/GameActivity.java"
    manifest = root / "android/app/src/main/AndroidManifest.xml"

    errors: List[str] = []
    main_cpp = _read(cpp / "main.cpp", "android/app/src/main/cpp/main.cpp", errors)
    game_data = _read(cpp / "game_data.h", "android/app/src/main/cpp/game_data.h", errors)
    cmake = _read(cpp / "CMakeLists.txt", "android/app/src/main/cpp/CMakeLists.txt", errors)
    activity = _read(java, "android/app/src/main/java/com/nfsmw/androidevolved/GameActivity.java", errors)
    android_manifest = _read(manifest, "android/app/src/main/AndroidManifest.xml", errors)

    if "void android_main(android_app* app)" not in main_cpp:
        errors.append("native entrypoint changed: expected android_main(android_app*)")
    if "ALooper_pollOnce" not in main_cpp or "app->onAppCmd" not in main_cpp:
        errors.append("NativeActivity event-loop contract changed: ALooper/onAppCmd not found")

    actual_methods = set(re.findall(
        re.escape(JNI_PREFIX) + r"([A-Za-z0-9_]+)\s*\(",
        main_cpp,
    ))
    missing_methods = sorted(EXPECTED_JNI_METHODS - actual_methods)
    unexpected_methods = sorted(actual_methods - EXPECTED_JNI_METHODS)
    if missing_methods:
        errors.append("upstream JNI methods missing: " + ", ".join(missing_methods))
    if unexpected_methods:
        errors.append("upstream JNI methods changed; re-audit required: " + ", ".join(unexpected_methods))

    if not re.search(r"class\s+GameActivity\s+extends\s+NativeActivity", activity):
        errors.append("Java host is no longer GameActivity extends NativeActivity")
    if 'System.loadLibrary("nfsmw_android")' not in activity:
        errors.append("Java host no longer loads libnfsmw_android")

    if 'android:name="android.app.lib_name"' not in android_manifest or \
            'android:value="nfsmw_android"' not in android_manifest:
        errors.append("AndroidManifest NativeActivity library metadata changed")

    if "add_library(nfsmw_android" not in cmake:
        errors.append("CMake no longer declares the nfsmw_android target")
    if "native_app_glue" not in cmake or "-uANativeActivity_onCreate" not in cmake:
        errors.append("CMake NativeActivity/native_app_glue entrypoint contract changed")

    expected_root = 'constexpr const char* kGameRoot = "/storage/emulated/0/nfsmw";'
    if expected_root not in game_data:
        errors.append("game_data.h game-root contract changed; inspect before adapting OAgin profile-path handoff")
    if "checkGameData()" not in game_data:
        errors.append("game_data.h no longer exposes the expected game-data preflight")
    for directory in EXPECTED_GAME_DIRECTORIES:
        if '"' + directory + '"' not in game_data:
            errors.append("game-data preflight no longer checks directory: " + directory)

    if 'std::string(kGameRoot) + "/speed.exe"' not in main_cpp:
        errors.append("native boot path no longer launches speed.exe beneath kGameRoot")

    return errors


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path,
                        help="root of the pinned nfsmwpc-recompiled checkout")
    args = parser.parse_args(argv)

    errors = inspect_source_tree(args.source)
    if errors:
        for error in errors:
            print("ERROR: " + error, file=sys.stderr)
        print("FAIL: upstream PC NativeActivity host contract changed; do not continue the build.",
              file=sys.stderr)
        return 2

    print("PASS: pinned PC NativeActivity entrypoint and manifest match.")
    print("PASS: all %d expected Java JNI callbacks are present." % len(EXPECTED_JNI_METHODS))
    print("PASS: hard-coded game-root and all %d native data-folder checks match." %
          len(EXPECTED_GAME_DIRECTORIES))
    print("NOTE: this is a source-contract check, not an OAgin host integration or gameplay test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
