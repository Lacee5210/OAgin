#!/usr/bin/env python3
"""Verify the isolated RTCW ARM64 library set and write its build provenance."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

EXPECTED = (
    "libRTCWSL.so", "libRTCWGL.so", "libRTCWMain.so",
    "libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so", "libc++_shared.so",
)
SYSTEM = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libvulkan.so", "libjnigraphics.so",
    "libmediandk.so", "libnativewindow.so", "libsync.so", "libcamera2ndk.so",
    "libatomic.so", "libbinder_ndk.so", "libunwind.so", "libamidi.so",
}


def run(readelf: str, *args: str, path: Path) -> str:
    result = subprocess.run([readelf, *args, str(path)], check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect(path: Path, readelf: str) -> tuple[str, list[str], list[int]]:
    header = run(readelf, "-h", path=path)
    for pattern, label in ((r"Class:\s+ELF64", "ELF64"),
                           (r"Data:\s+2's complement, little endian", "little-endian ELF"),
                           (r"Machine:\s+AArch64", "AArch64"),
                           (r"Type:\s+DYN", "ET_DYN shared object")):
        if not re.search(pattern, header):
            raise ValueError(f"{path.name} is not {label}.")
    program = run(readelf, "-lW", path=path)
    loads = [line for line in program.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not loads:
        raise ValueError(f"{path.name} has no PT_LOAD segment.")
    alignments: list[int] = []
    for line in loads:
        try:
            alignment = int(line.split()[-1], 16)
        except (ValueError, IndexError) as error:
            raise ValueError(f"Could not parse a PT_LOAD alignment in {path.name}.") from error
        if alignment < 0x4000 or alignment % 0x4000:
            raise ValueError(f"{path.name} PT_LOAD alignment {alignment:#x} is not 16 KB aligned.")
        alignments.append(alignment)
    dynamic = run(readelf, "-d", path=path)
    soname_match = re.search(r"SONAME.*\[([^]]+)\]", dynamic)
    if not soname_match:
        raise ValueError(f"{path.name} has no DT_SONAME.")
    needed = re.findall(r"Shared library: \[([^]]+)\]", dynamic)
    return soname_match.group(1), needed, alignments


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--readelf", required=True)
    parser.add_argument("--ndk", type=Path, required=True)
    parser.add_argument("--generated-java", type=Path, required=True)
    parser.add_argument("--native-sdl-source", type=Path, required=True)
    args = parser.parse_args()
    directory = args.directory.resolve()
    manifest_path = args.manifest.resolve()
    ndk = args.ndk.resolve()
    if not directory.is_dir():
        raise SystemExit(f"RTCW native output directory is missing: {directory}")
    if not (ndk / "source.properties").is_file():
        raise SystemExit("Android NDK source.properties is missing.")
    ndk_text = (ndk / "source.properties").read_text(encoding="utf-8")
    match = re.search(r"^Pkg\.Revision\s*=\s*(.+)$", ndk_text, re.MULTILINE)
    if not match or match.group(1).strip() != "28.2.13676358":
        raise SystemExit("RTCW requires Android NDK 28.2.13676358.")

    generated_java = args.generated_java.resolve()
    native_sdl_source = args.native_sdl_source.resolve()
    activity = generated_java / "com/oagin/rtcw/sdl/SDLActivity.java"
    if not activity.is_file():
        raise SystemExit("RTCW relocated SDLActivity.java is missing.")
    java_sources = list((generated_java / "com/oagin/rtcw/sdl").rglob("*.java"))
    native_sources = list(native_sdl_source.rglob("*.c")) + list(native_sdl_source.rglob("*.h"))
    if not java_sources or not native_sources:
        raise SystemExit("RTCW generated SDL Java or JNI source inventory is empty.")
    stale_tokens = ("org.libsdl.app", "org/libsdl/app", "Java_org_libsdl_app", "org_libsdl_app")
    for source in java_sources + native_sources:
        try:
            text = source.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if any(token in text for token in stale_tokens):
            raise SystemExit(f"RTCW SDL source still contains the upstream JNI namespace: {source}")

    actual = sorted(path.name for path in directory.glob("*.so"))
    if actual != sorted(EXPECTED):
        raise SystemExit("RTCW native inventory mismatch. Expected " + repr(sorted(EXPECTED)) + ", got " + repr(actual))

    hashes: dict[str, str] = {}
    dependencies: dict[str, list[str]] = {}
    all_alignments: dict[str, list[str]] = {}
    for name in EXPECTED:
        library = directory / name
        soname, needed, alignments = inspect(library, args.readelf)
        if soname != name:
            raise SystemExit(f"{name} declares unexpected DT_SONAME {soname!r}.")
        unknown = sorted(set(needed) - set(EXPECTED) - SYSTEM)
        if unknown:
            raise SystemExit(f"{name} has unresolved Android dependencies: {unknown}")
        hashes[name] = sha256(library)
        dependencies[name] = sorted(set(needed))
        all_alignments[name] = [f"0x{value:x}" for value in alignments]

    if "libRTCWSL.so" not in dependencies.get("libRTCWMain.so", []):
        raise SystemExit("RTCW main library does not depend on the isolated libRTCWSL.so.")
    if "libRTCWGL.so" not in dependencies.get("libRTCWMain.so", []):
        raise SystemExit("RTCW main library does not depend on the isolated libRTCWGL.so.")
    for name in ("libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so"):
        if name not in dependencies.get("libRTCWMain.so", []):
            # The engine loads these modules with dlopen; they need not be DT_NEEDED by RTCWMain.
            pass

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("engineId") != "rtcw" or manifest.get("schemaVersion") != 1:
        raise SystemExit("RTCW runtime manifest identity/schema is invalid.")
    manifest.update({
        "nativeBuildCompleted": True,
        "nativeBuildAbi": "arm64-v8a",
        "nativeBuildNdkVersion": "28.2.13676358",
        "native16kAligned": True,
        "androidActivityImported": True,
        "androidSdlHostVerified": True,
        "androidSdlJavaPackageVerified": "com.oagin.rtcw.sdl",
        "androidSdlJavaSourceCount": len(java_sources),
        "androidSdlNativeSourceCount": len(native_sources),
        "commercialGameDataBundled": False,
        "nativeDeviceSmokeTested": False,
        "nativeLibrariesExpected": list(EXPECTED),
        "nativeLibrariesPackaged": list(EXPECTED),
        "nativeLibrarySha256": hashes,
        "nativeLibraryDependencies": dependencies,
        "nativePtLoadAlignments": all_alignments,
        "nativeBuildNdkVersionRequired": "28.2.13676358",
    })
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("PASS: RTCW exact ARM64 native inventory, SONAMEs, dependency closure and 16 KB PT_LOAD alignment.")
    print("PASS: SHA-256 provenance written; physical-device gameplay test remains pending.")
    for name in EXPECTED:
        print(f"- {name}: {hashes[name]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())