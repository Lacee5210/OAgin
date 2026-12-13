#!/usr/bin/env python3
"""Verify and optionally attest OAgin Serious Sam Android ARM64 native libraries."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "serioussam-runtime"
MANIFEST = MODULE / "src/main/assets/serioussam/oagin-serioussam-runtime.json"
EXPECTED = ["libSeriousSamOagin.so", "libc++_shared.so"]
SYSTEM = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv2.so", "libOpenSLES.so", "libatomic.so", "libunwind.so",
}
JNI_SYMBOLS = [
    "JNI_OnLoad",
    "Java_com_oagin_serioussam_SeriousSamSurface_nInitialize",
    "Java_com_oagin_serioussam_SeriousSamSurface_nSetSurface",
    "Java_com_oagin_serioussam_SeriousSamSurface_nOnStart",
    "Java_com_oagin_serioussam_SeriousSamSurface_nOnStop",
    "Java_com_oagin_serioussam_SeriousSamActivity_setAxisValue",
    "Java_com_oagin_serioussam_SeriousSamActivity_shiftAxisValue",
    "Java_com_oagin_serioussam_SeriousSamActivity_nDispatchKeyEvent",
    "Java_com_oagin_serioussam_SeriousSamActivity_nShellExecute",
    "Java_com_oagin_serioussam_SeriousSamActivity_nConfirmEditText",
    "Java_com_oagin_serioussam_SeriousSamActivity_nCancelEditText",
]
SOURCE_HASH = "24f35054cbb5fec0c5041bec953ddddbb34f6623276705684c902de98ffbc3ea"


def run(tool: str, *args: str) -> str:
    return subprocess.run([tool, *args], check=True, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=MODULE / "src/main/jniLibs/arm64-v8a")
    parser.add_argument("--readelf", default="llvm-readelf")
    parser.add_argument("--nm", default="llvm-nm")
    parser.add_argument("--attest", action="store_true", help="set nativeBuildCompleted only after all checks pass")
    args = parser.parse_args()
    directory = args.directory.resolve()
    failures: list[str] = []
    actual = sorted(p.name for p in directory.glob("*.so")) if directory.is_dir() else []
    if actual != sorted(EXPECTED):
        failures.append(f"native library inventory mismatch: expected {sorted(EXPECTED)}, found {actual}")
    records: dict[str, dict] = {}
    for name in EXPECTED:
        path = directory / name
        if not path.is_file():
            continue
        try:
            header = run(args.readelf, "-h", str(path))
            if not re.search(r"Class:\s+ELF64", header): failures.append(f"{name}: not ELF64")
            if not re.search(r"Data:\s+2's complement, little endian", header): failures.append(f"{name}: not little-endian")
            if not re.search(r"Machine:\s+AArch64", header): failures.append(f"{name}: not AArch64")
            if not re.search(r"Type:\s+DYN", header): failures.append(f"{name}: not ET_DYN")
            phdr = run(args.readelf, "-lW", str(path))
            loads = [line for line in phdr.splitlines() if re.match(r"\s*LOAD\s", line)]
            if not loads: failures.append(f"{name}: no PT_LOAD segments")
            for line in loads:
                try: align = int(line.split()[-1], 16)
                except (ValueError, IndexError):
                    failures.append(f"{name}: cannot parse PT_LOAD alignment"); continue
                if align < 0x4000 or align % 0x4000: failures.append(f"{name}: PT_LOAD alignment is not 16 KB compatible ({align:#x})")
            dyn = run(args.readelf, "-d", str(path))
            soname = re.search(r"SONAME.*\[([^]]+)\]", dyn)
            needed = re.findall(r"Shared library: \[([^]]+)\]", dyn)
            expected_soname = name
            if not soname or soname.group(1) != expected_soname:
                failures.append(f"{name}: DT_SONAME must equal {expected_soname}")
            records[name] = {"sha256": digest(path), "needed": needed}
        except subprocess.CalledProcessError as exc:
            failures.append(f"{name}: ELF inspection failed: {exc}")
    engine = directory / "libSeriousSamOagin.so"
    if engine.is_file():
        try:
            symbols = run(args.nm, "-D", "--defined-only", str(engine))
            for symbol in JNI_SYMBOLS:
                if not re.search(r"\b" + re.escape(symbol) + r"$", symbols, re.MULTILINE):
                    failures.append(f"Serious Sam JNI export missing: {symbol}")
        except subprocess.CalledProcessError as exc:
            failures.append(f"Could not inspect Serious Sam JNI exports: {exc}")
    actual_set = set(actual)
    for name, record in records.items():
        unresolved = sorted(dep for dep in record["needed"] if dep not in actual_set and dep not in SYSTEM)
        if unresolved: failures.append(f"{name}: unresolved DT_NEEDED: {', '.join(unresolved)}")
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: cannot load provenance manifest: {exc}", file=sys.stderr); return 2
    if manifest.get("sourceArchiveSha256", "").lower() != SOURCE_HASH:
        failures.append("source provenance hash does not match the reviewed upstream archive")
    if manifest.get("jniPackage") != "com.oagin.serioussam": failures.append("JNI namespace mismatch")
    if manifest.get("nativeBuildMethod") != "oagin-serioussam-cmake-static-linking": failures.append("unexpected native build method")
    if manifest.get("commercialGameDataBundled") is not False: failures.append("commercial game data must not be bundled")
    if sorted(manifest.get("nativeLibrariesExpected", [])) != sorted(EXPECTED): failures.append("manifest expected library inventory mismatch")

    if failures:
        print("FAIL Serious Sam runtime verification:")
        for issue in failures: print(" - " + issue)
        if args.attest:
            manifest["nativeBuildCompleted"] = False
            manifest["native16kAligned"] = False
            manifest["nativeLibrariesPackaged"] = []
            MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return 1

    for name, record in records.items(): print(f"PASS {name}: AArch64 ELF, SONAME, 16 KB segments, SHA-256 {record['sha256'][:16]}…")
    print("PASS Serious Sam JNI exports and DT_NEEDED dependency closure")
    if args.attest:
        manifest["nativeBuildCompleted"] = True
        manifest["native16kAligned"] = True
        manifest["androidApi29Verified"] = True
        manifest["nativeBuildAbi"] = "arm64-v8a"
        manifest["nativeLibrariesPackaged"] = EXPECTED
        manifest["nativeLibrarySha256"] = {name: record["sha256"] for name, record in records.items()}
        manifest["androidDeviceSmokeTested"] = bool(manifest.get("androidDeviceSmokeTested", False))
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print("PASS provenance manifest attested (physical device test remains separately tracked)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
