#!/usr/bin/env python3
"""Audit Android ARM64 runtime outputs, SDK/NDK prerequisites and retained sources.

This tool never changes runtime manifests and never manufactures native libraries.
A runtime is counted as verified only when its manifest attestation matches the actual
ARM64 ELF files shipped in that module and the ELF load segments meet 16 KB alignment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

RUNTIME_LIBRARY_DIRS = {
    "oagin-jk2mv-runtime.json": "src/main/jniLibs-jk2mv/arm64-v8a",
}
RUNTIME_EXTERNAL_LIBRARIES = {
    "oagin-jk2mv-runtime.json": (
        "openjk-runtime/src/main/jniLibs/arm64-v8a",
        ("libOJK2.so", "libGL.so", "libc++_shared.so"),
    ),
}

NDK_REQUIREMENTS = {
    "gzdoom-runtime": "27.2.12479018",
    "fteqw-runtime": "27.2.12479018",
    "xash3d-runtime": "29.0.14206865",
    "openjk-runtime": "28.2.13676358",
    "chocolate-doom-runtime": "27.2.12479018",
    "uhexen2-runtime": "28.2.13676358",
    "serioussam-runtime": "28.2.13676358",
    "quakespasm-runtime": "28.2.13676358",
    "ioquake3-runtime": "28.2.13676358",
    "dhewm3-runtime": "28.2.13676358",
    "yamagi-runtime": "28.2.13676358",
}

# The additional uploaded sources below are not integrated Android runtimes.
# Keep these distinctions explicit so a source archive is never mistaken for a port.
CANDIDATES = [
    {
        "name": "Quake 4 / OpenQ4",
        "state": "dependency-source-only",
        "detail": "The retained ZIP contains SDL3 and OpenAL Soft source dependencies, not the OpenQ4/Quake 4 engine source. No Quake 4 ARM64 runtime can be built from it.",
    },
    {
        "name": "Return to Castle Wolfenstein / iortcw",
        "state": "source-only",
        "detail": "The iortcw source ZIP is retained, but no OAgin Android Activity/JNI/native Android port module or ARM64 ELF output is present.",
    },
    {
        "name": "The Dark Mod",
        "state": "source-only",
        "detail": "The source ZIP is retained, but there is no Android platform layer/runtime module or ARM64 ELF output.",
    },
    {
        "name": "OpenArena engine fork",
        "state": "covered-by-ioquake3-profile",
        "detail": "The OpenArena game profile currently runs through the ioquake3 runtime; the separate OpenArena engine source is retained for review, not built as a second runtime.",
    },
    {
        "name": "Wolfenstein 3D original DOS source",
        "state": "excluded-license",
        "detail": "The uploaded source snapshot has restrictive license terms and is excluded from the release package and runtime catalog.",
    },
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run_readelf(readelf: str, args: list[str], path: Path) -> str:
    result = subprocess.run([readelf, *args, str(path)], check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout


def inspect_elf(path: Path, readelf: str | None) -> list[str]:
    issues: list[str] = []
    if readelf is None:
        return ["readelf unavailable; ELF architecture could not be verified"]
    try:
        header = run_readelf(readelf, ["-h"], path)
        if not re.search(r"Class:\s+ELF64", header):
            issues.append("not ELF64")
        if not re.search(r"Data:\s+2's complement, little endian", header):
            issues.append("not little-endian")
        if not re.search(r"Machine:\s+AArch64", header):
            issues.append("not AArch64")
        if not re.search(r"Type:\s+DYN", header):
            issues.append("not ET_DYN")
        program = run_readelf(readelf, ["-lW"], path)
        loads = [line for line in program.splitlines() if re.match(r"\s*LOAD\s", line)]
        if not loads:
            issues.append("no PT_LOAD segment")
        for line in loads:
            try:
                alignment = int(line.split()[-1], 16)
            except (ValueError, IndexError):
                issues.append("could not parse PT_LOAD alignment")
                continue
            if alignment < 0x4000 or alignment % 0x4000:
                issues.append(f"PT_LOAD alignment below 16 KB ({alignment:#x})")
    except (subprocess.CalledProcessError, OSError) as exc:
        issues.append(f"readelf failed: {exc}")
    return issues


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def audit_sources(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    manifest_path = root / "third_party/SOURCE_ARCHIVE_MANIFEST.json"
    data = read_json(manifest_path)
    if data is None:
        return [], ["third_party/SOURCE_ARCHIVE_MANIFEST.json is missing or invalid"]
    rows: list[dict[str, Any]] = []
    issues: list[str] = []
    for item in data.get("archives", []):
        name = item.get("file", "")
        path = root / "third_party/sources" / name
        actual = sha256(path) if path.is_file() else None
        expected = item.get("sha256", "")
        passed = actual is not None and actual.lower() == str(expected).lower()
        rows.append({"file": name, "role": item.get("role", ""), "sizeBytes": path.stat().st_size if path.is_file() else 0,
                     "expectedSha256": expected, "actualSha256": actual, "verified": passed})
        if not passed:
            issues.append(f"source archive missing/hash mismatch: {name}")
    excluded = {item.get("file") for item in data.get("excluded", [])}
    for name in ("wolf3d-master.zip", "Serious-Sam-Android-master.zip"):
        path = root / "third_party/sources" / name
        if path.exists():
            issues.append(f"restricted/raw source archive must not be retained: {name}")
    if "wolf3d-master.zip" not in excluded:
        issues.append("Wolf3D license exclusion is not documented")
    return rows, issues


def audit_sdk(sdk: Path | None) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    def add(name: str, path: Path, required: bool = True) -> None:
        ok = path.exists()
        checks.append({"name": name, "path": str(path), "present": ok, "required": required})
    if sdk is None:
        return [{"name": "ANDROID_SDK_ROOT", "path": "", "present": False, "required": True}]
    add("SDK Platform 35", sdk / "platforms/android-35/android.jar")
    add("SDK Platform 36", sdk / "platforms/android-36/android.jar")
    add("Build-Tools 36.0.0", sdk / "build-tools/36.0.0/aapt2")
    add("Platform-Tools adb", sdk / "platform-tools/adb")
    add("SDK CMake 3.22.1", sdk / "cmake/3.22.1/bin/cmake")
    for version in sorted(set(NDK_REQUIREMENTS.values())):
        add(f"Android NDK {version}", sdk / "ndk" / version / "source.properties")
    return checks


def audit_runtimes(root: Path, readelf: str | None) -> list[dict[str, Any]]:
    runtime_rows: list[dict[str, Any]] = []
    settings = (root / "settings.gradle").read_text(encoding="utf-8")
    for manifest_path in sorted(root.glob("*-runtime/src/main/assets/**/*.json")):
        manifest = read_json(manifest_path)
        if manifest is None or "nativeLibrariesExpected" not in manifest:
            continue
        module = manifest_path.relative_to(root).parts[0]
        expected = manifest.get("nativeLibrariesExpected", [])
        packaged = manifest.get("nativeLibrariesPackaged", [])
        lib_dir = root / module / RUNTIME_LIBRARY_DIRS.get(
            manifest_path.name, "src/main/jniLibs/arm64-v8a"
        )
        local_paths = sorted(lib_dir.glob("*.so")) if lib_dir.is_dir() else []
        external_dir, external_names = RUNTIME_EXTERNAL_LIBRARIES.get(
            manifest_path.name, ("", ())
        )
        external_paths = [root / external_dir / name for name in external_names
                          if (root / external_dir / name).is_file()]
        actual_paths = local_paths + external_paths
        actual = [path.name for path in actual_paths]
        issues: list[str] = []
        if f":{module}" not in settings:
            issues.append("module missing from settings.gradle")
        if not (root / module / "build.gradle").is_file():
            issues.append("module build.gradle missing")
        if not expected:
            issues.append("nativeLibrariesExpected is empty")
        if manifest.get("nativeBuildCompleted") is not True:
            issues.append("nativeBuildCompleted is not true")
        if manifest.get("nativeBuildAbi") != "arm64-v8a":
            issues.append("nativeBuildAbi is not arm64-v8a")
        if manifest.get("native16kAligned") is not True:
            issues.append("native16kAligned is not true")
        if sorted(packaged) != sorted(expected):
            issues.append("nativeLibrariesPackaged differs from nativeLibrariesExpected")
        if sorted(actual) != sorted(packaged):
            issues.append("actual jniLibs inventory differs from manifest")
        hashes = manifest.get("nativeLibrarySha256", {})
        for path in actual_paths:
            elf_issues = inspect_elf(path, readelf)
            issues.extend(f"{path.name}: {issue}" for issue in elf_issues)
            expected_hash = hashes.get(path.name, "") if isinstance(hashes, dict) else ""
            if expected_hash and sha256(path).lower() != str(expected_hash).lower():
                issues.append(f"{path.name}: SHA-256 does not match provenance")
            elif not expected_hash and manifest.get("nativeBuildCompleted") is True:
                issues.append(f"{path.name}: missing SHA-256 provenance")
        ndk = NDK_REQUIREMENTS.get(module, manifest.get("nativeBuildNdkVersionRequired", ""))
        runtime_rows.append({
            "module": module,
            "name": manifest.get("runtime", manifest.get("engine", module)),
            "ndkRequired": ndk or "not pinned",
            "expected": expected,
            "actual": actual,
            "attested": manifest.get("nativeBuildCompleted") is True,
            "verified": not issues,
            "issues": issues,
        })
    return runtime_rows


def create_report(root: Path, sdk: Path | None, readelf: str | None) -> dict[str, Any]:
    runtimes = audit_runtimes(root, readelf)
    sources, source_issues = audit_sources(root)
    sdk_checks = audit_sdk(sdk)
    verified = sum(1 for row in runtimes if row["verified"])
    return {
        "schemaVersion": 1,
        "project": "OAgin",
        "release": "0.5.27",
        "sdkRoot": str(sdk) if sdk else None,
        "readelf": readelf,
        "runtimeCount": len(runtimes),
        "verifiedRuntimeCount": verified,
        "runtimes": runtimes,
        "sdkChecks": sdk_checks,
        "sourceArchives": sources,
        "sourceArchiveIssues": source_issues,
        "additionalCandidates": CANDIDATES,
    }


def markdown_report(data: dict[str, Any]) -> str:
    lines = [
        f"# {data['project']} {data['release']} — ARM64 runtime readiness audit",
        "",
        f"**Verified Android ARM64 runtimes: {data['verifiedRuntimeCount']}/{data['runtimeCount']}**",
        "",
        "This audit distinguishes source presence from a verified Android native runtime. It does not claim a build completed unless the manifest, actual JNI library inventory, ELF architecture, SHA-256 provenance and 16 KB PT_LOAD alignment all agree.",
        "",
        "## Integrated runtime modules",
        "",
        "| Module | Required NDK | Packaged `.so` | State | Issues |",
        "|---|---|---|---|---|",
    ]
    for row in data["runtimes"]:
        state = "VERIFIED" if row["verified"] else "PENDING"
        issues = "; ".join(row["issues"]) if row["issues"] else "—"
        lines.append(f"| {row['module']} | {row['ndkRequired']} | {len(row['actual'])}/{len(row['expected'])} | {state} | {issues} |")
    lines.extend(["", "## Android SDK / NDK prerequisites", "", "| Package | Present | Path |", "|---|---:|---|"])
    for item in data["sdkChecks"]:
        lines.append(f"| {item['name']} | {'Yes' if item['present'] else 'No'} | `{item['path']}` |")
    lines.extend(["", "## Retained engine/dependency source archives", "", "| Archive | SHA-256 | Result |", "|---|---|---|"])
    for item in data["sourceArchives"]:
        lines.append(f"| {item['file']} | `{item['actualSha256'] or 'missing'}` | {'PASS' if item['verified'] else 'FAIL'} |")
    if data["sourceArchiveIssues"]:
        lines.extend(["", "Source issues:"])
        lines.extend(f"- {issue}" for issue in data["sourceArchiveIssues"])
    lines.extend(["", "## Additional engine-source candidates", ""])
    for item in data["additionalCandidates"]:
        lines.append(f"- **{item['name']}** — `{item['state']}`. {item['detail']}")
    lines.extend([
        "",
        "## Validation boundary",
        "",
        "A module with source code, Android Gradle configuration, or an expected library list is not a completed runtime. A runtime is counted only when the native ELF files exist and every recorded verification passes. Device playability still requires a physical Android smoke test of rendering, audio, controls, app pause/resume and game-data loading.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--sdk-root", type=Path, default=Path(os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME", "")) if (os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")) else None)
    parser.add_argument("--readelf", default=shutil.which("llvm-readelf") or shutil.which("readelf"))
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--markdown-out", type=Path)
    parser.add_argument("--strict", action="store_true", help="return non-zero when any integrated runtime is incomplete")
    args = parser.parse_args()
    root = args.root.resolve()
    data = create_report(root, args.sdk_root.resolve() if args.sdk_root else None, args.readelf)
    md = markdown_report(data)
    if args.markdown_out:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(md, encoding="utf-8")
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Android ARM64 runtime audit: {data['verifiedRuntimeCount']}/{data['runtimeCount']} verified")
    for row in data["runtimes"]:
        status = "PASS" if row["verified"] else "PENDING"
        print(f"[{status}] {row['module']}: {len(row['actual'])}/{len(row['expected'])} native libraries present")
    missing = [item["name"] for item in data["sdkChecks"] if item["required"] and not item["present"]]
    if missing:
        print("Missing SDK/NDK packages: " + ", ".join(missing))
    if data["sourceArchiveIssues"]:
        print("Source archive issues: " + "; ".join(data["sourceArchiveIssues"]))
    if args.strict and data["verifiedRuntimeCount"] != data["runtimeCount"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
