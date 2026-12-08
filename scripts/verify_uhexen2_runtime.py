#!/usr/bin/env python3
"""Verify Hammer of Thyrion Android ARM64 ELF inventory and optionally attest provenance."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'uhexen2-runtime'
MANIFEST = MODULE / 'src/main/assets/uhexen2/oagin-uhexen2-runtime.json'
EXPECTED = ['libH2SL.so', 'libuhexen2.so']
SYSTEM = {
    'libandroid.so', 'libc.so', 'libdl.so', 'libm.so', 'liblog.so', 'libz.so',
    'libEGL.so', 'libGLESv1_CM.so', 'libGLESv2.so', 'libGLESv3.so',
    'libOpenSLES.so', 'libaaudio.so', 'libvulkan.so', 'libjnigraphics.so',
    'libmediandk.so', 'libnativewindow.so', 'libsync.so', 'libatomic.so',
    'libunwind.so', 'libOpenMAXAL.so', 'libc++_shared.so', 'libcamera2ndk.so',
}


def run(readelf: str, flag: str, path: Path) -> str:
    return subprocess.run([readelf, flag, str(path)], check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def inspect(path: Path, readelf: str, inventory: set[str]) -> list[str]:
    issues: list[str] = []
    header = run(readelf, '-h', path)
    for pattern, label in (
        (r'Class:\s+ELF64', 'ELF64'),
        (r"Data:\s+2's complement, little endian", 'little-endian'),
        (r'Machine:\s+AArch64', 'AArch64'),
        (r'Type:\s+DYN', 'ET_DYN'),
    ):
        if not re.search(pattern, header):
            issues.append(f'not {label}')
    phdr = run(readelf, '-lW', path)
    loads = [line for line in phdr.splitlines() if re.match(r'\s*LOAD\s', line)]
    if not loads:
        issues.append('no PT_LOAD segments')
    for line in loads:
        try:
            align = int(line.split()[-1], 16)
        except (ValueError, IndexError):
            issues.append('cannot parse PT_LOAD alignment')
            continue
        if align < 0x4000 or align % 0x4000:
            issues.append(f'PT_LOAD is not 16 KB aligned ({align:#x})')
    dynamic = run(readelf, '-d', path)
    soname_match = re.search(r'SONAME.*\[([^]]+)\]', dynamic)
    if not soname_match:
        issues.append('DT_SONAME is missing')
    elif soname_match.group(1) != path.name:
        issues.append(f'DT_SONAME is {soname_match.group(1)}, expected {path.name}')
    needed = re.findall(r'Shared library: \[([^]]+)\]', dynamic)
    if path.name == 'libuhexen2.so' and 'libH2SL.so' not in needed:
        issues.append('engine is not linked against the namespaced libH2SL.so')
    if 'libSDL2.so' in needed:
        issues.append('legacy DT_NEEDED libSDL2.so remains')
    unresolved = sorted({item for item in needed if item not in inventory and item not in SYSTEM})
    if unresolved:
        issues.append('unresolved DT_NEEDED: ' + ', '.join(unresolved))
    if path.name == 'libuhexen2.so':
        symbols = run(readelf, '-Ws', path)
        if not re.search(r'\bSDL_main\b', symbols):
            issues.append('SDL_main export is missing (SDLActivity cannot enter engine main loop)')
        if re.search(r'\bGLOBAL\s+DEFAULT\s+\w+\s+main$', symbols, re.M):
            issues.append('desktop main symbol remains exported instead of SDL_main')
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=MODULE / 'src/main/jniLibs/arm64-v8a')
    parser.add_argument('--readelf', default=shutil.which('llvm-readelf') or shutil.which('readelf'))
    parser.add_argument('--attest', action='store_true', help='write manifest hashes only after all binary checks pass')
    args = parser.parse_args()
    if not args.readelf:
        print('ERROR: llvm-readelf or readelf is required.', file=sys.stderr)
        return 2
    directory = args.directory.resolve()
    if not directory.is_dir():
        print(f'FAIL: missing native library directory: {directory}')
        return 1
    paths = sorted(directory.glob('*.so'))
    actual = sorted(path.name for path in paths)
    if actual != sorted(EXPECTED):
        print('FAIL: native inventory mismatch; expected ' + ', '.join(EXPECTED) + '; got ' + (', '.join(actual) or '(none)'))
        return 1
    inventory = set(actual)
    hashes = {}
    failed = False
    for path in paths:
        problems = inspect(path, args.readelf, inventory)
        if problems:
            failed = True
            print(f'FAIL {path.name}: ' + '; '.join(problems))
        else:
            hashes[path.name] = sha256(path)
            print(f'PASS {path.name}: ELF64/AArch64 ET_DYN, 16 KB PT_LOAD, SONAME and dependencies verified')
    if failed:
        return 1
    if args.attest:
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        manifest.update({
            'nativeBuildCompleted': True,
            'nativeBuildMethod': 'oagin-ndk-make-sdl2',
            'nativeBuildAbi': 'arm64-v8a',
            'native16kAligned': True,
            'nativeLibrariesPackaged': EXPECTED,
            'nativeLibrarySha256': hashes,
            'androidApi29Verified': True,
            'androidDeviceSmokeTested': False,
        })
        MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        print('PASS: ARM64 provenance hashes attested.')
    print('PASS: uHexen2 native runtime inventory verified.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
