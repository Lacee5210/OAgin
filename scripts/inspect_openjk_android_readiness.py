#!/usr/bin/env python3
"""Report OpenJK Android native-port prerequisites without claiming playability."""
from __future__ import annotations
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

ARCHIVE_SHA = "f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295"
PINNED_NDK_VERSION = "28.2.13676358"
EXPECTED_LIBS = [
    "libOJK2.so", "libGL.so", "libjagame.so", "librdsp-vanilla.so", "libopenjk_sp.so",
    "libjospgame.so", "librdjosp-vanilla.so", "libopenjo_sp.so",
    "libjampgame.so", "libcgame.so", "libui.so", "librd-vanilla.so", "libopenjk.so",
    "libc++_shared.so",
]


def cmd_version(command: str, args: list[str]) -> str:
    path = shutil.which(command)
    if not path:
        return ""
    result = subprocess.run([path, *args], text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, check=False)
    return result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""


def has_android_cmake_3_22(sdk: str | None) -> bool:
    # Gradle's externalNativeBuild resolves the version from the Android SDK,
    # not from an unrelated host CMake found on PATH.
    if not sdk:
        return False
    sdk_cmake = Path(sdk) / "cmake" / "3.22.1" / "bin" / "cmake"
    if not sdk_cmake.is_file() or not os.access(sdk_cmake, os.X_OK):
        return False
    version = cmd_version(str(sdk_cmake), ["--version"])
    return bool(version and "3.22.1" in version)


def has_sdk_platform_36(sdk: str | None) -> bool:
    return bool(sdk and (Path(sdk) / "platforms/android-36/android.jar").is_file())


def has_sdk_build_tools_36(sdk: str | None) -> bool:
    path = Path(sdk) / "build-tools/36.0.0/aapt2" if sdk else None
    return bool(path and path.is_file() and os.access(path, os.X_OK))


def has_java_17_or_newer() -> bool:
    java = shutil.which("java")
    if not java:
        return False
    output = subprocess.run([java, "-version"], text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, check=False).stdout
    import re
    match = re.search(r'version "(\d+)', output)
    return bool(match and int(match.group(1)) >= 17)


def inspect(project: Path, source: Path) -> dict:
    cmake = (source / "CMakeLists.txt").read_text(encoding="utf-8", errors="replace") if (source / "CMakeLists.txt").is_file() else ""
    engine_cmake = (source / "code/CMakeLists.txt").read_text(encoding="utf-8", errors="replace") if (source / "code/CMakeLists.txt").is_file() else ""
    sys_cpp = (source / "shared/sys/sys_main.cpp").read_text(encoding="utf-8", errors="replace") if (source / "shared/sys/sys_main.cpp").is_file() else ""
    activity = project / "openjk-runtime/src/main/jni/SDL2/android-project/app/src/main/java/org/libsdl/app/SDLActivity.java"
    imported_activity = project / "openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java"
    gl4es = project / "openjk-runtime/src/main/jni/gl4es"
    manifest_path = project / "openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
    ndk = os.environ.get("ANDROID_NDK_HOME") or os.environ.get("ANDROID_NDK_ROOT")
    pinned_ndk = Path(sdk) / "ndk" / PINNED_NDK_VERSION if sdk else None
    if not ndk and pinned_ndk and pinned_ndk.is_dir():
        ndk = str(pinned_ndk)
    elif not ndk and sdk:
        ndk_root = Path(sdk) / "ndk"
        versions = [p for p in ndk_root.iterdir() if p.is_dir()] if ndk_root.is_dir() else []
        def version_key(path: Path) -> tuple[int, ...]:
            import re
            numbers = re.findall(r"\d+", path.name)
            return tuple(int(item) for item in numbers)
        versions.sort(key=version_key, reverse=True)
        ndk = str(versions[0]) if versions else ""
    ndk_version = ""
    if ndk and (Path(ndk) / "source.properties").is_file():
        for line in (Path(ndk) / "source.properties").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("Pkg.Revision ="):
                ndk_version = line.split("=", 1)[1].strip()
                break
    checks = {
        "upstream_openjk_source": (source / "code/CMakeLists.txt").is_file() and (source / "codeJK2").is_dir(),
        "android_cmake_patch": all(x in cmake for x in ("OAGIN_ANDROID_NATIVE_PORT_ROOT", "OAGIN_ANDROID_NATIVE_PORT_OPTIONS", "OAGIN_ANDROID_NATIVE_PORT_DEPS")),
        "jedi_sp_and_mp_targets": all(x in cmake for x in ("openjk_sp", "openjo_sp", "openjk", "jampgame")) and "add_library(${ProjectName} SHARED ${SPEngineFiles})" in engine_cmake,
        "SDL2_android_activity_source": activity.is_file(),
        "SDL2_java_package_relocated_without_Xash_collision": imported_activity.is_file() and "package com.oagin.openjk.sdl;" in imported_activity.read_text(encoding="utf-8", errors="replace") and not (project / "openjk-runtime/src/main/java/org/libsdl/app/SDLActivity.java").exists(),
        "SDL_main_export_patch": "#include <SDL_main.h>" in sys_cpp,
        "SP_game_module_soname_fallback": "OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK" in sys_cpp and "Sys_LoadAndroidNativeLibrary(filename)" in sys_cpp,
        "GL4ES_GBM_disabled_for_android": "'-DGBM=OFF'" in (project / "openjk-runtime/build.gradle").read_text(encoding="utf-8"),
        "GL4ES_source_and_headers": (gl4es / "CMakeLists.txt").is_file() and (gl4es / "include/GL/gl.h").is_file(),
        "android_sdk_available": bool(sdk and Path(sdk).is_dir()),
        "android_ndk_available": bool(ndk and Path(ndk).is_dir()),
        "android_ndk_version_pinned": ndk_version == PINNED_NDK_VERSION,
        "android_ndk_path_matches_gradle_sdk_selection": bool(
            sdk and ndk and pinned_ndk and Path(ndk).resolve() == pinned_ndk.resolve()
        ),
        "gradle_ndk_pin_matches": all("ndkVersion '" + PINNED_NDK_VERSION + "'" in (project / path).read_text(encoding="utf-8") for path in ("app/build.gradle", "openjk-runtime/build.gradle")),
        "cmake_3_22_available": has_android_cmake_3_22(sdk),
        "android_sdk_platform_36_available": has_sdk_platform_36(sdk),
        "android_sdk_build_tools_36_available": has_sdk_build_tools_36(sdk),
        "java_17_or_newer_available": has_java_17_or_newer(),
        "android_adb_available": bool(shutil.which("adb")),
    }
    blockers = [key for key, passed in checks.items() if not passed]
    device_test = manifest.get("androidSdlHostVerified") is True
    return {
        "projectDirectory": str(project.resolve()),
        "openJkSourceDirectory": str(source.resolve()),
        "sourceArchiveSha256": manifest.get("sourceArchiveSha256", ""),
        "sourceRevision": manifest.get("sourceRevision", ""),
        "androidSdk": sdk or "",
        "androidNdk": ndk or "",
        "androidNdkVersion": ndk_version,
        "requiredNdkVersion": PINNED_NDK_VERSION,
        "cmakeVersion": cmd_version("cmake", ["--version"]),
        "checks": checks,
        "blockers": blockers,
        "readyForAndroidNativeBuild": not blockers,
        "androidDeviceSmokeTestRecorded": device_test,
        "nativeLibrariesExpected": EXPECTED_LIBS,
        "playable": bool(not blockers and device_test and manifest.get("nativeBuildCompleted") is True),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--source", type=Path, help="Patched OpenJK source root; defaults to the embedded OAgin copy")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    project = args.project.resolve()
    source = (args.source or (project / "openjk-runtime/src/main/jni/OpenJK")).resolve()
    if not source.is_dir():
        parser.error(f"OpenJK source directory does not exist: {source}")
    report = inspect(project, source)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("OpenJK Android native readiness:", "READY TO BUILD" if report["readyForAndroidNativeBuild"] else "BLOCKED")
        for name, passed in report["checks"].items():
            print(("PASS" if passed else "BLOCK") + "  " + name)
        print("Device smoke test:", "RECORDED" if report["androidDeviceSmokeTestRecorded"] else "NOT RECORDED")
        print("Playable:", "YES" if report["playable"] else "NO")
    return 0 if report["readyForAndroidNativeBuild"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
