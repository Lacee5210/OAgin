#!/usr/bin/env python3
"""Safely unpack and deterministically prepare ioquake3 + SDL 2.32.10 for OAgin Android."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
IOQ3_ARCHIVE = ROOT / "third_party/sources/ioq3-main.zip"
SDL_ARCHIVE = ROOT / "third_party/sources/SDL2-2.32.10.tar.gz"
IOQ3_SHA256 = "18c8e7dcd42d1d4c31189020fcd0a4178ffbee9bb43c322cdc8d8f2cbc0e0023"
SDL_SHA256 = "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165"
OLD_PACKAGE = "org.libsdl.app"
NEW_PACKAGE = "com.oagin.ioquake3.sdl"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_zip_extract(archive: Path, destination: Path, max_total: int = 500 * 1024 * 1024) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    total = 0
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            path = PurePosixPath(name)
            if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
                raise RuntimeError(f"Unsafe path in ioquake3 source archive: {name}")
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise RuntimeError(f"Symlink in ioquake3 source archive is not accepted: {name}")
            total += info.file_size
            if total > max_total:
                raise RuntimeError("ioquake3 source archive expands beyond the 500 MiB safety ceiling.")
            target = destination.joinpath(*path.parts)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
    roots = [p for p in destination.iterdir() if p.is_dir()]
    if len(roots) != 1 or not (roots[0] / "CMakeLists.txt").is_file():
        raise RuntimeError("ioquake3 archive root layout differs from the reviewed ioq3-main tree.")
    return roots[0]


def safe_tar_extract(archive: Path, destination: Path, max_total: int = 250 * 1024 * 1024) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    total = 0
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        for member in members:
            path = PurePosixPath(member.name)
            if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
                raise RuntimeError(f"Unsafe path in SDL archive: {member.name}")
            if member.issym() or member.islnk():
                link_target = PurePosixPath(member.linkname)
                resolved_parts = list(path.parent.parts)
                for part in link_target.parts:
                    if part in {"", "."}: continue
                    if part == "..":
                        if not resolved_parts: raise RuntimeError(f"SDL archive link escapes its root: {member.name}")
                        resolved_parts.pop()
                    else:
                        resolved_parts.append(part)
                # Legacy android-project-ant references only mirror regular Android Java sources.
                # They are not used by the CMake/Gradle runtime and are deliberately not materialized.
                continue
            if not (member.isdir() or member.isfile()):
                raise RuntimeError(f"Unsupported special file in SDL archive: {member.name}")
            if member.isfile():
                total += member.size
                if total > max_total:
                    raise RuntimeError("SDL source archive expands beyond the 250 MiB safety ceiling.")
            target = destination.joinpath(*path.parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                source = tf.extractfile(member)
                if source is None:
                    raise RuntimeError(f"Could not read SDL archive member: {member.name}")
                with source, target.open("wb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
    candidates = [p for p in destination.iterdir() if p.is_dir()]
    if len(candidates) != 1 or not (candidates[0] / "CMakeLists.txt").is_file():
        raise RuntimeError("SDL archive root layout differs from SDL2-2.32.10.")
    return candidates[0]


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one patch anchor in {path}: got {count}.")
    path.write_text(text.replace(old, new), encoding="utf-8")


def patch_ioquake3(source: Path, sdl_source: Path, output: Path) -> None:
    sdl_cmake = source / "cmake/libraries/sdl.cmake"
    original = sdl_cmake.read_text(encoding="utf-8")
    anchor = "if(NOT BUILD_CLIENT)\n    return()\nendif()\n"
    if original.count(anchor) != 1:
        raise RuntimeError("ioquake3 SDL CMake insertion anchor changed; refusing an ambiguous patch.")
    rest = original.split(anchor, 1)[1]
    common_anchor = "list(APPEND CLIENT_LIBRARIES ${SDL2_LIBRARIES})"
    if rest.count(common_anchor) != 1:
        raise RuntimeError("ioquake3 SDL CMake common-link anchor changed; refusing an ambiguous patch.")
    legacy_branch, common_tail = rest.split(common_anchor, 1)
    android_branch = '''# OAgin: build the pinned SDL 2.32.10 source in-tree for Android (and host validation).\nif(ANDROID OR OAGIN_USE_SDL_SOURCE)\n    if(NOT OAGIN_SDL_SOURCE_DIR OR NOT EXISTS "${OAGIN_SDL_SOURCE_DIR}/CMakeLists.txt")\n        message(FATAL_ERROR "OAgin requires OAGIN_SDL_SOURCE_DIR to point at the reviewed SDL 2.32.10 source tree")\n    endif()\n    set(SDL_SHARED ON CACHE BOOL "" FORCE)\n    set(SDL_STATIC OFF CACHE BOOL "" FORCE)\n    set(SDL_TEST OFF CACHE BOOL "" FORCE)\n    set(SDL_TESTS OFF CACHE BOOL "" FORCE)\n    set(SDL_INSTALL OFF CACHE BOOL "" FORCE)\n    add_subdirectory("${OAGIN_SDL_SOURCE_DIR}" "${CMAKE_BINARY_DIR}/oagin-sdl2" EXCLUDE_FROM_ALL)\n    set(SDL2_LIBRARIES SDL2)\n    set(SDL2_INCLUDE_DIRS "${OAGIN_SDL_SOURCE_DIR}/include")\n    if(ANDROID)\n        set_target_properties(SDL2 PROPERTIES\n            PREFIX "lib" OUTPUT_NAME "Q3SL" SUFFIX ".so"\n            LIBRARY_OUTPUT_DIRECTORY "${OAGIN_NATIVE_OUTPUT_DIR}"\n            LIBRARY_OUTPUT_DIRECTORY_RELEASE "${OAGIN_NATIVE_OUTPUT_DIR}"\n            POSITION_INDEPENDENT_CODE ON)\n    endif()\nelse()\n'''
    sdl_cmake.write_text(anchor + android_branch + legacy_branch + "\nendif()\n\n" + common_anchor + common_tail, encoding="utf-8")

    client = source / "cmake/client.cmake"
    # ioquake3 lists libmumblelink.c in CLIENT_SOURCES unconditionally, even
    # though its own CMake file also adds it under USE_MUMBLE. Android OAgin
    # builds are offline-only and pass -DUSE_MUMBLE=OFF; remove the unconditional
    # entry so the POSIX shm_open implementation is not compiled on Android.
    client_text = client.read_text(encoding="utf-8")
    list_start = client_text.find("set(CLIENT_SOURCES")
    list_end = client_text.find("\n)", list_start)
    if list_start < 0 or list_end < 0:
        raise RuntimeError("ioquake3 CLIENT_SOURCES block not found; refusing to alter Mumble sources.")
    list_end += 2
    source_block = client_text[list_start:list_end]
    mumble_lines = [line for line in source_block.splitlines(keepends=True) if "libmumblelink.c" in line]
    if len(mumble_lines) != 1:
        raise RuntimeError(
            "Expected one unconditional libmumblelink.c entry in CLIENT_SOURCES; "
            f"found {len(mumble_lines)}. Refusing to modify the optional USE_MUMBLE branch."
        )
    patched_block = "".join(line for line in source_block.splitlines(keepends=True)
                            if "libmumblelink.c" not in line)
    client_text = client_text[:list_start] + patched_block + client_text[list_end:]
    client.write_text(client_text, encoding="utf-8")
    replace_once(client,
        "add_executable(${CLIENT_BINARY} ${CLIENT_EXECUTABLE_OPTIONS} ${CLIENT_BINARY_SOURCES})",
        '''if(ANDROID)\n    add_library(${CLIENT_BINARY} SHARED ${CLIENT_EXECUTABLE_OPTIONS} ${CLIENT_BINARY_SOURCES})\n    set_target_properties(${CLIENT_BINARY} PROPERTIES\n        PREFIX "lib" OUTPUT_NAME "ioquake3" SUFFIX ".so"\n        POSITION_INDEPENDENT_CODE ON)\nelse()\n    add_executable(${CLIENT_BINARY} ${CLIENT_EXECUTABLE_OPTIONS} ${CLIENT_BINARY_SOURCES})\nendif()''')
    output_anchor = "set_output_dirs(${CLIENT_BINARY})"
    replace_once(client, output_anchor,
        output_anchor + '''\nif(ANDROID)\n    set_target_properties(${CLIENT_BINARY} PROPERTIES\n        PREFIX "lib" OUTPUT_NAME "ioquake3" SUFFIX ".so"\n        LIBRARY_OUTPUT_DIRECTORY "${OAGIN_NATIVE_OUTPUT_DIR}"\n        LIBRARY_OUTPUT_DIRECTORY_DEBUG "${OAGIN_NATIVE_OUTPUT_DIR}"\n        LIBRARY_OUTPUT_DIRECTORY_RELEASE "${OAGIN_NATIVE_OUTPUT_DIR}"\n        LIBRARY_OUTPUT_DIRECTORY_RELWITHDEBINFO "${OAGIN_NATIVE_OUTPUT_DIR}"\n        LIBRARY_OUTPUT_DIRECTORY_MINSIZEREL "${OAGIN_NATIVE_OUTPUT_DIR}"\n        POSITION_INDEPENDENT_CODE ON)\nendif()''')

    glimp = source / "code/sdl/sdl_glimp.c"
    replace_once(glimp,
        'r_preferOpenGLES = ri.Cvar_Get( "r_preferOpenGLES", "-1", CVAR_ARCHIVE | CVAR_LATCH );',
        '''#ifdef __ANDROID__\n\tr_preferOpenGLES = ri.Cvar_Get( "r_preferOpenGLES", "1", CVAR_ARCHIVE | CVAR_LATCH );\n#else\n\tr_preferOpenGLES = ri.Cvar_Get( "r_preferOpenGLES", "-1", CVAR_ARCHIVE | CVAR_LATCH );\n#endif''')

    # The extracted SDL Java and JNI sources are relocated as one operation.
    java_root = sdl_source / "android-project/app/src/main/java"
    native_root = sdl_source / "src"
    if not (java_root / "org/libsdl/app/SDLActivity.java").is_file():
        raise RuntimeError("SDL Android Java activity missing from the pinned SDL source archive.")
    tool = ROOT / "tools/relocate_sdl_java_package.py"
    subprocess.run([
        os.environ.get("PYTHON", "python3"), str(tool),
        "--java-root", str(java_root), "--native-root", str(native_root),
        "--from-package", "org.libsdl.app", "--to-package", "com.oagin.ioquake3.sdl",
    ], check=True)
    sdl_android_c = sdl_source / "src/core/android/SDL_android.c"
    native_text = sdl_android_c.read_text(encoding="utf-8")
    if "com_oagin_ioquake3_sdl" not in native_text or "org_libsdl_app" in native_text:
        raise RuntimeError("SDL Java/JNI namespace did not relocate consistently.")

    # SDL's Java host is copied into the Android runtime module at integration time.
    module_java = ROOT / "ioquake3-runtime/src/main/java"
    old_module = module_java / "com/oagin/quakespasm"
    if old_module.exists():
        if any(old_module.rglob("*.java")):
            raise RuntimeError("Unexpected stale QuakeSpasm Java classes in ioquake3 module.")
        shutil.rmtree(old_module)
    package_dir = java_root / "com/oagin/ioquake3/sdl"
    if not package_dir.is_dir():
        raise RuntimeError("Relocated SDL Java package is missing.")
    module_sdl = module_java / "com/oagin/ioquake3/sdl"
    if module_sdl.exists():
        shutil.rmtree(module_sdl)
    module_sdl.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(package_dir, module_sdl)
    patcher = ROOT / "tools/patch_sdl_android_activity.py"
    subprocess.run([sys.executable, str(patcher), "--activity", str(module_sdl / "SDLActivity.java")], check=True)
    viewport_patcher = ROOT / "tools/patch_sdl_aspect_viewport.py"
    subprocess.run([sys.executable, str(viewport_patcher), "--activity", str(module_sdl / "SDLActivity.java")], check=True)

    # Assert the exact patch surface before it can be used by the Android build.
    client_text = client.read_text(encoding="utf-8")
    sdl_text = sdl_cmake.read_text(encoding="utf-8")
    glimp_text = glimp.read_text(encoding="utf-8")
    if "add_library(${CLIENT_BINARY} SHARED" not in client_text or "OUTPUT_NAME \"ioquake3\"" not in client_text:
        raise RuntimeError("ioquake3 Android shared-library patch is incomplete.")
    if "OUTPUT_NAME \"Q3SL\"" not in sdl_text or "add_subdirectory(\"${OAGIN_SDL_SOURCE_DIR}\"" not in sdl_text:
        raise RuntimeError("ioquake3 SDL source / unique SONAME patch is incomplete.")
    if '#ifdef __ANDROID__\n\tr_preferOpenGLES' not in glimp_text:
        raise RuntimeError("ioquake3 Android GLES2-first context patch is missing.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / ".build/ioquake3")
    parser.add_argument("--verify-only", action="store_true", help="verify source archive hashes and module SDL package only")
    args = parser.parse_args()

    if not IOQ3_ARCHIVE.is_file() or sha256(IOQ3_ARCHIVE) != IOQ3_SHA256:
        raise SystemExit("ioquake3 source archive missing or SHA-256 does not match the reviewed source.")
    if not SDL_ARCHIVE.is_file() or sha256(SDL_ARCHIVE) != SDL_SHA256:
        raise SystemExit("SDL 2.32.10 source archive missing or SHA-256 does not match the reviewed source.")
    if args.verify_only:
        java = ROOT / "ioquake3-runtime/src/main/java/com/oagin/ioquake3/sdl/SDLActivity.java"
        content = java.read_text(encoding="utf-8") if java.is_file() else ""
        if "package com.oagin.ioquake3.sdl;" not in content:
            raise SystemExit("ioquake3 SDL Java namespace is absent or incorrect.")
        if "new OaginGameViewport(this, mLayout)" not in content:
            raise SystemExit("ioquake3 SDL Java Activity is missing the 16:9 contain viewport.")
        print("PASS: ioquake3 and SDL source pins, Java namespace and 16:9 viewport verified.")
        return 0

    work = args.work_dir.resolve()
    if work.exists():
        shutil.rmtree(work)
    source = safe_zip_extract(IOQ3_ARCHIVE, work / "source")
    sdl = safe_tar_extract(SDL_ARCHIVE, work / "deps")
    patch_ioquake3(source, sdl, work / "out")
    (work / "out").mkdir(parents=True, exist_ok=True)
    print(f"PASS: ioquake3 {source} prepared with SDL {sdl}; Android shared target and GLES2 patches verified.")
    print(f"SDL Java/JNI namespace: {NEW_PACKAGE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
