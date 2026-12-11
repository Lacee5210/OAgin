#!/usr/bin/env python3
"""Remove the obsolete MOGA SDK bridge from the pinned GZDoom touch-controls port.

OAgin does not ship the MOGA controller SDK. Its runtime uses Android's standard
KeyEvent/MotionEvent path and the separate OAgin touch HUD, so the MOGA-only
fragment and overloads must not be compiled into the Android library.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def replace_one(source: str, pattern: str, replacement: str, label: str) -> str:
    updated, count = re.subn(pattern, replacement, source, count=1, flags=re.MULTILINE | re.DOTALL)
    if count != 1:
        raise RuntimeError(f"Expected exactly one pinned upstream {label} block; found {count}.")
    return updated


def patch_runtime(touch_java_root: Path) -> None:
    package = touch_java_root / "com" / "beloko" / "touchcontrols"
    control_path = package / "ControlInterpreter.kt"
    axes_path = package / "GenericAxisValues.kt"
    gamepad_path = package / "GamePadFragment.kt"
    moga_hack_path = package / "MogaHack.kt"

    for required in (control_path, axes_path, gamepad_path, moga_hack_path):
        if not required.is_file():
            raise RuntimeError(f"Required pinned upstream touch-controls source is missing: {required}")

    control = control_path.read_text(encoding="utf-8")
    if control.count("import com.bda.controller.Controller") != 1:
        raise RuntimeError("Expected the pinned MOGA Controller import exactly once.")
    control = control.replace("import com.bda.controller.Controller\n", "", 1)

    control = replace_one(
        control,
        r"^    fun onMogaKeyEvent\(event: com\\.bda\\.controller\\.KeyEvent, pad_version: Int\) \\{.*?^    \\}\\n\\n(?=    // event is kept)",
        "",
        "MOGA key-event handler",
    )
    control = replace_one(
        control,
        r"^    // This is for Moga event\\n    fun onGenericMotionEvent\\(event: com\\.bda\\.controller\\.MotionEvent\\): Boolean \\{.*?^    \\}\\n\\n(?=    fun onGenericMotionEvent\\(event: GenericAxisValues\\))",
        "",
        "MOGA motion-event overload",
    )
    control_path.write_text(control, encoding="utf-8")

    axes = axes_path.read_text(encoding="utf-8")
    axes = replace_one(
        axes,
        r"^    fun setMogaValues\\(event: com\\.bda\\.controller\\.MotionEvent\\) \\{.*?^    \\}\\n",
        "",
        "MOGA axis adapter",
    )
    axes_path.write_text(axes, encoding="utf-8")

    # This fragment exists only to configure the optional MOGA gamepad SDK.
    # OAgin replaces the upstream launcher/settings flow and never instantiates it.
    gamepad_path.unlink()
    moga_hack_path.unlink()

    leftovers: list[str] = []
    for path in sorted((*touch_java_root.rglob("*.kt"), *touch_java_root.rglob("*.java"))):
        source = path.read_text(encoding="utf-8")
        if "com.bda.controller" in source or "onMogaKeyEvent(" in source or "setMogaValues(" in source:
            leftovers.append(str(path.relative_to(touch_java_root)))
    if leftovers:
        raise RuntimeError("Legacy MOGA references remain in imported touch-controls sources: " + ", ".join(leftovers))

    # Assert that the supported Android input routes survived the source patch.
    patched_control = control_path.read_text(encoding="utf-8")
    patched_axes = axes_path.read_text(encoding="utf-8")
    required_android_paths = (
        "fun onTouchEvent(event: MotionEvent)",
        "fun onKeyDown(keyCode: Int, event: KeyEvent?)",
        "fun onKeyUp(keyCode: Int, event: KeyEvent?)",
        "fun onGenericMotionEvent(event: MotionEvent)",
    )
    missing = [item for item in required_android_paths if item not in patched_control]
    if missing or "fun setAndroidValues(event: MotionEvent)" not in patched_axes:
        raise RuntimeError("The standard Android touch/key/axis input path was changed unexpectedly: " + ", ".join(missing))

    print("PASS: removed unsupported legacy MOGA SDK bridge; standard Android input handling is preserved.")


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {Path(sys.argv[0]).name} <touchcontrols-src-main-java>", file=sys.stderr)
        return 2
    try:
        patch_runtime(Path(sys.argv[1]).resolve())
    except (OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
