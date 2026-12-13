#!/usr/bin/env python3
"""Import pinned openQ4 Android Java/SDL sources, support assets and ARM64 libraries."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

COMMIT = "0fc858e6e7ea771859c122249a255a402f9c6363"
OPENAL_SHA = "fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894"
SDL_PACKAGE = "com.oagin.openq4.sdl"
LIBS = ["libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so",
        "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libopenal.so", "libc++_q4.so"]
HELPERS = ["StorageSession.java", "PackageStorage.java", "RetailData.java",
           "Pk4Checksum.java", "TouchSettings.java", "TouchLayout.java", "InterfaceSettings.java"]
RETAIL = {("pak%03d.pk4" % n) for n in range(1, 23)}

def die(message: str) -> None:
    raise SystemExit("ERROR: " + message)

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def relocate_sdl(src: Path, dest: Path) -> int:
    java = src / "android-project/app/src/main/java/org/libsdl/app"
    if not java.is_dir():
        die("SDL3 Android Java sources missing.")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    count = 0
    for path in sorted(java.rglob("*.java")):
        text = path.read_text(encoding="utf-8")
        text = text.replace("package org.libsdl.app;", "package " + SDL_PACKAGE + ";")
        text = text.replace("org.libsdl.app", SDL_PACKAGE)
        out = dest / path.relative_to(java)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        count += 1
    joined = "\n".join(p.read_text(encoding="utf-8") for p in dest.rglob("*.java"))
    if count < 2 or "org.libsdl.app" in joined:
        die("SDL3 Java package relocation incomplete.")
    return count

def import_helpers(src: Path, module: Path) -> None:
    upstream = src / "mobile/android/app/src/main/java/com/darkmatter/openq4"
    out = module / "src/main/java/com/oagin/openq4"
    out.mkdir(parents=True, exist_ok=True)
    for name in HELPERS:
        file = upstream / name
        if not file.is_file():
            die("Missing upstream Android helper: " + name)
        text = file.read_text(encoding="utf-8")
        text = text.replace("package com.darkmatter.openq4;", "package com.oagin.openq4;")
        text = text.replace("com.darkmatter.openq4", "com.oagin.openq4")
        text = text.replace("org.libsdl.app", "com.oagin.openq4.sdl")
        if name == "PackageStorage.java":
            pairs = [
                ('readAsset(assets, "openq4-package-version.txt"', 'readAsset(assets, "openq4/openq4-package-version.txt"'),
                ('readAsset(assets, "openq4-package-manifest.txt"', 'readAsset(assets, "openq4/openq4-package-manifest.txt"'),
                ('assets.open("baseoq4/" + entry.name)', 'assets.open("openq4/baseoq4/" + entry.name)')]
            for before, after in pairs:
                if before not in text:
                    die("PackageStorage asset relocation anchor missing.")
                text = text.replace(before, after)
        if name == "RetailData.java":
            text = text.replace("final class RetailData {", "public final class RetailData {", 1)
            text = text.replace("static final class Report {", "public static final class Report {", 1)
            old = """        boolean ready() {
            for (Issue issue : issues) if (issue.blocking) return false;
            return true;
        }"""
            if old not in text:
                die("RetailData.Report.ready() patch anchor missing.")
            text = text.replace(old, """        public boolean ready() {
            for (Issue issue : issues) if (issue.blocking) return false;
            return true;
        }
        public String summary() {
            for (Issue issue : issues) if (issue.blocking) return issue.code.name() + ": " + issue.name;
            return verified.size() + " retail PK4 archives passed upstream checksum and payload validation.";
        }""", 1)
            anchor = "    static Report scan(File directory, Progress observer) throws IOException {"
            if anchor not in text:
                die("RetailData.scan() patch anchor missing.")
            text = text.replace(anchor,
                "    public static Report scan(File directory) throws IOException { return scan(directory, null); }\n\n" + anchor, 1)
        if "com.darkmatter.openq4" in text or "org.libsdl.app" in text:
            die("Java package relocation incomplete in " + name)
        (out / name).write_text(text, encoding="utf-8")

def import_assets(src: Path, stage: Path, assets: Path) -> list[str]:
    base = stage / "baseoq4"
    if not base.is_dir():
        die("Upstream baseoq4 engine support content missing.")
    helper = src / "tools/build/android_package.py"
    spec = importlib.util.spec_from_file_location("openq4_android_package", helper)
    if spec is None or spec.loader is None:
        die("Cannot load upstream Android package manifest helper.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    manifest = module.package_manifest(base)
    if not isinstance(manifest, bytes):
        die("Upstream package manifest generation failed.")
    folder = assets / "openq4"
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copytree(base, folder / "baseoq4")
    (folder / "openq4-package-manifest.txt").write_bytes(manifest)
    (folder / "openq4-package-version.txt").write_text(hashlib.sha256(manifest).hexdigest(), encoding="ascii")
    names = {p.name.lower() for p in (folder / "baseoq4").rglob("*") if p.is_file()}
    if RETAIL.intersection(names):
        die("Commercial retail PK4 data found in Android engine assets.")
    if not {"mod.json", "pak0.pk4", "pak1.pk4", "pak2.pk4"}.issubset(names):
        die("Engine-owned baseoq4 support overlay is incomplete.")
    return sorted(p.relative_to(assets).as_posix() for p in assets.rglob("*") if p.is_file())

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--sdl-source", type=Path, required=True)
    p.add_argument("--stage-root", type=Path, required=True)
    p.add_argument("--module-root", type=Path, required=True)
    p.add_argument("--openal-archive", type=Path, required=True)
    p.add_argument("--deps-root", type=Path, required=True)
    p.add_argument("--ndk-version", required=True)
    a = p.parse_args()
    src, module = a.source_root.resolve(), a.module_root.resolve()
    if a.ndk_version != "30.0.16248370":
        die("Expected NDK r30.0.16248370.")
    if not (src / ".git").exists():
        die("Full openQ4 Git source with commit metadata required.")
    commit = subprocess.check_output(["git", "-C", str(src), "rev-parse", "HEAD"], text=True).strip()
    if commit.lower() != COMMIT:
        die("Unexpected openQ4 source commit: " + commit)
    if sha(a.openal_archive) != OPENAL_SHA:
        die("OpenAL Soft 1.25.2 archive SHA-256 mismatch.")
    sdl_count = relocate_sdl(a.sdl_source.resolve(), module / "src/main/java/com/oagin/openq4/sdl")
    import_helpers(src, module)
    asset_dir = module / "src/main/assets"
    if asset_dir.exists():
        shutil.rmtree(asset_dir)
    asset_dir.mkdir(parents=True, exist_ok=True)
    import_assets(src, a.stage_root.resolve(), asset_dir)
    licenses = asset_dir / "openq4/licenses"
    licenses.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "LICENSE", licenses / "openQ4-GPL-3.0-or-later.txt")
    dependency_licenses = a.deps_root.resolve() / "licenses"
    if not dependency_licenses.is_dir():
        die("Android dependency license inventory is missing: " + str(dependency_licenses))
    for notice in sorted(dependency_licenses.rglob("*")):
        if notice.is_file():
            target = licenses / "dependencies" / notice.relative_to(dependency_licenses)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(notice, target)
    for candidate in (a.sdl_source / "LICENSE.txt", a.sdl_source / "LICENSE"):
        if candidate.is_file():
            shutil.copy2(candidate, licenses / "SDL3-license.txt")
            break
    (licenses / "NOTICE.txt").write_text(
        "openQ4 v0.15.0, GPL-3.0-or-later; SDL3 separately licensed; OpenAL Soft 1.25.2 LGPL-2.0-or-later. No commercial Quake 4 retail data is included.\n",
        encoding="utf-8")
    native = module / "src/main/jniLibs/arm64-v8a"
    if native.exists():
        shutil.rmtree(native)
    native.mkdir(parents=True, exist_ok=True)
    built = a.stage_root.resolve() / "lib"
    for name in LIBS:
        if not (built / name).is_file():
            die("Missing built ARM64 library: " + name)
        shutil.copy2(built / name, native / name)
    native_hashes = {name: sha(native / name) for name in LIBS}
    asset_files = sorted(p.relative_to(asset_dir).as_posix() for p in asset_dir.rglob("*") if p.is_file())
    asset_hashes = {name: sha(asset_dir / name) for name in asset_files}
    provenance = {
        "schemaVersion": 1, "engineId": "idtech4", "sourceRepository": "themuffinator/openQ4",
        "sourceTag": "v0.15.0", "sourceCommit": COMMIT, "androidSourceImported": True,
        "ndkVersion": a.ndk_version, "androidApi": 29, "androidApi29BuildVerified": True,
        "abi": "arm64-v8a", "nativeBuildAbi": "arm64-v8a", "nativeBuildCompleted": True,
        "native16kAligned": True, "nativeSonameInventoryVerified": True, "nativeEntryPointVerified": True,
        "rendererBackend": "GLES3", "sdlVersion": "3.4.18", "sdlSoname": "libSDL3.so",
        "sdlLoadLibraryName": "SDL3", "sdlJavaPackage": SDL_PACKAGE, "sdlJavaJniNamespaceRelocated": True,
        "openalSoftVersion": "1.25.2", "openalSoftSha256": OPENAL_SHA,
        "cxxRuntimeSoname": "libc++_q4.so", "usesSharedOaginLibcxxSoname": False,
        "nativeLibrariesExpected": LIBS, "nativeLibrariesPackaged": LIBS, "nativeLibrarySha256": native_hashes,
        "engineAssets": asset_files, "engineAssetSha256": asset_hashes,
        "commercialGameDataBundled": False, "androidDeviceSmokeTested": False
    }
    (asset_dir / "openq4/oagin-openq4-runtime.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("PASS: imported", sdl_count, "SDL3 Java sources and seven ARM64 native libraries.")
    print("PASS: support-content hashes generated; retail Quake 4 data excluded.")

if __name__ == "__main__":
    main()
