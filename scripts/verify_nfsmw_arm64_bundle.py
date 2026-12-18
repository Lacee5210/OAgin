#!/usr/bin/env python3
"""Verify a private Need for Speed Most Wanted Android ARM64 native bundle."""
import argparse, hashlib, json, re, subprocess
from datetime import datetime, timezone
from pathlib import Path

REQUIRED = {
    "xbox": {"libmain.so", "libSDL3.so", "libc++_shared.so"},
    "pc": {"libnfsmw_pc_oagin_plugin.so", "libnfsmw_diagnostics.so", "libdxvk_android.so", "libc++_shared.so", "libmain_hook.so",
           "libfile_redirect_hook.so", "libgsl_alloc_hook.so", "libhook_impl.so"},
}

def readelf(tool, *args, path):
    return subprocess.run([tool, *args, str(path)], check=True, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def inspect(path, tool):
    header = readelf(tool, "-h", path=path)
    checks = {
        "ELF64": bool(re.search(r"Class:\s+ELF64", header)),
        "littleEndian": "little endian" in header.lower(),
        "AArch64": bool(re.search(r"Machine:\s+AArch64", header)),
        "ET_DYN": bool(re.search(r"Type:\s+DYN", header)),
    }
    errors = [name for name, ok in checks.items() if not ok]
    phdr = readelf(tool, "-lW", path=path)
    loads = [line for line in phdr.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not loads:
        errors.append("no PT_LOAD segments")
    alignments = []
    for line in loads:
        try:
            align = int(line.split()[-1], 16)
        except (ValueError, IndexError):
            errors.append("unreadable PT_LOAD alignment")
            continue
        alignments.append(align)
        if align < 0x4000 or align % 0x4000:
            errors.append("PT_LOAD is not 16 KB aligned: " + hex(align))
    dynamic = readelf(tool, "-d", path=path)
    match = re.search(r"SONAME.*\[([^]]+)\]", dynamic)
    if match and match.group(1) != path.name:
        errors.append("SONAME mismatch: " + match.group(1))
    if errors:
        raise ValueError(path.name + ": " + "; ".join(errors))
    return {"name": path.name, "sizeBytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "ptLoadAlignments": [hex(x) for x in alignments],
        "soname": match.group(1) if match else None, "checks": checks}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", choices=sorted(REQUIRED), required=True)
    p.add_argument("--native-dir", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--ndk-version", required=True)
    p.add_argument("--source-commit", required=True)
    p.add_argument("--build-number", type=int)
    p.add_argument("--input", action="append", default=[])
    p.add_argument("--readelf", required=True)
    a = p.parse_args()
    native = a.native_dir.resolve(strict=True)
    if not native.is_dir():
        raise SystemExit("Native bundle is not a directory: " + str(native))
    found = {f.name: f for f in native.glob("*.so") if f.is_file()}
    missing = REQUIRED[a.engine] - set(found)
    if missing:
        raise SystemExit("Missing required native libraries: " + ", ".join(sorted(missing)))
    if not re.fullmatch(r"[0-9a-f]{40}", a.source_commit):
        raise SystemExit("source-commit must be a full lowercase Git SHA-1")
    if not re.fullmatch(r"\d+\.\d+\.\d+", a.ndk_version):
        raise SystemExit("ndk-version must be a numeric NDK revision")
    inputs = {}
    for value in a.input:
        key, sep, digest = value.partition("=")
        if not sep or not key or not re.fullmatch(r"[0-9a-f]{40,64}", digest):
            raise SystemExit("Malformed private input digest: " + value)
        if key in inputs:
            raise SystemExit("Duplicate private input digest key: " + key)
        inputs[key] = digest
    libs = [inspect(found[name], a.readelf) for name in sorted(REQUIRED[a.engine])]
    engine_id = "nfsmw-pc" if a.engine == "pc" else "nfsmw-xbox"
    packaged_names = sorted(REQUIRED[a.engine])
    manifest = {
        "schemaVersion": 1,
        "engineId": engine_id,
        "engine": a.engine,
        "game": "Need for Speed: Most Wanted (2005)",
        "target": "Android arm64-v8a",
        "nativeBuildAbi": "arm64-v8a",
        "ndkVersion": a.ndk_version,
        "upstreamSourceCommit": a.source_commit,
        "nativeBuildCompleted": True,
        "native16kAligned": True,
        "commercialGameDataBundled": False,
        "androidDeviceSmokeTested": False,
        "publicRedistributionAllowed": False,
        "privateInputDigestsAndPins": inputs,
        "nativeLibraries": libs,
        "nativeLibrariesPackaged": packaged_names,
        "nativeLibrarySha256": {item["name"]: item["sha256"] for item in libs},
        "verifiedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    if a.engine == "pc":
        if a.build_number is None or a.build_number <= 0:
            raise SystemExit("PC Core requires a positive --build-number for local installation.")
        manifest["buildNumber"] = a.build_number
        manifest["oaginCorePlugin"] = {
            "schemaVersion": 1,
            "displayName": "Need for Speed: Most Wanted (PC)",
            "license": "Proprietary game-derived code; private user build",
            "minimumAndroidApi": 29,
            "hostApi": {"minimum": 1, "maximum": 1},
            "entrypointLibrary": "libnfsmw_pc_oagin_plugin.so",
            "games": [{
                "id": "nfsmw-pc",
                "title": "Need for Speed: Most Wanted (2005) - PC",
                "family": "Need for Speed",
                "description": "Requires the matching 2005 PC game data. Original Xbox game files are not compatible.",
                "libraryDirectory": "Need for Speed Most Wanted",
                "requiredFiles": ["Speed.exe", "d3dx9_26.dll"],
                "stageDirectories": [
                    "CARS", "FRONTEND", "GLOBAL", "LANGUAGES",
                    "MOVIES", "NIS", "SOUND", "TRACKS"
                ],
                "stageFiles": ["Speed.exe", "d3dx9_26.dll", "server.dll", "server.cfg"],
                "primaryDataFile": "Speed.exe",
                "baseGameDataFile": "",
                "modExtensions": []
            }]
        }
    a.manifest.parent.mkdir(parents=True, exist_ok=True)
    a.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("PASS: " + a.engine + " ARM64 bundle: " + str(len(libs)) +
          " ELF64/AArch64/ET_DYN libraries, all PT_LOAD segments 16 KB aligned.")
    print("Manifest: " + str(a.manifest))

if __name__ == "__main__":
    main()
