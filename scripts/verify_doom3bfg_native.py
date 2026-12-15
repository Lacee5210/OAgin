#!/usr/bin/env python3
"""Verify the isolated DOOM 3 BFG ARM64 ELF inventory and attest its manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
EXPECTED = {"libRBDoom3BFG.so", "libq3eloader.so", "libc++_shared.so"}
SYSTEM_LIBRARIES = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libvulkan.so", "libjnigraphics.so",
    "libmediandk.so", "libnativewindow.so", "libsync.so", "libcamera2ndk.so",
    "libatomic.so", "libunwind.so", "libbinder_ndk.so", "libamidi.so",
    "libneuralnetworks.so", "libOpenMAXAL.so", "libstdc++.so",
}


def run(readelf: str, *args: str, path: Path) -> str:
    return subprocess.run(
        [readelf, *args, str(path)], check=True, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_elf(path: Path, readelf: str) -> tuple[list[str], list[str]]:
    issues: list[str] = []
    header = run(readelf, "-h", path=path)
    if not re.search(r"Class:\s+ELF64", header):
        issues.append("not ELF64")
    if not re.search(r"Data:\s+2's complement, little endian", header):
        issues.append("not little-endian")
    if not re.search(r"Machine:\s+AArch64", header):
        issues.append("not AArch64")
    if not re.search(r"Type:\s+DYN", header):
        issues.append("not ET_DYN")

    program_headers = run(readelf, "-lW", path=path)
    load_lines = [line for line in program_headers.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not load_lines:
        issues.append("no PT_LOAD segments")
    for line in load_lines:
        tokens = line.split()
        try:
            alignment = int(tokens[-1], 16)
        except (ValueError, IndexError):
            issues.append("could not parse PT_LOAD alignment")
            continue
        if alignment < 0x4000 or alignment % 0x4000:
            issues.append(f"PT_LOAD alignment below 16 KB ({alignment:#x})")

    dynamic = run(readelf, "-d", path=path)
    soname_match = re.search(r"SONAME.*\[([^]]+)\]", dynamic)
    needed = re.findall(r"Shared library: \[([^]]+)\]", dynamic)
    if soname_match and soname_match.group(1) != path.name:
        issues.append(f"DT_SONAME mismatch: {soname_match.group(1)}")
    if "libSDL2.so" in needed:
        issues.append("generic libSDL2.so dependency is forbidden; SDL2 must be static")
    if "libopenal.so" in needed or "liboboe.so" in needed:
        issues.append("generic OpenAL/Oboe shared dependency is forbidden; both must be static")
    return issues, needed


def verify_required_symbols(path: Path, readelf: str, names: tuple[str, ...]) -> list[str]:
    # dlsym() resolves from .dynsym, not the full .symtab. Require a defined,
    # externally visible dynamic symbol; an UND import with the same name is
    # not an export and must not satisfy this runtime contract.
    symbols = run(readelf, "--dyn-syms", "-W", path=path)
    exported: set[str] = set()
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) < 8:
            continue
        bind, visibility, section_index, symbol_name = fields[4], fields[5], fields[6], fields[7]
        base_name = symbol_name.split("@", 1)[0]
        if bind in {"GLOBAL", "WEAK"} and visibility in {"DEFAULT", "PROTECTED"} and section_index != "UND":
            exported.add(base_name)
    return [f"missing required dynamic export: {name}" for name in names if name not in exported]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--readelf", required=True)
    parser.add_argument("--ndk-version", required=True)
    args = parser.parse_args()

    directory = args.directory.resolve()
    actual_paths = sorted(directory.glob("*.so"))
    actual = {path.name for path in actual_paths}
    if actual != EXPECTED:
        raise SystemExit(
            "FAIL: expected native inventory "
            + ", ".join(sorted(EXPECTED))
            + "; found "
            + (", ".join(sorted(actual)) or "(none)")
        )

    records: dict[str, list[str]] = {}
    hashes: dict[str, str] = {}
    failures: list[str] = []
    for path in actual_paths:
        issues, needed = verify_elf(path, args.readelf)
        if issues:
            failures.extend(f"{path.name}: {issue}" for issue in issues)
        records[path.name] = needed
        hashes[path.name] = sha256(path)

    engine = directory / "libRBDoom3BFG.so"
    loader = directory / "libq3eloader.so"
    failures.extend(
        f"libRBDoom3BFG.so: {issue}"
        for issue in verify_required_symbols(engine, args.readelf, ("GetIDTechAPI", "SDL_Android_GetAPI"))
    )
    failures.extend(
        f"libq3eloader.so: {issue}"
        for issue in verify_required_symbols(loader, args.readelf, ("JNI_OnLoad", "Java_com_oagin_doom3bfg_runtime_Q3EJNI_setCallbackObject", "Java_com_oagin_doom3bfg_runtime_Q3EJNI_init", "Java_com_oagin_doom3bfg_runtime_Q3EJNI_PreInit", "Java_com_oagin_doom3bfg_runtime_Q3EJNI_StartThread", "Java_com_oagin_doom3bfg_runtime_Q3EJNI_SetSurface"))
    )

    own = set(actual)
    for library, needed in records.items():
        unresolved = sorted({dep for dep in needed if dep not in own and dep not in SYSTEM_LIBRARIES})
        if unresolved:
            failures.append(f"{library}: unresolved DT_NEEDED " + ", ".join(unresolved))

    if failures:
        for failure in failures:
            print("FAIL " + failure)
        raise SystemExit(1)

    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if data.get("sourceImportCompleted") is not True or data.get("sourceCmakePrepared") is not True:
        raise SystemExit("FAIL: pinned source preparation is not attested in the runtime manifest.")
    expected_license_assets = {
        "doom3bfg/licenses/LICENSE.md",
        "doom3bfg/licenses/LICENSE_EXCEPTIONS.md",
        "doom3bfg/licenses/README.md",
    }
    asset_names = data.get("engineAssets")
    asset_hashes = data.get("engineAssetSha256")
    if not isinstance(asset_names, list) or set(asset_names) != expected_license_assets:
        raise SystemExit("FAIL: BFG manifest does not declare the complete three-file license asset inventory.")
    if not isinstance(asset_hashes, dict) or set(asset_hashes) != expected_license_assets:
        raise SystemExit("FAIL: BFG manifest does not declare SHA-256 values for every license asset.")
    asset_root = ROOT / "doom3bfg-runtime/src/main/assets"
    for relative in sorted(expected_license_assets):
        asset_path = asset_root / relative
        expected_hash = asset_hashes[relative]
        if not asset_path.is_file():
            raise SystemExit(f"FAIL: required BFG license asset is missing: {relative}")
        if not re.fullmatch(r"[0-9a-f]{64}", str(expected_hash)):
            raise SystemExit(f"FAIL: invalid SHA-256 in BFG manifest for {relative}")
        if sha256(asset_path) != expected_hash:
            raise SystemExit(f"FAIL: BFG license asset SHA-256 mismatch: {relative}")
    data.update({
        "nativeBuildCompleted": True,
        "nativeBuildNdkVersion": args.ndk_version,
        "nativeBuildAbi": "arm64-v8a",
        "native16kAligned": True,
        "nativeSonameInventoryVerified": True,
        "nativeLibrariesPackaged": sorted(actual),
        "nativeLibrarySha256": hashes,
        "commercialGameDataBundled": False,
        "androidLaunchHostIntegrated": False,
        "androidTouchControlsIntegrated": False,
        "gameDataInspectorIntegrated": False,
        "q3eJniNamespaceRelocated": True,
        "q3eJniPackage": "com.oagin.doom3bfg.runtime",
        "androidDeviceSmokeTested": False,
    })
    MANIFEST.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    print(f"PASS: {len(actual_paths)} DOOM 3 BFG ARM64 ELF libraries verified.")
    print("PASS: AArch64/ELF64, dependency closure, defined .dynsym exports and 16 KB PT_LOAD alignment.")
    print("PENDING: package-stage OAgin Android host/data attestation and physical-device launch.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
