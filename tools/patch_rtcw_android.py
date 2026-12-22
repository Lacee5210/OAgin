#!/usr/bin/env python3
"""Apply OAgin-only Android adjustments to the pinned iortcw single-player tree.

The upstream 3DRTCW port patches are applied first. This tool then switches
game-module dlopen names to OAgin-private SONAMEs and avoids writing game files
to the shared external-storage root.
"""
from __future__ import annotations

import argparse
from pathlib import Path


def replace_once(path: Path, old: str, new: str, marker: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        return
    if old not in text:
        raise SystemExit(f"Expected iortcw Android patch anchor is missing ({marker}): {path}")
    path.write_text(text.replace(old, f"/* {marker} */\\n{new}", 1), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    args = parser.parse_args()
    root = args.source.resolve()
    vm = root / "SP/code/qcommon/vm.c"
    sys_main = root / "SP/code/sys/sys_main.c"
    for path in (vm, sys_main):
        if not path.is_file():
            raise SystemExit(f"Not an iortcw source tree; missing {path}")

    replace_once(
        vm,
        'Com_sprintf(filename, sizeof(filename), "lib%s.so", module);',
        '''if (!Q_stricmp(module, "cgame"))
            Q_strncpyz(filename, "libRTCWCG.so", sizeof(filename));
        else if (!Q_stricmp(module, "qagame"))
            Q_strncpyz(filename, "libRTCWQG.so", sizeof(filename));
        else if (!Q_stricmp(module, "ui"))
            Q_strncpyz(filename, "libRTCWUI.so", sizeof(filename));
        else
            Com_sprintf(filename, sizeof(filename), "lib%s.so", module);''',
        "OAGIN_RTCW_ANDROID_GAME_MODULE_SONAMES",
    )
    replace_once(
        sys_main,
        "SDL_AndroidGetExternalStoragePath( )",
        "SDL_AndroidGetInternalStoragePath( )",
        "OAGIN_RTCW_ANDROID_PRIVATE_STORAGE",
    )

    patched_vm = vm.read_text(encoding="utf-8")
    patched_main = sys_main.read_text(encoding="utf-8")
    for name in ("libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so"):
        if name not in patched_vm:
            raise SystemExit(f"OAgin native game-module mapping is missing: {name}")
    if "OAGIN_RTCW_ANDROID_PRIVATE_STORAGE" not in patched_main:
        raise SystemExit("OAgin private-storage patch marker is missing from sys_main.c")
    if "SDL_AndroidGetExternalStoragePath()" in patched_main:
        raise SystemExit("iortcw still uses the shared external-storage path on Android")
    print("PASS: iortcw loads OAgin-private game-module SONAMEs and uses app-private SDL storage.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
