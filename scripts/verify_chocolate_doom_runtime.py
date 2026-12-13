#!/usr/bin/env python3
"""Verify Chocolate Doom Android ARM64 ELF files, SDL dependency names and 16 KB loads."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'chocolate-doom-runtime'
MANIFEST = MODULE / 'src/main/assets/chocolate/oagin-chocolate-doom-runtime.json'
EXPECTED = ['libCDSL.so', 'libcdoom.so', 'libcheretic.so', 'libchexen.so', 'libcstrife.so']
SYSTEM = {
    'libandroid.so', 'libc.so', 'libdl.so', 'libm.so', 'liblog.so', 'libz.so',
    'libEGL.so', 'libGLESv1_CM.so', 'libGLESv2.so', 'libGLESv3.so',
    'libOpenSLES.so', 'libaaudio.so', 'libvulkan.so', 'libjnigraphics.so',
    'libmediandk.so', 'libnativewindow.so', 'libsync.so', 'libatomic.so',
    'libunwind.so', 'libOpenMAXAL.so', 'libc++_shared.so',
}


def run(readelf: str, flag: str, path: Path) -> str:
    return subprocess.run([readelf, flag, str(path)], check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def verify_one(path: Path, readelf: str, actual_names: set[str]) -> list[str]:
    issues: list[str] = []
    header = run(readelf, '-h', path)
    for pattern, label in ((r'Class:\s+ELF64', 'ELF64'),
                           (r"Data:\s+2's complement, little endian", 'little-endian'),
                           (r'Machine:\s+AArch64', 'AArch64'),
                           (r'Type:\s+DYN', 'ET_DYN')):
        if not re.search(pattern, header): issues.append(f'not {label}')
    phdr = run(readelf, '-lW', path)
    loads = [line for line in phdr.splitlines() if re.match(r'\s*LOAD\s', line)]
    if not loads: issues.append('no PT_LOAD segments')
    for line in loads:
        fields = line.split()
        try: align = int(fields[-1], 16)
        except (ValueError, IndexError):
            issues.append('cannot parse PT_LOAD alignment'); continue
        if align < 0x4000 or align % 0x4000:
            issues.append(f'PT_LOAD alignment is not 16 KB: {align:#x}')
    dynamic = run(readelf, '-d', path)
    soname = re.search(r'SONAME.*\[([^]]+)\]', dynamic)
    if not soname:
        issues.append('DT_SONAME is missing')
    elif soname.group(1) != path.name:
        issues.append(f'DT_SONAME is {soname.group(1)}, expected {path.name}')
    needed = re.findall(r'Shared library: \[([^]]+)\]', dynamic)
    if path.name in EXPECTED[1:] and 'libCDSL.so' not in needed:
        issues.append('game entrypoint is not linked to namespaced libCDSL.so')
    unresolved = sorted({item for item in needed if item not in actual_names and item not in SYSTEM})
    if unresolved: issues.append('unresolved DT_NEEDED: ' + ', '.join(unresolved))
    if path.name in EXPECTED[1:]:
        symbols = run(readelf, '-Ws', path)
        if not re.search(r'\bSDL_main\b', symbols): issues.append('exported SDL_main entrypoint is missing')
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=MODULE / 'src/main/jniLibs/arm64-v8a')
    parser.add_argument('--readelf', default='llvm-readelf')
    parser.add_argument('--attest', action='store_true', help='write a complete native provenance inventory after all checks pass')
    args = parser.parse_args()
    directory = args.directory.resolve()
    if not directory.is_dir():
        print(f'FAIL: native library directory missing: {directory}')
        return 1
    actual = sorted(path.name for path in directory.glob('*.so'))
    if actual != sorted(EXPECTED):
        print('FAIL: native library inventory mismatch')
        print('  expected:', ', '.join(EXPECTED))
        print('  actual:  ', ', '.join(actual) if actual else '(none)')
        return 1
    names = set(actual)
    failed = False
    hashes = {}
    for name in EXPECTED:
        path = directory / name
        issues = verify_one(path, args.readelf, names)
        if issues:
            failed = True
            print(f'FAIL {name}: ' + '; '.join(issues))
        else:
            hashes[name] = sha256(path)
            print(f'PASS {name}: ELF64/AArch64 ET_DYN, 16 KB PT_LOAD, dependencies and SONAME verified')
    if failed: return 1
    if args.attest:
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        manifest.update({
            'nativeBuildCompleted': True,
            'nativeBuildMethod': 'oagin-cmake-android-ndk',
            'nativeBuildAbi': 'arm64-v8a',
            'native16kAligned': True,
            'nativeLibrariesPackaged': EXPECTED,
            'nativeLibrarySha256': hashes,
            'androidApi29Verified': False,
            'androidDeviceSmokeTested': False,
        })
        MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        print('PASS: native provenance manifest attested from verified ARM64 binary hashes.')
    print('PASS: Chocolate Doom native inventory verified.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
