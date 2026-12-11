#!/usr/bin/env python3
"""Audit every integrated OAgin engine runtime for Android arm64-v8a readiness.

This audit deliberately distinguishes an ABI filter from a built runtime. A
runtime is complete only when its signed-off manifest, native-library inventory,
ELF architecture and 16 KB segment alignment all agree.
"""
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
ENGINES = {
    "GZDoom": {
        "module": "gzdoom-runtime",
        "manifest": "src/main/assets/oagin-gzdoom-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "FTEQW": {
        "module": "fteqw-runtime",
        "manifest": "src/main/assets/fte/oagin-fteqw-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "Xash3D": {
        "module": "xash3d-runtime",
        "manifest": "src/main/assets/xash/oagin-xash3d-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "OpenJK": {
        "module": "openjk-runtime",
        "manifest": "src/main/assets/openjk/oagin-openjk-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "Jedi Outcast MP": {
        "module": "openjk-runtime",
        "manifest": "src/main/assets/openjk/jk2mv/oagin-jk2mv-runtime.json",
        "library_dir": "src/main/jniLibs-jk2mv/arm64-v8a",
        "external_libraries": ["libOJK2.so", "libGL.so", "libc++_shared.so"],
    },
    "Chocolate Doom": {
        "module": "chocolate-doom-runtime",
        "manifest": "src/main/assets/chocolate/oagin-chocolate-doom-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "uHexen2": {
        "module": "uhexen2-runtime",
        "manifest": "src/main/assets/uhexen2/oagin-uhexen2-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "Serious Sam": {
        "module": "serioussam-runtime",
        "manifest": "src/main/assets/serioussam/oagin-serioussam-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "QuakeSpasm": {
        "module": "quakespasm-runtime",
        "manifest": "src/main/assets/quakespasm/oagin-quakespasm-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "ioquake3": {
        "module": "ioquake3-runtime",
        "manifest": "src/main/assets/ioquake3/oagin-ioquake3-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "dhewm3": {
        "module": "dhewm3-runtime",
        "manifest": "src/main/assets/dhewm3/oagin-dhewm3-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "Yamagi Quake II": {
        "module": "yamagi-runtime",
        "manifest": "src/main/assets/yamagi/oagin-yamagi-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
}
SYSTEM_LIBRARIES = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libvulkan.so", "libjnigraphics.so",
    "libmediandk.so", "libnativewindow.so", "libsync.so", "libcamera2ndk.so",
    "libatomic.so", "libbinder_ndk.so", "libc.so", "libdl.so", "libm.so",
    "liblog.so", "libz.so", "libGLESv3.so", "libOpenMAXAL.so",
    "libOpenSLES.so", "libatomic.so", "libunwind.so", "libbinder_ndk.so",
    "libamidi.so", "libneuralnetworks.so", "libstdc++.so",
}
SDL_ALIASES = {
    "GZDoom": ("libGZDM.so", "GZDM", "com.oagin.gzdoom.sdl"),
    "Xash3D": ("libXSH2.so", "XSH2", "org.libsdl.app"),
    "OpenJK": ("libOJK2.so", "OJK2", "com.oagin.openjk.sdl"),
    "Chocolate Doom": ("libCDSL.so", "CDSL", "com.oagin.chocdoom.sdl"),
    "uHexen2": ("libH2SL.so", "H2SL", "com.oagin.uhexen2.sdl"),
    "QuakeSpasm": ("libQS2S.so", "QS2S", "com.oagin.quakespasm.sdl"),
    "ioquake3": ("libQ3SL.so", "Q3SL", "com.oagin.ioquake3.sdl"),
    "dhewm3": ("libD3SL.so", "D3SL", "com.oagin.dhewm3.sdl"),
    "Yamagi Quake II": ("libYQ2S.so", "YQ2S", "com.oagin.yamagi.sdl"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_elf(path: Path, readelf: str) -> list[str]:
    issues: list[str] = []
    header = subprocess.run([readelf, "-h", str(path)], check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    if "Class:                             ELF64" not in header and not re.search(r"Class:\s+ELF64", header):
        issues.append("not ELF64")
    if not re.search(r"Data:\s+2's complement, little endian", header):
        issues.append("not little-endian")
    if not re.search(r"Machine:\s+AArch64", header):
        issues.append("not AArch64")
    if not re.search(r"Type:\s+DYN", header):
        issues.append("not ET_DYN")

    program_headers = subprocess.run([readelf, "-lW", str(path)], check=True, text=True,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    load_lines = [line for line in program_headers.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not load_lines:
        issues.append("no PT_LOAD segment")
    for line in load_lines:
        tokens = line.split()
        try:
            alignment = int(tokens[-1], 16)
        except (ValueError, IndexError):
            issues.append("could not parse PT_LOAD alignment")
            continue
        if alignment < 0x4000 or alignment % 0x4000:
            issues.append(f"PT_LOAD alignment below 16 KB ({alignment:#x})")
    return issues


def inspect_dynamic(path: Path, readelf: str) -> tuple[str | None, list[str]]:
    output = subprocess.run([readelf, "-d", str(path)], check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    soname_match = re.search(r"SONAME.*\[([^]]+)\]", output)
    needed = re.findall(r"Shared library: \[([^]]+)\]", output)
    return (soname_match.group(1) if soname_match else None), needed


def read_json(path: Path) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-all", action="store_true",
                        help="return failure unless every integrated runtime is built and verified")
    parser.add_argument("--readelf", default=shutil.which("llvm-readelf") or shutil.which("readelf"),
                        help="ELF inspection tool (default: llvm-readelf or readelf from PATH)")
    args = parser.parse_args()
    if not args.readelf:
        print("ERROR: llvm-readelf or readelf is required.", file=sys.stderr)
        return 2

    settings = (ROOT / "settings.gradle").read_text(encoding="utf-8")
    app_gradle = (ROOT / "app/build.gradle").read_text(encoding="utf-8")
    if "abiFilters 'arm64-v8a'" not in app_gradle:
        print("FAIL app: arm64-v8a ABI filter missing")
        return 2
    incomplete: list[str] = []
    all_libs: dict[str, list[tuple[str, Path, str]]] = {}
    declared_owners: dict[str, list[str]] = {}
    declared_hashes: dict[str, list[tuple[str, str | None]]] = {}
    declared_ready: dict[str, list[bool]] = {}

    for engine, spec in ENGINES.items():
        module = spec["module"]
        gradle_path = ROOT / module / "build.gradle"
        manifest_path = ROOT / module / spec["manifest"]
        libdir = ROOT / module / spec["library_dir"]
        failures: list[str] = []
        if f":{module}" not in settings:
            failures.append("runtime module is not included in settings.gradle")
        if not gradle_path.is_file() or "abiFilters 'arm64-v8a'" not in gradle_path.read_text(encoding="utf-8"):
            failures.append("Gradle module does not restrict native ABI to arm64-v8a")
        manifest = read_json(manifest_path)
        if manifest is None:
            failures.append("runtime provenance manifest missing or invalid")
            manifest = {}
        completed = manifest.get("nativeBuildCompleted") is True
        aligned = manifest.get("native16kAligned") is True
        abi = manifest.get("nativeBuildAbi") == "arm64-v8a"
        expected = manifest.get("nativeLibrariesExpected", [])
        packaged = manifest.get("nativeLibrariesPackaged", [])
        actual_paths = sorted(libdir.glob("*.so")) if libdir.is_dir() else []
        actual = [path.name for path in actual_paths]
        if not isinstance(expected, list) or not expected or not all(isinstance(x, str) for x in expected):
            failures.append("manifest has no valid nativeLibrariesExpected inventory")
            expected = []
        if not isinstance(packaged, list) or not all(isinstance(x, str) for x in packaged):
            failures.append("manifest nativeLibrariesPackaged is malformed")
            packaged = []
        manifest_hashes = manifest.get("nativeLibrarySha256", {})
        if not isinstance(manifest_hashes, dict):
            manifest_hashes = {}
        for library in expected:
            declared_owners.setdefault(library, []).append(engine)
            declared_hashes.setdefault(library, []).append((engine, manifest_hashes.get(library)))
            declared_ready.setdefault(library, []).append(completed and aligned and abi)

        if engine in SDL_ALIASES:
            alias, loader_name, java_package = SDL_ALIASES[engine]
            if manifest.get("sdlJavaPackage") != java_package:
                failures.append(f"SDL Java package must be isolated as {java_package}")
            if manifest.get("sdlSoname") != alias:
                failures.append(f"SDL manifest SONAME must be {alias}")
            if manifest.get("sdlLoadLibraryName") != loader_name:
                failures.append(f"SDL Java loader must request {loader_name}")
            if alias not in expected:
                failures.append(f"native library inventory does not contain engine SDL SONAME {alias}")
            if "libSDL2.so" in expected:
                failures.append("legacy duplicate libSDL2.so is forbidden; use the engine-specific SDL SONAME")

        if not completed:
            failures.append("nativeBuildCompleted is not true")
        if not aligned:
            failures.append("native16kAligned is not true")
        if not abi:
            failures.append("nativeBuildAbi is not arm64-v8a")
        if completed and sorted(packaged) != sorted(expected):
            failures.append("manifest expected/packaged library inventories differ")
        external_libraries = set(spec.get("external_libraries", []))
        shared_openjk_dir = ROOT / "openjk-runtime/src/main/jniLibs/arm64-v8a"
        external_paths = [shared_openjk_dir / name for name in sorted(external_libraries)
                          if (shared_openjk_dir / name).is_file()]
        external_names = {path.name for path in external_paths}
        actual_names = {path.name for path in actual_paths}
        combined_names = actual_names | external_names
        if completed and sorted(actual_names | external_names) != sorted(packaged):
            failures.append("local + shared native inventory differs from nativeLibrariesPackaged")
        if completed and (actual_names & external_names):
            failures.append("local and external native-library inventories contain duplicate basenames")
        for external_library in sorted(external_libraries):
            if external_library not in external_names:
                failures.append(f"required shared OpenJK dependency is missing: {external_library}")

        dynamic_records: dict[str, tuple[str | None, list[str]]] = {}
        combined_paths = actual_paths + external_paths
        for path in combined_paths:
            problems = inspect_elf(path, args.readelf)
            if problems:
                failures.append(f"{path.name}: " + ", ".join(problems))
            try:
                soname, needed = inspect_dynamic(path, args.readelf)
                dynamic_records[path.name] = (soname, needed)
                if soname is not None and soname != path.name:
                    failures.append(f"{path.name}: DT_SONAME is {soname}")
                if "libSDL2.so" in needed:
                    failures.append(f"{path.name}: legacy DT_NEEDED libSDL2.so remains")
                unresolved = sorted({
                    dep for dep in needed
                    if dep not in combined_names and dep not in SYSTEM_LIBRARIES
                })
                if unresolved:
                    failures.append(f"{path.name}: unresolved DT_NEEDED {', '.join(unresolved)}")
            except subprocess.CalledProcessError as exc:
                failures.append(f"{path.name}: could not inspect ELF dynamic section: {exc}")
            digest = sha256(path)
            recorded_hash = manifest_hashes.get(path.name)
            if completed and (
                not isinstance(recorded_hash, str)
                or not re.fullmatch(r"[0-9a-f]{64}", recorded_hash)
                or recorded_hash != digest
            ):
                failures.append(f"{path.name}: native SHA-256 does not match the runtime manifest")
            # External OpenJK libraries are shared by both profiles and are
            # already audited under OpenJK. Keep them out of cross-module
            # basename-collision accounting while still checking this profile's
            # recorded hash and dependency closure.
            if path in actual_paths:
                all_libs.setdefault(path.name, []).append((engine, path, digest))

        if engine in SDL_ALIASES and completed:
            alias, _, _ = SDL_ALIASES[engine]
            if alias in dynamic_records and dynamic_records[alias][0] != alias:
                failures.append(f"{alias}: DT_SONAME does not match the engine-specific filename")

        if failures:
            incomplete.append(engine)
            print(f"PENDING {engine}: " + "; ".join(failures))
        else:
            print(f"PASS {engine}: {len(actual_paths)} ARM64 ELF libraries, manifest and 16 KB alignment verified")

    # The SDL engines have distinct fixed-width SONAMEs and Java/JNI packages.
    alias_values = [value[0] for value in SDL_ALIASES.values()]
    java_package_values = [value[2] for value in SDL_ALIASES.values()]
    if (len(alias_values) != len(set(alias_values)) or "libSDL2.so" in alias_values
            or len(java_package_values) != len(set(java_package_values))):
        print("FAIL: SDL SONAME declarations or Java/JNI packages are not unique")
        declared_conflict = True
    else:
        print("PASS: SDL SONAMEs and Java/JNI packages are unique (all integrated SDL hosts)")
        declared_conflict = False

    collision_names: set[str] = set()
    for name, owners in sorted(declared_owners.items()):
        if len(owners) < 2:
            continue
        hashes = [digest for _, digest in declared_hashes.get(name, [])]
        # Before native builds complete, module manifests can legitimately describe
        # different upstream/prebuilt libc++ copies. The post-build unifier replaces
        # these with one pinned NDK runtime and attests the same SHA-256 in every
        # dependent manifest. Defer only this declaration-level check until every
        # owner has independently passed its ARM64 and 16 KB verification.
        ready = declared_ready.get(name, [])
        shared_runtime_names = {"libc++_shared.so", "libOJK2.so", "libGL.so"}
        if name in shared_runtime_names and len(ready) == len(owners) and not all(ready):
            print(f"DEFER {name} declaration identity check until all owning runtimes are verified")
            continue
        # These are intentionally shared OpenJK runtime dependencies; they may
        # appear in both the OpenJK and JK2MV profile manifests only when bytes match.
        if (name in shared_runtime_names and len(hashes) == len(owners)
                and all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) for value in hashes)
                and len(set(hashes)) == 1):
            continue
        collision_names.add(name)
        print(f"CONFLICT declared native basename {name}: {', '.join(owners)}")

    for name, owners in sorted(all_libs.items()):
        if len(owners) < 2:
            continue
        # libc++_shared may be shared only when byte-identical; all other duplicate
        # basenames are unsafe because Android packages one path per ABI.
        hashes = {item[2] for item in owners}
        if name in {"libc++_shared.so", "libOJK2.so", "libGL.so"}:
            declared_owner_names = declared_owners.get(name, [])
            ready = declared_ready.get(name, [])
            if len(ready) != len(declared_owner_names) or not all(ready):
                print(f"DEFER {name} binary collision check until all owning runtimes are verified")
                continue
            if len(hashes) == 1:
                continue
        if name not in collision_names:
            detail = ", ".join(f"{engine}={digest[:12]}" for engine, _, digest in owners)
            print(f"CONFLICT native basename {name}: {detail}")
        collision_names.add(name)

    collision_count = len(collision_names)
    if collision_count:
        print(f"FAIL: {collision_count} cross-runtime native-library name collision(s); do not assemble a merged APK.")
    elif declared_conflict:
        print("BLOCKED: duplicate SDL SONAMEs or Java/JNI packages are declared.")
    else:
        print("PASS: no cross-runtime native-library basename collisions in declared inventories or current outputs")

    print(f"Runtime matrix: {len(ENGINES) - len(incomplete)}/{len(ENGINES)} native runtimes verified")
    if collision_count or declared_conflict or (args.require_all and incomplete):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
