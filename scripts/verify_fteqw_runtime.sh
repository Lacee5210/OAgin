#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MODULE="$ROOT/fteqw-runtime"
LIB="$MODULE/src/main/jniLibs/arm64-v8a/libftedroid.so"
MANIFEST="$MODULE/src/main/assets/fte/oagin-fteqw-runtime.json"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"

invalidate_manifest() {
  if [[ -f "$MANIFEST" ]]; then
    python3 - "$MANIFEST" <<'PY_INVALIDATE' >/dev/null 2>&1 || true
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
try:
    data = json.loads(p.read_text())
    data.update(nativeBuildCompleted=False, nativeBuildAbi="", nativeBuildMethod="", native16kAligned=False, nativeLibrariesPackaged=[], nativeLibrarySha256={}, androidApi29Verified=False)
    p.write_text(json.dumps(data, indent=2) + "\n")
except Exception:
    pass
PY_INVALIDATE
  fi
}

on_exit() {
  status=$?
  if (( status != 0 )); then invalidate_manifest; fi
  exit "$status"
}
trap on_exit EXIT

fail() {
  echo "FTEQW verification failed: $*" >&2
  exit 1
}

[[ -f "$LIB" ]] || fail "missing $LIB"
[[ -f "$MANIFEST" ]] || fail "missing runtime provenance manifest"
READELF=""
if [[ -n "$NDK" && -d "$NDK/toolchains/llvm/prebuilt" ]]; then
  # The NDK commonly ships llvm-readelf as a symlink to llvm; include both
  # regular files and symlinks when resolving the tool.
  READELF="$(find "$NDK/toolchains/llvm/prebuilt" \( -type f -o -type l \) -name 'llvm-readelf*' -print -quit 2>/dev/null || true)"
fi
# Fall back to the host binutils readelf; it can inspect AArch64 Android ELF files.
if [[ -z "$READELF" || ! -x "$READELF" ]]; then
  READELF="$(command -v llvm-readelf || command -v readelf || true)"
fi
[[ -n "$READELF" && -x "$READELF" ]] || fail "llvm-readelf/readelf not found (checked NDK and PATH)"

python3 - "$LIB" "$READELF" <<'PY'
from pathlib import Path
import re, subprocess, sys
lib = Path(sys.argv[1])
readelf = sys.argv[2]
def run(*args):
    return subprocess.check_output([readelf, *args, str(lib)], text=True, stderr=subprocess.STDOUT)
header = run('-h')
if not re.search(r'^\s*Class:\s+ELF64\s*$', header, re.M):
    raise SystemExit('ELF class is not ELF64.')
if not re.search(r'^\s*Data:\s+2\'s complement, little endian\s*$', header, re.M):
    raise SystemExit('ELF data encoding is not little-endian.')
if not re.search(r'^\s*Machine:\s+AArch64\s*$', header, re.M):
    raise SystemExit('ELF machine is not AArch64.')
program = run('-lW')
loads = []
for line in program.splitlines():
    if re.match(r'\s*LOAD\s', line):
        match = re.search(r'\s(0x[0-9a-fA-F]+)\s*$', line)
        if not match:
            raise SystemExit(f"Could not parse PT_LOAD alignment: {line}")
        loads.append(int(match.group(1), 16))
if not loads:
    raise SystemExit('No PT_LOAD segments were found.')
if any(value < 0x4000 for value in loads):
    raise SystemExit('At least one PT_LOAD segment is not aligned to 16 KB (0x4000).')
dynamic = run('-d')
needed = re.findall(r'Shared library: \[([^]]+)\]', dynamic)
allowed = {
    'libandroid.so', 'liblog.so', 'libEGL.so', 'libGLESv2.so', 'libOpenSLES.so',
    'libm.so', 'libdl.so', 'libc.so', 'libz.so', 'libmediandk.so', 'libjnigraphics.so',
    'libGLESv1_CM.so', 'libvulkan.so', 'libc++_shared.so'
}
unknown = sorted(set(needed) - allowed)
if unknown:
    raise SystemExit('Unresolved non-platform shared library dependencies: ' + ', '.join(unknown))
print('ELF verified: ELF64 AArch64; PT_LOAD 16 KB alignment; NEEDED=' + ','.join(sorted(set(needed))))
PY

python3 - "$MANIFEST" "$LIB" "$ROOT/fteqw-runtime/src/main/assets/fte" <<'PY'
from pathlib import Path
import hashlib, json, sys
manifest_path, library_path, asset_root = map(Path, sys.argv[1:])
data = json.loads(manifest_path.read_text(encoding='utf-8'))
required = data.get('engineAssets')
hashes = data.get('engineAssetSha256')
if not isinstance(required, list) or not isinstance(hashes, dict) or not required:
    raise SystemExit('Engine asset inventory/checksums are missing.')
for asset in required:
    relative = asset.removeprefix('fte/')
    path = asset_root / relative
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f'Missing engine asset: {asset}')
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if hashes.get(asset) != actual:
        raise SystemExit(f'Engine asset checksum mismatch: {asset}')
if hashlib.sha256(Path('third_party/sources/fteqw-master.zip').read_bytes()).hexdigest() != data.get('sourceArchiveSha256'):
    raise SystemExit('Retained FTEQW source archive does not match its provenance hash.')
data.update(
    nativeBuildCompleted=True,
    nativeBuildAbi='arm64-v8a',
    nativeBuildMethod='oagin-cmake-ndk-r27',
    native16kAligned=True,
    nativeLibrariesPackaged=['libftedroid.so'],
    nativeLibrarySha256={'libftedroid.so': hashlib.sha256(library_path.read_bytes()).hexdigest()},
)
manifest_path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
print('FTEQW provenance updated after native ELF and source-asset verification.')
PY

echo "FTEQW runtime verification passed. Android 10 device smoke-test marker remains unset."
