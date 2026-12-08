#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="${OAGIN_GZDOOM_SOURCE:-$ROOT/third_party/GZDoom-Android-2026}"
APP_MK="$SOURCE/doom/src/main/jni/Application.mk"
MANIFEST="$ROOT/gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json"

if [[ ! -s "$APP_MK" ]]; then
  echo "ERROR: upstream ndk-build Application.mk is missing: $APP_MK" >&2
  exit 2
fi
if [[ ! -s "$MANIFEST" ]]; then
  echo "ERROR: runtime provenance manifest is missing; run scripts/import_gzdoom_runtime.sh first." >&2
  exit 3
fi

# Keep the upstream file intact apart from this one documented NDK r27 setting.
BACKUP="$APP_MK.oagin-original"
if [[ ! -e "$BACKUP" ]]; then cp -p "$APP_MK" "$BACKUP"; fi
python3 - "$APP_MK" <<'PY'
import pathlib, re, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text(errors="strict")
lines = text.splitlines()
pattern = re.compile(r"^\s*APP_SUPPORT_FLEXIBLE_PAGE_SIZES\s*[:?+]?=")
found = False
out = []
for line in lines:
    if pattern.match(line):
        if not found:
            out.append("APP_SUPPORT_FLEXIBLE_PAGE_SIZES := true")
            found = True
        # Remove duplicate assignments so the final value cannot be overridden later.
        continue
    out.append(line)
if not found:
    out.extend(["", "# OAgin patch: NDK r27 16 KB page-size compatibility.",
                "APP_SUPPORT_FLEXIBLE_PAGE_SIZES := true"])
path.write_text("\n".join(out).rstrip() + "\n")
PY

python3 - "$MANIFEST" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text())
patch = "doom/src/main/jni/Application.mk: APP_SUPPORT_FLEXIBLE_PAGE_SIZES := true (NDK r27)"
patches = data.setdefault("oaginBuildPatches", [])
if patch not in patches:
    patches.append(patch)
p.write_text(json.dumps(data, indent=2) + "\n")
PY

echo "Applied the OAgin 16 KB compatibility setting; upstream Application.mk backup: $BACKUP"
