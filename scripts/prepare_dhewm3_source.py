#!/usr/bin/env python3
"""Safely prepare pinned dhewm3, SDL2 and OpenAL Soft sources for OAgin Android."""
from __future__ import annotations
import argparse, hashlib, os, shutil, stat, subprocess, sys, tarfile, zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DHEWM3_ARCHIVE = ROOT / "third_party/sources/dhewm3-master.zip"
SDL_ARCHIVE = ROOT / "third_party/sources/SDL2-2.32.10.tar.gz"
OPENAL_ARCHIVE = ROOT / "third_party/sources/openal-soft-1.25.2.tar.gz"
DHEWM3_SHA = "cf8bc8f502b5d6a9ed86e63bb5cb71b8eb273002b84e201ab1b6f703ce720600"
SDL_SHA = "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165"
OPENAL_SHA = "fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894"
OLD_PACKAGE = "org.libsdl.app"
NEW_PACKAGE = "com.oagin.dhewm3.sdl"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_archive(path: Path, expected: str) -> None:
    if not path.is_file() or sha256(path).lower() != expected:
        raise RuntimeError(f"Pinned source archive is missing or has an unexpected SHA-256: {path}")


def safe_unzip(path: Path, destination: Path, max_total: int = 300 * 1024 * 1024) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    total = 0
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            name = item.filename.replace("\\", "/")
            rel = PurePosixPath(name)
            if rel.is_absolute() or any(part in {"", ".", ".."} for part in rel.parts):
                if item.is_dir() and name.endswith("/") and all(p not in {"", ".", ".."} for p in rel.parts):
                    pass
                else:
                    raise RuntimeError(f"Unsafe source archive path: {name}")
            mode = (item.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode): raise RuntimeError(f"Symlink is not accepted in source archive: {name}")
            total += item.file_size
            if total > max_total: raise RuntimeError("Source archive exceeds its extraction size ceiling.")
            target = destination.joinpath(*rel.parts)
            if item.is_dir(): target.mkdir(parents=True, exist_ok=True); continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as src, target.open("wb") as dst: shutil.copyfileobj(src, dst, 1024 * 1024)
    roots = [p for p in destination.iterdir() if p.is_dir()]
    if len(roots) != 1: raise RuntimeError("Unexpected dhewm3 source root layout.")
    root = roots[0]
    if not (root / "neo/CMakeLists.txt").is_file() or not (root / "COPYING.txt").is_file():
        raise RuntimeError("Pinned dhewm3 archive is incomplete.")
    return root


def safe_tar(path: Path, destination: Path, max_total: int = 300 * 1024 * 1024) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    total = 0
    with tarfile.open(path, "r:gz") as archive:
        for item in archive.getmembers():
            rel = PurePosixPath(item.name)
            if rel.is_absolute() or any(p in {"", ".", ".."} for p in rel.parts):
                raise RuntimeError(f"Unsafe tar path: {item.name}")
            if item.issym() or item.islnk():
                link = PurePosixPath(item.linkname)
                parts = list(rel.parent.parts)
                for part in link.parts:
                    if part in {"", "."}: continue
                    if part == "..":
                        if not parts: raise RuntimeError(f"OpenAL Soft archive link escapes its root: {item.name}")
                        parts.pop()
                    else: parts.append(part)
                # The build does not consume legacy convenience links; do not materialize them.
                continue
            if not (item.isdir() or item.isfile()): raise RuntimeError(f"Special entry in source tar: {item.name}")
            if item.isfile():
                total += item.size
                if total > max_total: raise RuntimeError("OpenAL Soft source exceeds extraction size ceiling.")
            target = destination.joinpath(*rel.parts)
            if item.isdir(): target.mkdir(parents=True, exist_ok=True); continue
            target.parent.mkdir(parents=True, exist_ok=True)
            src = archive.extractfile(item)
            if src is None: raise RuntimeError(f"Could not read tar member {item.name}")
            with src, target.open("wb") as dst: shutil.copyfileobj(src, dst, 1024 * 1024)
            target.chmod(0o755 if item.mode & 0o111 else 0o644)
    roots = [p for p in destination.iterdir() if p.is_dir()]
    if len(roots) != 1 or not (roots[0] / "CMakeLists.txt").is_file():
        raise RuntimeError("OpenAL Soft archive root layout is unexpected.")
    return roots[0]


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1: raise RuntimeError(f"Expected one patch anchor in {path}, found {count}.")
    path.write_text(text.replace(old, new), encoding="utf-8")


def patch_openal_soft(source: Path) -> None:
    # NDK 28.2's libc++ range-adaptor operator| fails to instantiate for this
    # std::span-derived FlexArray. Use its explicit data()/size() iterators;
    # this has identical fill semantics and does not change the audio backend.
    auxeffectslot = source / "al/auxeffectslot.cpp"
    replace_once(
        auxeffectslot,
        "    std::ranges::fill(*newarray | std::views::drop(newcount), nullptr);",
        "    std::fill(newarray->data() + newcount, newarray->data() + newarray->size(), nullptr);",
    )
    # Android's NDK exposes <threads.h>, but its C11 TSS interface is not
    # consistently usable from this C++20 build. OpenAL's pthread fallback is
    # fully supported by Bionic and already implemented by this upstream header.
    threads_header = source / "common/althreads.h"
    threads_text = threads_header.read_text(encoding="utf-8")
    old_guard = "#elif defined(__STDC_NO_THREADS__) || !__has_include(<threads.h>)"
    new_guard = "#elif defined(__ANDROID__) || defined(__STDC_NO_THREADS__) || !__has_include(<threads.h>)"
    guard_count = threads_text.count(old_guard)
    if guard_count == 2:
        threads_text = threads_text.replace(old_guard, new_guard)
    elif guard_count == 0 and threads_text.count(new_guard) == 2:
        pass
    else:
        raise RuntimeError(
            "OpenAL althreads.h platform guard layout changed; "
            f"expected two original/patched guards, found {guard_count} original."
        )
    threads_header.write_text(threads_text, encoding="utf-8")


def patch_upstream(source: Path) -> None:
    cmake = source / "neo/CMakeLists.txt"
    text = cmake.read_text(encoding="utf-8")
    text = text.replace('set(DHEWM3BINARY "dhewm3")', 'if(NOT DEFINED DHEWM3BINARY OR DHEWM3BINARY STREQUAL "")\n\tset(DHEWM3BINARY "dhewm3")\nendif()', 1)
    if 'if(NOT DEFINED DHEWM3BINARY' not in text: raise RuntimeError("DHEWM3 target-name patch failed.")
    text = text.replace('find_package(OpenAL REQUIRED)\ninclude_directories(${OPENAL_INCLUDE_DIR})', '''if(OAGIN_OPENAL_SOURCE_DIR)
    if(NOT TARGET OpenAL::OpenAL)
        message(FATAL_ERROR "OAgin requires the OpenAL Soft CMake target OpenAL::OpenAL")
    endif()
    set(OPENAL_LIBRARY OpenAL::OpenAL)
    set(OPENAL_INCLUDE_DIR "${OAGIN_OPENAL_SOURCE_DIR}/include")
else()
    find_package(OpenAL REQUIRED)
endif()
include_directories(${OPENAL_INCLUDE_DIR})''', 1)
    if 'OAGIN_OPENAL_SOURCE_DIR' not in text: raise RuntimeError("OpenAL CMake patch failed.")
    text = text.replace('''	find_package(SDL2 REQUIRED)
	include_directories(${SDL2_INCLUDE_DIR})
	set(SDLx_LIBRARY ${SDL2_LIBRARY})''', '''	if(OAGIN_SDL_SOURCE_DIR)
		if(NOT TARGET SDL2)
			message(FATAL_ERROR "OAgin requires the in-tree SDL2 target")
		endif()
		set(SDLx_LIBRARY SDL2)
		include_directories("${OAGIN_SDL_SOURCE_DIR}/include")
	else()
		find_package(SDL2 REQUIRED)
		include_directories(${SDL2_INCLUDE_DIR})
		set(SDLx_LIBRARY ${SDL2_LIBRARY})
	endif()''', 1)
    if 'OAGIN_SDL_SOURCE_DIR' not in text: raise RuntimeError("SDL2 CMake patch failed.")
    text = text.replace('find_package(CURL QUIET)', '''if(ANDROID)
    set(CURL_FOUND OFF)
else()
    find_package(CURL QUIET)
endif()''', 1)
    android_sys = '''if(ANDROID)
	set(src_sys_base
		sys/cpu.cpp
		sys/threads.cpp
		sys/events.cpp
		sys/sys_local.cpp
		sys/oagin/android_net_disabled.cpp
		sys/posix/posix_main.cpp
		sys/linux/main.cpp
	)
	set(src_sys_core sys/glimp.cpp)
elseif(AROS)'''
    if text.count('if(AROS)') < 1: raise RuntimeError("CMake platform-selection anchor changed.")
    text = text.replace('if(AROS)', android_sys, 1)
    old_exe = 'add_executable(${DHEWM3BINARY} WIN32 MACOSX_BUNDLE\n\t\t${src_core}'
    new_exe = '''if(ANDROID)
	add_library(${DHEWM3BINARY} SHARED
		${src_core}
		${src_sys_base}
		${src_sys_core}
		${src_imgui}
		${src_editor_tools}
	)
	set_target_properties(${DHEWM3BINARY} PROPERTIES
		PREFIX "lib" OUTPUT_NAME "${DHEWM3BINARY}" SUFFIX ".so"
		LIBRARY_OUTPUT_DIRECTORY "${OAGIN_NATIVE_OUTPUT_DIR}"
		POSITION_INDEPENDENT_CODE ON)
else()
	add_executable(${DHEWM3BINARY} WIN32 MACOSX_BUNDLE
		${src_core}'''
    if text.count(old_exe) != 1: raise RuntimeError("CMake executable target anchor changed.")
    text = text.replace(old_exe, new_exe, 1)
    anchor = '''		${src_editor_tools}
	)
	
	if(MSVC'''
    replacement = '''		${src_editor_tools}
	)
endif() # ANDROID shared-library vs desktop executable

if(ANDROID)
	target_include_directories(${DHEWM3BINARY} PRIVATE "${GL4ES_SOURCE_DIR}/include")
	target_link_libraries(${DHEWM3BINARY} GL)
	target_compile_definitions(${DHEWM3BINARY} PRIVATE OAGIN_ANDROID_OFFLINE_ONLY=1)
	target_link_options(${DHEWM3BINARY} PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384" "-Wl,--no-undefined")
endif()

if(MSVC'''
    if text.count(anchor) != 1: raise RuntimeError("CMake target-link insertion anchor changed.")
    text = text.replace(anchor, replacement, 1)
    target_defs_anchor = '''if(HARDLINK_GAME)
	set_target_properties(${DHEWM3BINARY} PROPERTIES COMPILE_DEFINITIONS "${TOOLS_DEFINES}")
	target_include_directories(${DHEWM3BINARY} PRIVATE ${game_includes})
else()
	set_target_properties(${DHEWM3BINARY} PROPERTIES COMPILE_DEFINITIONS "__DOOM_DLL__;${TOOLS_DEFINES}")
endif()'''
    target_defs_replacement = target_defs_anchor + '''

if(D3XP)
  # The D3XP hard-linked core compiles neo/d3xp/Game_local.cpp, whose interface
  # implementations are guarded by _D3XP. Apply after upstream target properties
  # so the Resurrection of Evil core cannot become an abstract idGameLocal.
  target_compile_definitions(${DHEWM3BINARY} PRIVATE _D3XP CTF)
endif()'''
    if text.count(target_defs_anchor) != 1:
        raise RuntimeError("CMake hardlink compile-definition insertion anchor changed.")
    text = text.replace(target_defs_anchor, target_defs_replacement, 1)
    cmake.write_text(text, encoding="utf-8")

    # The upstream D3XP translation unit uses AASFileManager from the compiler
    # subsystem but unlike the base-game Game_local.cpp omits its declaration
    # header. The Android monolithic Resurrection of Evil target is not GAME_DLL,
    # so include the manager definition explicitly for this hard-linked build.
    d3xp_game_local = source / "neo/d3xp/Game_local.cpp"
    replace_once(
        d3xp_game_local,
        '#include "Game_local.h"',
        '#include "Game_local.h"\n#ifndef GAME_DLL\n#include "tools/compilers/aas/AASFileManager.h"\n#endif',
    )

    qgl = source / "neo/renderer/qgl.h"
    qtext = qgl.read_text(encoding="utf-8")
    old = '''#ifdef D3_SDL3
  #include <SDL3/SDL_opengl.h>
#else // SDL1.2 or SDL2
  #include <SDL_opengl.h>
#endif'''
    new = '''#ifdef __ANDROID__
  // OAgin: GL4ES exposes desktop OpenGL headers while translating calls to GLES2.
  #include <GL/gl.h>
  #include <GL/glext.h>
  // The token is part of desktop GL 4.2 / EXT_texture_compression_bptc.
  // GLES headers may omit it; the engine still gates BC7 use on the runtime
  // bptcTextureCompressionAvailable capability before uploading compressed data.
  #ifndef GL_COMPRESSED_RGBA_BPTC_UNORM
    #define GL_COMPRESSED_RGBA_BPTC_UNORM 0x8E8C
  #endif
#elif defined(D3_SDL3)
  #include <SDL3/SDL_opengl.h>
#else // SDL1.2 or SDL2
  #include <SDL_opengl.h>
#endif'''
    if qtext.count(old) != 1: raise RuntimeError("qgl.h OpenGL include anchor changed.")
    qgl.write_text(qtext.replace(old, new), encoding="utf-8")

    # Image_load.cpp uses the unsuffixed BPTC token but does not include qgl.h.
    # Define the enum token in this translation unit as well. This is only a
    # compile-time declaration: runtime uploads remain gated by the upstream
    # bptcTextureCompressionAvailable capability check.
    image_load = source / "neo/renderer/Image_load.cpp"
    image_load_text = image_load.read_text(encoding="utf-8")
    image_anchor = '#include "renderer/Image.h"'
    image_replacement = '''#include "renderer/Image.h"

#if defined(__ANDROID__) && !defined(GL_COMPRESSED_RGBA_BPTC_UNORM)
  #ifdef GL_COMPRESSED_RGBA_BPTC_UNORM_ARB
    #define GL_COMPRESSED_RGBA_BPTC_UNORM GL_COMPRESSED_RGBA_BPTC_UNORM_ARB
  #else
    #define GL_COMPRESSED_RGBA_BPTC_UNORM 0x8E8C
  #endif
#endif'''
    if image_load_text.count(image_anchor) != 1:
        raise RuntimeError("Image_load.cpp BPTC compatibility patch anchor changed.")
    image_load.write_text(image_load_text.replace(image_anchor, image_replacement, 1), encoding="utf-8")

    # A member array cannot be named through the type in sizeof (Clang rejects
    # md3Triangle_t::indexes[0]). md3Triangle_t declares its elements as int,
    # so sizeof(int) is the same compile-time comparison and is valid C++11.
    model_md3 = source / "neo/renderer/Model_md3.cpp"
    replace_once(
        model_md3,
        "		if ( sizeof(md3Triangle_t::indexes[0]) != sizeof(silInfo.indexes[0]) ) {",
        "		if ( sizeof(int) != sizeof(silInfo.indexes[0]) ) {",
    )

    # Android GLES headers expose GLDEBUGPROCARB with a non-const user pointer.
    # Match the API callback typedef; the callback does not mutate userParam.
    renderer_init = source / "neo/renderer/RenderSystem_init.cpp"
    replace_once(
        renderer_init,
        "              const GLchar *message, const void *userParam )",
        "              const GLchar *message, void *userParam )",
    )

    glimp = source / "neo/sys/glimp.cpp"
    gtext = glimp.read_text(encoding="utf-8")
    gtext = gtext.replace('#include "sys/sys_sdl.h"', '#include "sys/sys_sdl.h"\n#ifdef __ANDROID__\n#include <gl4esinit.h>\n#endif', 1)
    if '#include <gl4esinit.h>' not in gtext: raise RuntimeError("GL4ES include patch failed.")
    global_anchor = 'static SDL_Window *window = NULL;'
    global_new = '''static SDL_Window *window = NULL;
#ifdef __ANDROID__
static bool oaginGl4esInitialized = false;
static void OAGIN_GL4ES_GetDrawableSize(int *width, int *height) {
	int w = 0, h = 0;
	if (window) SDL_GL_GetDrawableSize(window, &w, &h);
	if (width) *width = w;
	if (height) *height = h;
}
#endif'''
    if gtext.count(global_anchor) != 1: raise RuntimeError("glimp SDL window declaration changed.")
    gtext = gtext.replace(global_anchor, global_new, 1)
    init_anchor = 'bool GLimp_Init(glimpParms_t parms) {\n\tcommon->Printf("Initializing OpenGL subsystem\\n");'
    init_new = '''bool GLimp_Init(glimpParms_t parms) {
#ifdef __ANDROID__
	SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
	SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
	SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
#endif
	common->Printf("Initializing OpenGL subsystem\\n");'''
    if gtext.count(init_anchor) != 1: raise RuntimeError("glimp init anchor changed.")
    gtext = gtext.replace(init_anchor, init_new, 1)
    ctx_anchor = '\t\tcontext = SDL_GL_CreateContext(window);'
    ctx_new = '''		context = SDL_GL_CreateContext(window);
#ifdef __ANDROID__
		if (!context) {
			common->Warning("Could not create SDL GLES2 context for GL4ES: %s\\n", SDL_GetError());
			return false;
		}
		if (!oaginGl4esInitialized) {
			set_getprocaddress(SDL_GL_GetProcAddress);
			set_getmainfbsize(OAGIN_GL4ES_GetDrawableSize);
			initialize_gl4es();
			oaginGl4esInitialized = true;
		}
#endif'''
    if gtext.count(ctx_anchor) != 1: raise RuntimeError("glimp GL context creation anchor changed.")
    gtext = gtext.replace(ctx_anchor, ctx_new, 1)
    shutdown_anchor = '\tif (context) {\n\t\tSDL_GL_DeleteContext(context);'
    shutdown_new = '''	if (context) {
#ifdef __ANDROID__
		if (oaginGl4esInitialized) {
			close_gl4es();
			oaginGl4esInitialized = false;
		}
#endif
		SDL_GL_DeleteContext(context);'''
    if gtext.count(shutdown_anchor) != 1: raise RuntimeError("glimp shutdown context anchor changed.")
    gtext = gtext.replace(shutdown_anchor, shutdown_new, 1)
    glimp.write_text(gtext, encoding="utf-8")

    main = source / "neo/sys/linux/main.cpp"
    mtext = main.read_text(encoding="utf-8")
    replace_once(main, '#include "sys/platform.h"', '#include "sys/platform.h"\n#if defined(ANDROID) || defined(__ANDROID__)\n#include <SDL_system.h>\nextern "C" DECLSPEC const char * SDLCALL SDL_AndroidGetInternalStoragePath(void);\n#endif')
    # replace_once writes the source file; refresh the in-memory copy before
    # applying the save-path and entry-point edits, or the final write would
    # overwrite the new SDL_system include with the stale pre-patch contents.
    mtext = main.read_text(encoding="utf-8")
    old_save = '''static void SetSavePath()
{
	const char* s = getenv("XDG_DATA_HOME");
	if (s)
		D3_snprintfC99(save_path, sizeof(save_path), "%s/dhewm3", s);
	else
		D3_snprintfC99(save_path, sizeof(save_path), "%s/.local/share/dhewm3", getenv("HOME"));
}'''
    new_save = '''static void SetSavePath()
{
#if defined(ANDROID) || defined(__ANDROID__)
	const char* s = SDL_AndroidGetInternalStoragePath();
	if (!s || !*s) s = "/data/user/0";
	D3_snprintfC99(save_path, sizeof(save_path), "%s/dhewm3", s);
#else
	const char* s = getenv("XDG_DATA_HOME");
	if (s)
		D3_snprintfC99(save_path, sizeof(save_path), "%s/dhewm3", s);
	else {
		const char* home = getenv("HOME");
		if (!home || !*home) home = ".";
		D3_snprintfC99(save_path, sizeof(save_path), "%s/.local/share/dhewm3", home);
	}
#endif
}'''
    if mtext.count(old_save) != 1: raise RuntimeError("Doom3 save-path patch anchor changed.")
    mtext = mtext.replace(old_save, new_save, 1)
    old_main = 'int main(int argc, char **argv) {'
    new_main = '#if defined(ANDROID) || defined(__ANDROID__)\nextern "C" __attribute__((visibility("default"), used)) int SDL_main(int argc, char **argv) {\n#else\nint main(int argc, char **argv) {\n#endif'
    if mtext.count(old_main) != 1: raise RuntimeError("Doom3 main entry point anchor changed.")
    mtext = mtext.replace(old_main, new_main, 1)
    main.write_text(mtext, encoding="utf-8")

    # Android-only transport stub: all sockets and address resolution are unavailable.
    stub_dir = source / "neo/sys/oagin"
    stub_dir.mkdir(parents=True, exist_ok=True)
    (stub_dir / "android_net_disabled.cpp").write_text(r'''/* OAgin Android offline-only transport stub. No socket, DNS or network API is called. */
#include <cstring>
#include "sys/platform.h"
#include "framework/CVarSystem.h"
#include "sys/sys_public.h"

idPort clientPort, serverPort;
idCVar net_ip("net_ip", "127.0.0.1", CVAR_SYSTEM, "networking is disabled in the OAgin offline runtime");
idCVar net_port("net_port", "0", CVAR_SYSTEM | CVAR_INTEGER, "networking is disabled in the OAgin offline runtime");

idPort::idPort() : packetsRead(0), bytesRead(0), packetsWritten(0), bytesWritten(0), netSocket(-1) {
	std::memset(&bound_to, 0, sizeof(bound_to)); bound_to.type = NA_BAD;
}
idPort::~idPort() { Close(); }
bool idPort::InitForPort(int) { Close(); return false; }
void idPort::Close() { netSocket = -1; bound_to.type = NA_BAD; bound_to.port = 0; }
bool idPort::GetPacket(netadr_t &, void *, int &size, int) { size = 0; return false; }
bool idPort::GetPacketBlocking(netadr_t &, void *, int &size, int, int) { size = 0; return false; }
void idPort::SendPacket(const netadr_t, const void *, int) { }

idTCP::idTCP() : fd(-1) { std::memset(&address, 0, sizeof(address)); address.type = NA_BAD; }
idTCP::~idTCP() { Close(); }
bool idTCP::Init(const char *, short) { Close(); return false; }
void idTCP::Close() { fd = -1; address.type = NA_BAD; }
int idTCP::Read(void *, int) { return -1; }
int idTCP::Write(void *, int) { return -1; }

bool Sys_StringToNetAdr(const char *, netadr_t *address, bool) {
	if (address) { std::memset(address, 0, sizeof(*address)); address->type = NA_BAD; }
	return false;
}
const char *Sys_NetAdrToString(const netadr_t) { return "network-disabled"; }
bool Sys_IsLANAddress(const netadr_t) { return false; }
bool Sys_CompareNetAdrBase(const netadr_t, const netadr_t) { return false; }
void Sys_InitNetworking(void) { }
void Sys_ShutdownNetworking(void) { }
''', encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / ".build/dhewm3")
    parser.add_argument("--verify-only", action="store_true", help="prepare and verify pinned sources without compiling")
    args = parser.parse_args()
    for path, expected in ((DHEWM3_ARCHIVE, DHEWM3_SHA), (SDL_ARCHIVE, SDL_SHA), (OPENAL_ARCHIVE, OPENAL_SHA)):
        verify_archive(path, expected)
    work = args.work_dir.resolve()
    if work.exists(): shutil.rmtree(work)
    source_root = safe_unzip(DHEWM3_ARCHIVE, work / "source")
    sdl = safe_tar(SDL_ARCHIVE, work / "deps/sdl")
    openal = safe_tar(OPENAL_ARCHIVE, work / "deps/openal")
    if sdl.name != "SDL2-2.32.10" or openal.name != "openal-soft-1.25.2":
        raise RuntimeError("Pinned SDL or OpenAL Soft source directory version differs.")
    patch_openal_soft(openal)
    patch_upstream(source_root)

    java_root = sdl / "android-project/app/src/main/java"
    native_root = sdl / "src"
    if not (java_root / "org/libsdl/app/SDLActivity.java").is_file():
        raise RuntimeError("SDL Android Java Activity is missing from the pinned SDL source.")
    subprocess.run([os.environ.get("PYTHON", "python3"), str(ROOT / "tools/relocate_sdl_java_package.py"),
                    "--java-root", str(java_root), "--native-root", str(native_root),
                    "--from-package", OLD_PACKAGE, "--to-package", NEW_PACKAGE], check=True)
    android_c = native_root / "core/android/SDL_android.c"
    native_text = android_c.read_text(encoding="utf-8")
    if "com_oagin_dhewm3_sdl" not in native_text or "org_libsdl_app" in native_text:
        raise RuntimeError("SDL native JNI prefix was not relocated together with Java sources.")
    module_java = ROOT / "dhewm3-runtime/src/main/java"
    source_package = java_root / "com/oagin/dhewm3/sdl"
    if not source_package.is_dir(): raise RuntimeError("Relocated SDL Java package is missing.")
    target_package = module_java / "com/oagin/dhewm3/sdl"
    if target_package.exists(): shutil.rmtree(target_package)
    target_package.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_package, target_package)
    patcher = ROOT / "tools/patch_sdl_android_activity.py"
    subprocess.run([sys.executable, str(patcher), "--activity", str(target_package / "SDLActivity.java")], check=True)

    # Cross-check exact source markers after all patches have been applied.
    cmake_text = (source_root / "neo/CMakeLists.txt").read_text(encoding="utf-8")
    glimp_text = (source_root / "neo/sys/glimp.cpp").read_text(encoding="utf-8")
    main_text = (source_root / "neo/sys/linux/main.cpp").read_text(encoding="utf-8")
    image_load_text = (source_root / "neo/renderer/Image_load.cpp").read_text(encoding="utf-8")
    renderer_init_text = (source_root / "neo/renderer/RenderSystem_init.cpp").read_text(encoding="utf-8")
    model_md3_text = (source_root / "neo/renderer/Model_md3.cpp").read_text(encoding="utf-8")
    if not all(marker in cmake_text for marker in ("android_net_disabled.cpp", "add_library(${DHEWM3BINARY} SHARED", "OAGIN_OPENAL_SOURCE_DIR", "OAGIN_SDL_SOURCE_DIR", 'target_include_directories(${DHEWM3BINARY} PRIVATE "${GL4ES_SOURCE_DIR}/include")')):
        raise RuntimeError("dhewm3 CMake Android source preparation did not complete all required patches.")
    if not all(marker in glimp_text for marker in ("initialize_gl4es()", "close_gl4es()", "SDL_GL_CONTEXT_PROFILE_ES")):
        raise RuntimeError("dhewm3 GL4ES/GLES2 renderer patch is incomplete.")
    if ('extern "C" __attribute__((visibility("default"), used)) int SDL_main' not in main_text
            or "SDL_AndroidGetInternalStoragePath" not in main_text
            or 'extern "C" DECLSPEC const char * SDLCALL SDL_AndroidGetInternalStoragePath(void);' not in main_text
            or "#include <SDL_system.h>" not in main_text
            or "#if defined(ANDROID) || defined(__ANDROID__)" not in main_text):
        raise RuntimeError("dhewm3 Android SDL_main/save-path/SDL_system include patch is incomplete.")
    if not (source_root / "neo/sys/oagin/android_net_disabled.cpp").is_file():
        raise RuntimeError("Offline network stub is missing.")
    if not all(marker in image_load_text for marker in (
        "#if defined(__ANDROID__) && !defined(GL_COMPRESSED_RGBA_BPTC_UNORM)",
        "#define GL_COMPRESSED_RGBA_BPTC_UNORM 0x8E8C",
        "if ( isBC7 && !glConfig.bptcTextureCompressionAvailable )",
        "glConfig.bptcTextureCompressionAvailable",
    )):
        raise RuntimeError("Android Image_load.cpp BC7 enum fallback or runtime capability guard is incomplete.")
    if 'R_CheckExtension( "GL_ARB_texture_compression_bptc" )' not in renderer_init_text:
        raise RuntimeError("dhewm3 BC7 runtime extension detection changed; refusing unsafe fallback.")
    if "const GLchar *message, void *userParam )" not in renderer_init_text:
        raise RuntimeError("dhewm3 Android GL debug callback does not match the GLES callback typedef.")
    if "const GLchar *message, const void *userParam )" in renderer_init_text:
        raise RuntimeError("dhewm3 Android GL debug callback still uses an incompatible const user pointer.")
    if "sizeof(int) != sizeof(silInfo.indexes[0])" not in model_md3_text:
        raise RuntimeError("dhewm3 Model_md3.cpp C++11 member-size comparison patch is missing.")
    if "sizeof(md3Triangle_t::indexes[0])" in model_md3_text:
        raise RuntimeError("dhewm3 Model_md3.cpp still uses the invalid non-static member-size expression.")
    if "if(D3XP)" not in cmake_text or "target_compile_definitions(${DHEWM3BINARY} PRIVATE _D3XP CTF)" not in cmake_text:
        raise RuntimeError("dhewm3 Android Resurrection of Evil build is missing the upstream _D3XP/CTF compile definitions.")
    if args.verify_only:
        print("PASS: dhewm3 1.5.5, SDL2 2.32.10 and OpenAL Soft 1.25.2 pinned sources verified; Android CMake, SDL JNI, GLES2/GL4ES, BC7 enum fallback with runtime capability gating, MD3 C++11 sizeof fix, app storage and offline network patches applied.")
    else:
        print(f"Prepared source: {source_root}\nSDL source: {sdl}\nOpenAL Soft source: {openal}")
    return 0

if __name__ == "__main__":
    try: raise SystemExit(main())
    except (OSError, zipfile.BadZipFile, tarfile.TarError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"ERROR: {exc}")
