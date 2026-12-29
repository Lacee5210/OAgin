#!/usr/bin/env python3
"""Pin openQ4's RmlUi 6.3 Meson dependency to its verified immutable Git commit.

The upstream v0.15.0 wrap uses a GitHub codeload archive whose current bytes no
longer match its recorded SHA-256. Do not weaken the archive hash. Use the
official RmlUi 6.3 tag's verified commit instead, retaining openQ4's existing
Meson packagefiles and six local compatibility patches.
"""
from __future__ import annotations

import argparse
from pathlib import Path

PATCH_ID = "oagin-rmlui-6.3-git-commit-pin-v1"
RMLUI_REPOSITORY = "https://github.com/mikke89/RmlUi.git"
RMLUI_VERSION = "6.3"
RMLUI_COMMIT = "ba95ffe8bfb6370efb2cdcca927eaad4710c5413"

LEGACY_WRAP = """[wrap-file]
directory = RmlUi-6.3
source_url = https://codeload.github.com/mikke89/RmlUi/tar.gz/refs/tags/6.3
source_filename = RmlUi-6.3.tar.gz
source_hash = d977298bb6147610e5984d5db85ddf284020d655a8713913f6982074f1dbdede
patch_directory = rmlui
diff_files = rmlui/projection-geometry.patch, rmlui/positioned-overflow.patch, rmlui/focus-reveal-geometry.patch, rmlui/masked-hit-test.patch, rmlui/hidden-presentation-update.patch, rmlui/suppressed-presentation-render.patch

[provide]
dependency_names = rmlui
"""

PATCHED_WRAP = f"""[wrap-git]
directory = RmlUi-6.3
url = {RMLUI_REPOSITORY}
revision = {RMLUI_COMMIT}
depth = 1
patch_directory = rmlui
diff_files = rmlui/projection-geometry.patch, rmlui/positioned-overflow.patch, rmlui/focus-reveal-geometry.patch, rmlui/masked-hit-test.patch, rmlui/hidden-presentation-update.patch, rmlui/suppressed-presentation-render.patch

[provide]
dependency_names = rmlui
"""


def patch_text(source: str) -> str:
    if source == PATCHED_WRAP:
        return source
    if source != LEGACY_WRAP:
        raise ValueError(
            "Unexpected upstream subprojects/rmlui.wrap content; refusing to "
            "change an unknown dependency pin or patch inventory."
        )
    return PATCHED_WRAP


def patch(path: Path) -> bool:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"RmlUi Meson wrap is missing or unsafe: {path}")
    original = path.read_text(encoding="utf-8")
    updated = patch_text(original)
    if updated == original:
        print(f"PASS: RmlUi {RMLUI_VERSION} Meson wrap already pins {RMLUI_COMMIT}.")
        return False
    path.write_text(updated, encoding="utf-8", newline="\n")
    verified = path.read_text(encoding="utf-8")
    if verified != PATCHED_WRAP:
        raise ValueError("RmlUi Meson wrap failed exact post-write verification.")
    print(
        f"PASS: RmlUi {RMLUI_VERSION} uses official immutable Git commit "
        f"{RMLUI_COMMIT}; upstream patch_directory=rmlui is preserved."
    )
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wrap", required=True, type=Path, help="Pinned openQ4 subprojects/rmlui.wrap")
    args = parser.parse_args()
    try:
        patch(args.wrap.absolute())
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(2, f"ERROR: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
