#!/usr/bin/env python3
"""Patch the upstream GZDoom Game Activity to load OAgin Engine Cores."""

from __future__ import annotations

import argparse
from pathlib import Path

MARKER = "// OAGIN_ENGINE_CORE_HOST_V1"
IMPORT = "import com.oagin.gzdoom.runtime.OAginEngineCoreBridge"
METHODS = """    // OAGIN_ENGINE_CORE_HOST_V1
    // A downloaded Core is loaded inside the dedicated :GzdoomGame process.
    // No Core installed means the verified APK-bundled runtime remains the fallback.
    override fun loadLibraries() {
        if (!OAginEngineCoreBridge.loadInstalledCoreLibraries(this)) {
            super.loadLibraries()
        }
    }

    override fun getMainSharedObject(): String {
        return OAginEngineCoreBridge.mainSharedObject(this) ?: super.getMainSharedObject()
    }

"""

def patch(path: Path) -> None:
    if not path.is_file():
        raise SystemExit(f"ERROR: GZDoom Game.kt is missing: {path}")
    source = path.read_text(encoding="utf-8")
    if MARKER in source:
        required = (
            IMPORT,
            "override fun loadLibraries()",
            "OAginEngineCoreBridge.loadInstalledCoreLibraries(this)",
            "override fun getMainSharedObject(): String",
            "OAginEngineCoreBridge.mainSharedObject(this)",
        )
        missing = [item for item in required if item not in source]
        if missing:
            raise SystemExit("ERROR: partial/stale GZDoom Core host patch: " + ", ".join(missing))
        print("PASS: GZDoom Game.kt already contains the verified OAgin Core host patch.")
        return

    class_line = "class Game : SDLActivity() {"
    if source.count(class_line) != 1:
        raise SystemExit("ERROR: unexpected upstream Game.kt class declaration; refusing to patch.")
    if "override fun loadLibraries()" in source or "override fun getMainSharedObject()" in source:
        raise SystemExit("ERROR: GZDoom Game.kt already overrides a Core host method without the OAgin marker.")

    if IMPORT not in source:
        source = source.replace(
            "import org.libsdl.app2012.SDLActivity\n",
            "import org.libsdl.app2012.SDLActivity\n" + IMPORT + "\n",
        )
    if IMPORT not in source:
        raise SystemExit("ERROR: could not add the OAgin Core bridge import to Game.kt.")

    source = source.replace(class_line, class_line + "\n\n" + METHODS.rstrip() + "\n", 1)
    if MARKER not in source or "override fun loadLibraries()" not in source:
        raise SystemExit("ERROR: GZDoom Core host patch did not apply.")
    path.write_text(source, encoding="utf-8")
    print("PASS: GZDoom Game.kt now loads verified private Engine Cores with APK fallback.")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("game_kt", type=Path)
    args = parser.parse_args()
    patch(args.game_kt)

if __name__ == "__main__":
    main()
