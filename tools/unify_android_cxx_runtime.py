#!/usr/bin/env python3
"""Unify packaged Android libc++_shared.so files after all native engine builds.

The newest pinned NDK runtime is selected as the single APK copy. Before any
replacement, the tool checks ELF64/AArch64/16 KB compatibility and verifies that
the runtime exports the C++ ABI symbols actually imported by each dependent engine.
Per-engine manifests are then updated with the common SHA-256 and exact inventory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "GZDoom": ("gzdoom-runtime", "src/main/assets/oagin-gzdoom-runtime.json"),
    "FTEQW": ("fteqw-runtime", "src/main/assets/fte/oagin-fteqw-runtime.json"),
    "Xash3D": ("xash3d-runtime", "src/main/assets/xash/oagin-xash3d-runtime.json"),
    "OpenJK": ("openjk-runtime", "src/main/assets/openjk/oagin-openjk-runtime.json"),
    "Jedi Outcast MP": ("openjk-runtime", "src/main/assets/openjk/jk2mv/oagin-jk2mv-runtime.json"),
    "Chocolate Doom": ("chocolate-doom-runtime", "src/main/assets/chocolate/oagin-chocolate-doom-runtime.json"),
    "uHexen2": ("uhexen2-runtime", "src/main/assets/uhexen2/oagin-uhexen2-runtime.json"),
    "Serious Sam": ("serioussam-runtime", "src/main/assets/serioussam/oagin-serioussam-runtime.json"),
    "QuakeSpasm": ("quakespasm-runtime", "src/main/assets/quakespasm/oagin-quakespasm-runtime.json"),
    "ioquake3": ("ioquake3-runtime", "src/main/assets/ioquake3/oagin-ioquake3-runtime.json"),
    "dhewm3": ("dhewm3-runtime", "src/main/assets/dhewm3/oagin-dhewm3-runtime.json"),
    "Yamagi Quake II": ("yamagi-runtime", "src/main/assets/yamagi/oagin-yamagi-runtime.json"),
}
LIBRARY_DIRS = {
    "Jedi Outcast MP": "src/main/jniLibs-jk2mv/arm64-v8a",
}
EXTERNAL_LIBRARIES = {
    "Jedi Outcast MP": (
        "openjk-runtime/src/main/jniLibs/arm64-v8a",
        ("libOJK2.so", "libGL.so", "libc++_shared.so"),
    ),
}

CXX_SYMBOL_PREFIXES = (
    "_ZNSt3__1", "_ZNKSt3__1", "_ZTVNSt3__1", "_ZTINSt3__1", "_ZTSNSt3__1", "_ZTTNSt3__1",
    "_ZN10__cxxabiv1", "_ZTVN10__cxxabiv1", "_ZTIN10__cxxabiv1", "_ZTSN10__cxxabiv1",
    "_ZSt", "_Znwm", "_Znam", "_ZdlPv", "_ZdaPv",
    "__cxa_", "__gxx_personality_v0",
)


def run(tool: str, *args: str) -> str:
    try:
        return subprocess.check_output([tool, *args], text=True, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Command failed: {tool} {' '.join(args)}\n{exc.output}") from exc


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def dynamic_symbols(path: Path, readelf: str) -> tuple[set[str], set[str]]:
    output = run(readelf, "--dyn-syms", "-W", str(path))
    defined: set[str] = set()
    undefined: set[str] = set()
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 8 or not fields[0].endswith(":"):
            continue
        index, name = fields[6], fields[7].split("@", 1)[0]
        if not name or name == "0":
            continue
        (undefined if index == "UND" else defined).add(name)
    return defined, undefined


def cxx_abi_symbol(name: str) -> bool:
    base = name.split("@", 1)[0]
    # These three entry points are provided by Android bionic libc, not libc++.
    if base in {"__cxa_atexit", "__cxa_finalize", "__cxa_thread_atexit_impl"}:
        return False
    return base.startswith(CXX_SYMBOL_PREFIXES)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ndk", required=True, help="Pinned NDK root used for the common C++ runtime (use the newest project NDK).")
    parser.add_argument("--readelf", help="NDK llvm-readelf path; defaults to the selected NDK host tool.")
    parser.add_argument("--root", type=Path, default=ROOT, help="OAgin project root (defaults to this script's parent project).")
    args = parser.parse_args()
    project_root = args.root.resolve(strict=True)
    ndk = Path(args.ndk).resolve(strict=True)
    host = {"Linux": "linux-x86_64", "Darwin": "darwin-x86_64", "Windows": "windows-x86_64"}.get(platform.system())
    if not host:
        raise SystemExit(f"Unsupported host for NDK C++ runtime resolution: {platform.system()}")
    suffix = ".exe" if platform.system() == "Windows" else ""
    prebuilt = ndk / "toolchains/llvm/prebuilt" / host
    readelf = args.readelf or str(prebuilt / "bin" / f"llvm-readelf{suffix}")
    runtime = prebuilt / "sysroot/usr/lib/aarch64-linux-android/libc++_shared.so"
    if not runtime.is_file():
        raise SystemExit(f"Pinned NDK libc++_shared.so is missing: {runtime}")
    if not Path(readelf).is_file():
        raise SystemExit(f"NDK llvm-readelf is missing: {readelf}")

    header = run(readelf, "-h", str(runtime))
    if not re.search(r"Class:\s+ELF64", header) or not re.search(r"Data:\s+2's complement, little endian", header) or not re.search(r"Machine:\s+AArch64", header):
        raise SystemExit("Selected NDK libc++_shared.so is not little-endian ELF64/AArch64.")
    if not re.search(r"Type:\s+DYN", header):
        raise SystemExit("Selected NDK libc++_shared.so is not ET_DYN.")
    phdrs = run(readelf, "-lW", str(runtime))
    load_lines = [line for line in phdrs.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not load_lines:
        raise SystemExit("Selected NDK libc++_shared.so has no PT_LOAD segments.")
    for line in load_lines:
        fields = line.split()
        try:
            align = int(fields[-1], 16)
        except (ValueError, IndexError):
            raise SystemExit(f"Could not parse common libc++ PT_LOAD alignment: {line}")
        if align < 0x4000 or align % 0x4000:
            raise SystemExit(f"Common NDK libc++_shared.so is not 16 KB aligned: {align:#x}")

    dynamic = run(readelf, "-d", str(runtime))
    soname = re.search(r"SONAME.*\[([^]]+)\]", dynamic)
    if not soname or soname.group(1) != "libc++_shared.so":
        raise SystemExit("Selected NDK C++ runtime must declare DT_SONAME libc++_shared.so.")
    common_hash = sha256(runtime)
    common_defined, _ = dynamic_symbols(runtime, readelf)
    if not common_defined:
        raise SystemExit("Selected NDK C++ runtime has no exported dynamic symbols.")

    changed: list[tuple[str, Path]] = []
    skipped: list[str] = []
    for engine, (module, manifest_rel) in MODULES.items():
        libdir = project_root / module / LIBRARY_DIRS.get(engine, "src/main/jniLibs/arm64-v8a")
        manifest_path = project_root / module / manifest_rel
        if not libdir.is_dir() or not manifest_path.is_file():
            raise SystemExit(f"{engine}: native library directory or provenance manifest is missing.")
        files = sorted(path for path in libdir.glob("*.so") if path.is_file() and not path.is_symlink())
        if not files:
            raise SystemExit(f"{engine}: no native libraries were built.")
        external_dir, external_names = EXTERNAL_LIBRARIES.get(
            engine, ("", ())
        )
        external_paths = [project_root / external_dir / name for name in external_names]
        missing_external = [path.name for path in external_paths if not path.is_file() or path.is_symlink()]
        if missing_external:
            raise SystemExit(f"{engine}: required shared native dependencies are missing: {missing_external}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = manifest.get("nativeLibrariesExpected")
        packaged = manifest.get("nativeLibrariesPackaged")
        if not isinstance(expected, list) or not all(isinstance(item, str) for item in expected):
            raise SystemExit(f"{engine}: nativeLibrariesExpected is invalid.")
        if not isinstance(packaged, list) or not all(isinstance(item, str) for item in packaged):
            raise SystemExit(f"{engine}: nativeLibrariesPackaged is invalid.")
        if manifest.get("nativeBuildCompleted") is not True or manifest.get("nativeBuildAbi") != "arm64-v8a" or manifest.get("native16kAligned") is not True:
            raise SystemExit(f"{engine}: runtime has not passed its own ARM64/16 KB verification.")
        expected_set, packaged_set = set(expected), set(packaged)
        actual_set = {path.name for path in files}
        external_set = {path.name for path in external_paths}
        combined_actual_set = actual_set | external_set
        if expected_set != packaged_set or combined_actual_set != packaged_set:
            raise SystemExit(
                f"{engine}: native manifest inventory does not match local + shared files "
                f"(expected={sorted(expected_set)}, packaged={sorted(packaged_set)}, "
                f"local={sorted(actual_set)}, shared={sorted(external_set)})."
            )

        needs_shared_cxx = "libc++_shared.so" in expected_set or "libc++_shared.so" in combined_actual_set
        cxx_undefined: set[str] = set()
        for library in files + external_paths:
            if library.name == "libc++_shared.so":
                continue
            lib_dynamic = run(readelf, "-d", str(library))
            needed = set(re.findall(r"Shared library: \[([^]]+)\]", lib_dynamic))
            if "libc++_shared.so" in needed:
                needs_shared_cxx = True
                _, undefined = dynamic_symbols(library, readelf)
                cxx_undefined.update(symbol for symbol in undefined if cxx_abi_symbol(symbol))

        if not needs_shared_cxx:
            skipped.append(engine)
            continue
        missing_symbols = sorted(symbol for symbol in cxx_undefined if symbol not in common_defined)
        if missing_symbols:
            preview = ", ".join(missing_symbols[:16])
            suffix_text = f" (and {len(missing_symbols)-16} more)" if len(missing_symbols) > 16 else ""
            raise SystemExit(f"{engine}: selected NDK C++ runtime does not export required ABI symbols: {preview}{suffix_text}")

        if "libc++_shared.so" in external_set:
            target = next(path for path in external_paths if path.name == "libc++_shared.so")
            if sha256(target) != common_hash:
                shutil.copy2(runtime, target)
        else:
            target = libdir / "libc++_shared.so"
            shutil.copy2(runtime, target)
        expected_set.add("libc++_shared.so")
        packaged_set.add("libc++_shared.so")
        manifest["nativeLibrariesExpected"] = sorted(expected_set)
        manifest["nativeLibrariesPackaged"] = sorted(packaged_set)
        hashes = manifest.get("nativeLibrarySha256")
        if not isinstance(hashes, dict):
            hashes = {}
        hashes["libc++_shared.so"] = common_hash
        manifest["nativeLibrarySha256"] = hashes
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        changed.append((engine, target))

    print(f"Common NDK C++ runtime: {runtime}")
    print(f"SHA-256: {common_hash}")
    for engine, target in changed:
        print(f"PASS {engine}: replaced libc++_shared.so; ABI imports verified; manifest hash updated")
    for engine in skipped:
        print(f"SKIP {engine}: no shared libc++ runtime dependency")
    print(f"Unified shared C++ runtime in {len(changed)} runtime module(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
