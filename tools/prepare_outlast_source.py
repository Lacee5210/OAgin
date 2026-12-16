#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

EXPECTED_COMMIT = "92f2795cac9b265b83dd58441b2623380ec7436d"
SDL_DIR = Path("third_party/SDL2-2.32.10-src")
NETWORK_START = "/* ---- Sockets (offline-safe passthrough) ---- */"
NETWORK_END = "/* ---- Zlib (direct native -lz; z_stream layout identical on LP64) ---- */"
PATCH_MARKER = "/* OAGIN_OUTLAST_OFFLINE_NETWORK_STUBS_V1 */"

OFFLINE_STUBS = '''/* OAGIN_OUTLAST_OFFLINE_NETWORK_STUBS_V1 */
/* Single-player OAgin profile: guest networking is denied at the HLE boundary.
 * Android INTERNET permission is absent too, but this stub is the primary guard. */
static void imp_network_denied(SeCpu *c) { (void)c; errno = ENETUNREACH; RET((int64_t)-1); }
static void imp_socket(SeCpu *c)      { imp_network_denied(c); }
static void imp_bind(SeCpu *c)        { imp_network_denied(c); }
static void imp_listen(SeCpu *c)      { imp_network_denied(c); }
static void imp_accept(SeCpu *c)      { imp_network_denied(c); }
static void imp_connect(SeCpu *c)     { imp_network_denied(c); }
static void imp_send(SeCpu *c)        { imp_network_denied(c); }
static void imp_sendto(SeCpu *c)      { imp_network_denied(c); }
static void imp_recv(SeCpu *c)        { imp_network_denied(c); }
static void imp_recvfrom(SeCpu *c)    { imp_network_denied(c); }
static void imp_shutdown(SeCpu *c)    { imp_network_denied(c); }
static void imp_select(SeCpu *c)      { imp_network_denied(c); }
static void imp_getsockname(SeCpu *c) { imp_network_denied(c); }
static void imp_getsockopt(SeCpu *c)  { imp_network_denied(c); }
static void imp_setsockopt(SeCpu *c)  { imp_network_denied(c); }
static void imp_gethostname(SeCpu *c) { imp_network_denied(c); }
static void imp_inet_addr(SeCpu *c)   { (void)c; RET((uint64_t)INADDR_NONE); }
static void imp_gethostbyname(SeCpu *c) { (void)c; errno = ENETUNREACH; RET(0); }
static void imp_gethostbyaddr(SeCpu *c) { (void)c; errno = ENETUNREACH; RET(0); }
static void imp_getaddrinfo(SeCpu *c) { (void)c; RET((int64_t)EAI_NONAME); }
static void imp_freeaddrinfo(SeCpu *c) { (void)c; RETV(); }
'''


def run(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(args, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout


def patch_offline_network(source: str) -> str:
    if source.count(PATCH_MARKER):
        if source.count(PATCH_MARKER) != 1:
            raise ValueError("Outlast offline network patch marker is duplicated")
        return source
    if source.count(NETWORK_START) != 1 or source.count(NETWORK_END) != 1:
        raise ValueError("Pinned upstream socket bridge layout changed; refusing a partial offline patch")
    start = source.index(NETWORK_START)
    end = source.index(NETWORK_END, start)
    original = source[start:end]
    required = ("imp_socket", "imp_bind", "imp_listen", "imp_accept", "imp_connect",
                "imp_send", "imp_sendto", "imp_recv", "imp_recvfrom", "imp_shutdown",
                "imp_select", "imp_getsockname", "imp_getsockopt", "imp_setsockopt",
                "imp_gethostname", "imp_inet_addr", "imp_gethostbyname",
                "imp_gethostbyaddr", "imp_getaddrinfo", "imp_freeaddrinfo")
    missing = [name for name in required if name not in original]
    if missing:
        raise ValueError("Pinned Outlast socket bridge is missing expected import(s): " + ", ".join(missing))
    replacement = "#if defined(OAGIN_OUTLAST_OFFLINE)\n" + OFFLINE_STUBS + "\n#else\n" + original + "\n#endif\n\n"
    return source[:start] + replacement + source[end:]


def patch_cmake(source: str) -> str:
    marker = "# OAGIN_OUTLAST_SDL_16K_LINK_OPTIONS_V1"
    if marker in source:
        return source
    anchor = 'add_subdirectory("${ROOT}/third_party/SDL2-2.32.10-src" sdl2 EXCLUDE_FROM_ALL)\n'
    if source.count(anchor) != 1:
        raise ValueError("Pinned Outlast CMake SDL2 source anchor changed")
    patch = anchor + '''
# OAGIN_OUTLAST_SDL_16K_LINK_OPTIONS_V1
if(NOT TARGET SDL2)
    message(FATAL_ERROR "Outlast SDL2 shared target is missing; refusing an unverified page-size build")
endif()
target_link_options(SDL2 PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,noexecstack")
'''
    updated = source.replace(anchor, patch, 1)
    main_anchor = "add_library(main SHARED\n"
    if updated.count(main_anchor) != 1:
        raise ValueError("Pinned Outlast CMake main target anchor changed")
    updated = updated.replace(main_anchor, main_anchor, 1)
    include_anchor = "target_include_directories(main PRIVATE\n"
    if updated.count(include_anchor) != 1:
        raise ValueError("Pinned Outlast CMake include anchor changed")
    offline_marker = "# OAGIN_OUTLAST_OFFLINE_COMPILE_DEFINITION_V1"
    if offline_marker not in updated:
        updated = updated.replace(
            include_anchor,
            offline_marker + "\ntarget_compile_definitions(main PRIVATE OAGIN_OUTLAST_OFFLINE=1)\n\n" + include_anchor,
            1,
        )
    return updated


def patch_android_so_script(source: str) -> str:
    marker = "# OAGIN_OUTLAST_NDK_HOST_STRIP_V1"
    if marker in source:
        return source
    old = 'STRIP="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip"'
    if source.count(old) != 1:
        raise ValueError("Pinned Outlast build script strip-tool anchor changed")
    new = '''# OAGIN_OUTLAST_NDK_HOST_STRIP_V1
: "${OAGIN_NDK_BIN:?OAgin NDK host resolver did not export OAGIN_NDK_BIN}"
STRIP="$OAGIN_NDK_BIN/llvm-strip${OAGIN_NDK_EXE_SUFFIX:-}"'''
    return source.replace(old, new, 1)


def relocate(source_root: Path, repo_root: Path) -> None:
    tool = repo_root / "tools/relocate_sdl_java_package.py"
    java_root = source_root / "android/app/src/main/java"
    native_root = source_root / "android/native"
    sdl_native = source_root / SDL_DIR / "src"
    if not tool.is_file() or not java_root.is_dir() or not native_root.is_dir() or not sdl_native.is_dir():
        raise ValueError("Outlast Java/JNI/SDL source roots are incomplete")
    # Relocate the app package first so the subsequent SDL package can be moved
    # underneath com/oagin/outlast without colliding with the destination.
    run("python3", str(tool), "--java-root", str(java_root), "--native-root", str(native_root),
        "--from-package", "ch.plum.outlast", "--to-package", "com.oagin.outlast")
    run("python3", str(tool), "--java-root", str(java_root), "--native-root", str(native_root),
        "--extra-native-root", str(sdl_native), "--from-package", "org.libsdl.app",
        "--to-package", "com.oagin.outlast.sdl")
    main_c = (native_root / "android_main.c").read_text(encoding="utf-8")
    if "Java_com_oagin_outlast_OutlastActivity_nativeSetAssetManager" not in main_c:
        raise ValueError("Outlast JNI exports were not relocated to the OAgin Activity namespace")
    if "Java_ch_plum_outlast_" in main_c:
        raise ValueError("Legacy Outlast JNI exports remain")


def prepare(source_root: Path, repo_root: Path, expected_commit: str = EXPECTED_COMMIT) -> dict:
    source_root = source_root.resolve()
    actual_commit = run("git", "rev-parse", "HEAD", cwd=source_root).strip()
    if actual_commit != expected_commit:
        raise ValueError(f"Outlast source commit mismatch: expected {expected_commit}, got {actual_commit}")
    license_path = source_root / "LICENSE"
    license_text = license_path.read_text(encoding="utf-8")
    if "MIT License" not in license_text or "This license covers the code in this repository only." not in license_text:
        raise ValueError("Pinned Outlast MIT license scope text changed")
    sdl = source_root / SDL_DIR
    if not (sdl / "CMakeLists.txt").is_file() or not (sdl / "include/SDL.h").is_file() or not (sdl / "LICENSE.txt").is_file():
        raise ValueError("Verified SDL 2.32.10 source dependency is incomplete")

    libc_path = source_root / "runtime/src/libc_bridge.c"
    libc_source = libc_path.read_text(encoding="utf-8")
    libc_path.write_text(patch_offline_network(libc_source), encoding="utf-8")
    cmake_path = source_root / "android/native/CMakeLists.txt"
    cmake_path.write_text(patch_cmake(cmake_path.read_text(encoding="utf-8")), encoding="utf-8")
    android_build_path = source_root / "tools/build_android_so.sh"
    android_build_path.write_text(
        patch_android_so_script(android_build_path.read_text(encoding="utf-8")), encoding="utf-8"
    )
    relocate(source_root, repo_root)
    return {
        "schemaVersion": 1,
        "upstreamCommit": actual_commit,
        "sdlVersion": "2.32.10",
        "sdlSha256": "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165",
        "jniPackages": {"activity": "com.oagin.outlast", "sdl": "com.oagin.outlast.sdl"},
        "offlineSocketPolicy": "compiled-in HLE stubs return ENETUNREACH/EAI_NONAME",
        "sdl16kLinkOptions": True,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Prepare a pinned Outlast source tree for OAgin ARM64.")
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--repo-root", type=Path, required=True)
    p.add_argument("--expected-commit", default=EXPECTED_COMMIT)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    result = prepare(a.source_root, a.repo_root, a.expected_commit)
    output = a.output or (a.source_root / ".oagin-outlast-source-prepared.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("PASS: pinned Outlast source prepared, JNI relocated, offline HLE sockets denied, SDL2 16 KB link options added.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
