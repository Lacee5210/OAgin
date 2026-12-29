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
    "Quake 4": {
        "module": "quake4-runtime",
        "manifest": "src/main/assets/quake4/oagin-quake4-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "DOOM 3 BFG (native bundle only)": {
        "module": "doom3bfg-runtime",
        "manifest": "src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json",
        "library_dir": "src/main/jniLibs/arm64-v8a",
    },
    "Return to Castle Wolfenstein": {
        "module": "rtcw-runtime",
        "manifest": "src/main/assets/rtcw/oagin-rtcw-runtime.json",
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
    "Return to Castle Wolfenstein": ("libRTCWSL.so", "RTCWSL", "com.oagin.rtcw.sdl"),
}
EXTRA_JAVA_PACKAGES = {"Quake 4": "com.oagin.quake4.sdl"}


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
    # The new Quake 4 runtime is optional during source-only regression checks.
    # Release packaging uses --require-all, which keeps all fourteen runtimes mandatory.
    runtime_specs = dict(ENGINES)
    quake4_manifest = ROOT / ENGINES["Quake 4"]["module"] / ENGINES["Quake 4"]["manifest"]
    if not args.require_all and not quake4_manifest.is_file():
        runtime_specs.pop("Quake 4", None)
    bfg_manifest = ROOT / ENGINES["DOOM 3 BFG (native bundle only)"]["module"] / ENGINES["DOOM 3 BFG (native bundle only)"]["manifest"]
    bfg_data = read_json(bfg_manifest)
    if not args.require_all and (bfg_data is None or bfg_data.get("nativeBuildCompleted") is not True):
        runtime_specs.pop("DOOM 3 BFG (native bundle only)", None)

    incomplete: list[str] = []
    all_libs: dict[str, list[tuple[str, Path, str]]] = {}
    declared_owners: dict[str, list[str]] = {}
    declared_hashes: dict[str, list[tuple[str, str | None]]] = {}
    declared_ready: dict[str, list[bool]] = {}

    for engine, spec in runtime_specs.items():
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
        if engine == "Return to Castle Wolfenstein":
            required_libraries = {
                "libRTCWSL.so", "libRTCWGL.so", "libRTCWMain.so",
                "libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so", "libc++_shared.so",
            }
            if set(expected) != required_libraries:
                failures.append("RTCW native library inventory does not match the isolated SDL2/GL4ES/RTCW module set")
            if manifest.get("nativeBuildNdkVersionRequired") != "28.2.13676358":
                failures.append("RTCW must use the isolated NDK r28c toolchain")
            if completed and manifest.get("nativeBuildNdkVersion") != "28.2.13676358":
                failures.append("RTCW native library provenance does not attest NDK r28c")
            if manifest.get("commercialGameDataBundled") is not False:
                failures.append("RTCW must not bundle commercial game data")
            if completed and (manifest.get("androidActivityImported") is not True or manifest.get("androidSdlHostVerified") is not True):
                failures.append("RTCW Android SDL Activity/JNI host has not passed the native build gate")
            if manifest.get("sourceRevision") != "3drtcw:a96888bbd3c1ac42e7300d2526c4f71194371ed2":
                failures.append("RTCW source provenance does not match the reviewed 3DRTCW baseline")
        if engine == "DOOM 3 BFG (native bundle only)":
            required_libraries = {"libRBDoom3BFG.so", "libq3eloader.so", "libc++_shared.so"}
            if set(expected) != required_libraries:
                failures.append("DOOM 3 BFG native library inventory does not match the verified BFG bundle")
            if manifest.get("nativeBuildNdkVersion") != "28.2.13676358":
                failures.append("DOOM 3 BFG must use the isolated NDK r28c toolchain")
            if manifest.get("androidLaunchHostIntegrated") is not False:
                failures.append("DOOM 3 BFG native-only preview must not claim an integrated Android launch host")
        if engine == "Quake 4":
            required_libraries = {
                "libOQ4Cxx.so", "libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so",
                "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libOQ4OpenAL.so",
            }
            if set(expected) != required_libraries:
                failures.append("Quake 4 native library inventory does not match the pinned openQ4 package")
            if manifest.get("ndkVersion") != "30.0.16248370":
                failures.append("Quake 4 must be built with the isolated NDK r30 toolchain")
            if manifest.get("privateCxxSoname") != "libOQ4Cxx.so" or manifest.get("privateCxxIsolatedProcess") != ":quake4":
                failures.append("Quake 4 private C++ runtime isolation is not attested")
            if manifest.get("sdlVersion") != "3.4.18":
                failures.append("Quake 4 SDL3 version is not the pinned 3.4.18")
            if manifest.get("sdlJavaPackage") != "com.oagin.quake4.sdl" or manifest.get("sdlNativeJniPrefix") != "com_oagin_quake4_sdl":
                failures.append("Quake 4 SDL3 Java/JNI namespace is not unique")
            expected_surface_patch_id = "oagin-sdl3-native-aspect-surface-v2"
            if manifest.get("androidSurfaceContractPatchId") != expected_surface_patch_id:
                failures.append("Quake 4 SDL3 does not attest the native-aspect v2 Android surface contract")
            patch_hash = manifest.get("androidSurfaceContractPatchSha256", "")
            if not re.fullmatch(r"[0-9a-f]{64}", str(patch_hash)):
                failures.append("Quake 4 SDL3 surface-contract patch SHA-256 is missing or malformed")
            else:
                patcher = ROOT / "tools/patch_quake4_sdl_surface_contract.py"
                if patcher.is_symlink() or not patcher.is_file():
                    failures.append("Quake 4 SDL3 surface-contract patcher source is missing or unsafe")
                elif hashlib.sha256(patcher.read_bytes()).hexdigest() != patch_hash:
                    failures.append("Quake 4 SDL3 surface-contract patcher SHA-256 does not match the Core manifest")
            for field in ("sdlNativeSourceSha256", "sdlJavaSourceSha256"):
                if not re.fullmatch(r"[0-9a-f]{64}", str(manifest.get(field, ""))):
                    failures.append(f"Quake 4 SDL3 namespace provenance hash is missing: {field}")
            if "libSDL3.so" not in expected or "libSDL2.so" in expected:
                failures.append("Quake 4 must package SDL3 only")
            q4_java_root = ROOT / module / "src/main/java/com/oagin/quake4/sdl"
            java_files = sorted(q4_java_root.rglob("*.java")) if q4_java_root.is_dir() else []
            if not java_files:
                failures.append("Quake 4 relocated SDL3 Java host is missing")
            else:
                java_text = [item.read_text(encoding="utf-8") for item in java_files]
                surface_file = q4_java_root / "SDLSurface.java"
                if not surface_file.is_file() or surface_file.is_symlink():
                    failures.append("Quake 4 SDL3 surface source is missing or unsafe")
                else:
                    surface_text = surface_file.read_text(encoding="utf-8")
                    if "OAGIN_QUAKE4_SURFACE_CONTRACT_V2_NATIVE_ASPECT" not in surface_text:
                        failures.append("Quake 4 SDL3 Java surface lacks the native-aspect v2 contract marker")
                    if "OAGIN_QUAKE4_SURFACE_CONTRACT_V1" in surface_text:
                        failures.append("Quake 4 SDL3 Java surface retains the obsolete fixed-16:9 contract")
                if not any("package com.oagin.quake4.sdl;" in item for item in java_text):
                    failures.append("Quake 4 relocated SDL3 package declaration is missing")
                if any("org.libsdl.app" in item for item in java_text):
                    failures.append("Quake 4 SDL3 Java source still references conflicting org.libsdl.app")
                java_hash = hashlib.sha256()
                for item in java_files:
                    java_hash.update(item.relative_to(q4_java_root).as_posix().encode("utf-8") + b"\0")
                    java_hash.update(item.read_bytes() + b"\0")
                if java_hash.hexdigest() != manifest.get("sdlJavaSourceSha256"):
                    failures.append("Quake 4 SDL3 relocated Java source SHA-256 mismatch")
            asset_root = ROOT / module / "src/main/assets"
            for relative in ("baseoq4/mod.json", "baseoq4/pak0.pk4", "baseoq4/pak1.pk4", "baseoq4/pak2.pk4",
                             "openq4-package-manifest.txt", "openq4-package-version.txt",
                             "quake4/LICENSE", "quake4/LICENSING.md", "quake4/CONTRIBUTORS.md"):
                if not (asset_root / relative).is_file():
                    failures.append(f"Quake 4 runtime/attribution asset is missing: {relative}")
            asset_items = manifest.get("engineAssets")
            asset_hashes = manifest.get("engineAssetSha256")
            if not isinstance(asset_items, list) or not asset_items or not isinstance(asset_hashes, dict) or set(asset_items) != set(asset_hashes):
                failures.append("Quake 4 runtime asset SHA-256 inventory is incomplete")
            else:
                for relative in asset_items:
                    if not isinstance(relative, str) or not relative or relative.startswith("/") or ".." in Path(relative).parts:
                        failures.append(f"Quake 4 manifest contains an unsafe asset path: {relative!r}")
                        continue
                    asset = asset_root / relative
                    if not asset.is_file():
                        failures.append(f"Quake 4 attested runtime asset is missing: {relative}")
                    elif sha256(asset) != asset_hashes[relative]:
                        failures.append(f"Quake 4 runtime asset checksum mismatch: {relative}")

        if not completed:
            failures.append("nativeBuildCompleted is not true")
        if not aligned:
            failures.append("native16kAligned is not true")
        if not abi:
            failures.append("nativeBuildAbi is not arm64-v8a")
        if completed and sorted(packaged) != sorted(expected):
            failures.append("manifest expected/packaged library inventories differ")
        if completed and sorted(actual) != sorted(packaged):
            failures.append("actual jniLibs inventory differs from nativeLibrariesPackaged")

        actual_names = {path.name for path in actual_paths}
        dynamic_records: dict[str, tuple[str | None, list[str]]] = {}
        for path in actual_paths:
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
                unresolved = sorted({dep for dep in needed if dep not in actual_names and dep not in SYSTEM_LIBRARIES})
                if unresolved:
                    failures.append(f"{path.name}: unresolved DT_NEEDED {', '.join(unresolved)}")
            except subprocess.CalledProcessError as exc:
                failures.append(f"{path.name}: could not inspect ELF dynamic section: {exc}")
            digest = sha256(path)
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
    java_package_values = [value[2] for value in SDL_ALIASES.values()] + list(EXTRA_JAVA_PACKAGES.values())
    if (len(alias_values) != len(set(alias_values)) or "libSDL2.so" in alias_values
            or len(java_package_values) != len(set(java_package_values))):
        print("FAIL: SDL SONAME declarations or Java/JNI packages are not unique")
        declared_conflict = True
    else:
        print("PASS: SDL SONAMEs and Java/JNI packages are unique across all runtime modules")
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
        if name == "libc++_shared.so" and len(ready) == len(owners) and not all(ready):
            print("DEFER libc++_shared.so declaration identity check until all owning runtimes are verified")
            continue
        # Once all owners are verified, missing hashes are not evidence of binary identity.
        if (name == "libc++_shared.so" and len(hashes) == len(owners)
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
        if name == "libc++_shared.so":
            declared_owner_names = declared_owners.get(name, [])
            ready = declared_ready.get(name, [])
            # Native engine builds initially contain their own pinned libc++ copy.
            # The post-build unifier deliberately replaces those copies with one
            # common NDK runtime, but it runs only after every engine is built.
            # Defer this one binary collision check until every declared owner is
            # ARM64/16 KB verified; after that, byte identity remains mandatory.
            if len(ready) != len(declared_owner_names) or not all(ready):
                print("DEFER libc++_shared.so binary collision check until all owning runtimes are verified and unified")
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

    print(f"Runtime matrix: {len(runtime_specs) - len(incomplete)}/{len(runtime_specs)} native runtimes verified")
    if collision_count or declared_conflict or (args.require_all and incomplete):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
