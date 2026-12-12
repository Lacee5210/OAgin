#!/usr/bin/env python3
"""Patch the pinned JK2MV source for OAgin Android ARM64."""
from pathlib import Path
import argparse, re, sys

def d(text): return text.replace("${", chr(36)+"{")
def once(text, old, new, label):
    n=text.count(old)
    if n!=1: raise RuntimeError(f"{label}: expected exactly one block, found {n}")
    return text.replace(old,new,1)
def between(text, begin, end, new, label):
    a=text.index(begin); b=text.index(end,a)
    if b<=a: raise RuntimeError(f"{label}: invalid source range")
    return text[:a]+new+text[b:]

def patch_root(src):
    path=src/"CMakeLists.txt"; t=path.read_text(encoding="utf-8")
    marker='set(SystemProcessor "${CMAKE_SYSTEM_PROCESSOR}" CACHE STRING "Option to override CMAKE_SYSTEM_PROCESSOR")'
    block=marker+r"""

# OAGIN_JK2MV_ANDROID_PORT
if(ANDROID)
 set(BuildMVMP ON CACHE BOOL "" FORCE)
 set(BuildMVDED OFF CACHE BOOL "" FORCE)
 set(BuildMVSDK OFF CACHE BOOL "" FORCE)
 set(BuildPortableVersion ON CACHE BOOL "" FORCE)
 set(UseInternalZLIB ON CACHE BOOL "" FORCE)
 set(UseInternalMiniZip ON CACHE BOOL "" FORCE)
 set(UseInternalJPEG ON CACHE BOOL "" FORCE)
 set(UseInternalPNG ON CACHE BOOL "" FORCE)
 set(UseInternalSDL2 OFF CACHE BOOL "" FORCE)
 set(UseInternalOpenAL OFF CACHE BOOL "" FORCE)
 set(CMAKE_POSITION_INDEPENDENT_CODE ON)
 set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
 set(CMAKE_EXE_LINKER_FLAGS "${CMAKE_EXE_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
endif()
"""
    if "OAGIN_JK2MV_ANDROID_PORT" not in t:
        t=once(t,marker,block,"root CMake Android config")
        path.write_text(d(t),encoding="utf-8",newline="\n")

def patch_src(src):
    path=src/"src/CMakeLists.txt"; t=path.read_text(encoding="utf-8")
    setup_marker = "# OAGIN_ANDROID_MVSDK_SETUP_HEADER"
    setup_block = """\n# OAGIN_ANDROID_MVSDK_SETUP_HEADER\n# The Android client builds the SDK-backed menu module without enabling the
# SDK's standalone QVM targets. Generate the small version header that the
# menu's C sources still include.
set(MVSDK_VERSION "OAgin-pinned-mvsdk-4c7c463")
configure_file(
    "${CMAKE_CURRENT_SOURCE_DIR}/mvsdk/code/mvsdk_setup.h.in"
    "${CMAKE_BINARY_DIR}/mvsdk_setup.h"
    @ONLY
)
"""
    if setup_marker not in t:
        t=once(t, 'set(MVGLOBALIncludeDirs ${MVGLOBALIncludeDirs} ${CMAKE_BINARY_DIR})',
               'set(MVGLOBALIncludeDirs ${MVGLOBALIncludeDirs} ${CMAKE_BINARY_DIR})'+setup_block,
               "mvsdk setup header generation")
    old=d(r"""	# OpenGL
	set(OpenGL_GL_PREFERENCE GLVND)
	find_package(OpenGL)
	if(NOT OPENGL_FOUND)
		message(FATAL_ERROR "OpenGL dev files not found!")
	endif()
	set(MVMPIncludeDirs ${MVMPIncludeDirs} ${OPENGL_INCLUDE_DIR})
	set(MVMPLibraries ${MVMPLibraries} ${OPENGL_LIBRARIES})
""")
    new=r"""	# OpenGL
	if(ANDROID)
		if(NOT EXISTS "${OAGIN_JK2MV_GL_LIBRARY}" OR NOT IS_DIRECTORY "${OAGIN_JK2MV_GL_INCLUDE_DIR}")
			message(FATAL_ERROR "OAgin GL4ES Android library or headers are missing.")
		endif()
		add_library(OaginGL SHARED IMPORTED GLOBAL)
		set_target_properties(OaginGL PROPERTIES IMPORTED_LOCATION "${OAGIN_JK2MV_GL_LIBRARY}")
		set(MVMPIncludeDirs ${MVMPIncludeDirs} "${OAGIN_JK2MV_GL_INCLUDE_DIR}")
		set(MVMPLibraries ${MVMPLibraries} OaginGL)
	else()
		set(OpenGL_GL_PREFERENCE GLVND)
		find_package(OpenGL)
		if(NOT OPENGL_FOUND)
			message(FATAL_ERROR "OpenGL dev files not found!")
		endif()
		set(MVMPIncludeDirs ${MVMPIncludeDirs} ${OPENGL_INCLUDE_DIR})
		set(MVMPLibraries ${MVMPLibraries} ${OPENGL_LIBRARIES})
	endif()
"""
    if "add_library(OaginGL SHARED IMPORTED" not in t: t=once(t,old,new,"OpenGL")
    openal=r"""	if(NOT ANDROID)
		if(UseInternalOpenAL)
			set(MVMPLibraries ${MVMPLibraries} ${LIBDir}/OpenAL/lib/${Architecture}/OpenAL32.lib)
			set(MVMPIncludeDirs ${MVMPIncludeDirs} "${LIBDir}/OpenAL/include")
		else()
			find_package(OpenAL)
			if(NOT OPENAL_FOUND)
				message(FATAL_ERROR "OpenAL dev files not found!")
			endif()
			set(MVMPIncludeDirs ${MVMPIncludeDirs} ${OPENAL_INCLUDE_DIR})
			set(MVMPLibraries ${MVMPLibraries} ${OPENAL_LIBRARY})
		endif()
	endif()
"""
    if "if(NOT ANDROID)\n\t\tif(UseInternalOpenAL)" not in t:
        t=between(t,"\tif(UseInternalOpenAL)\n","\t# SDL2\n",openal,"OpenAL")
    sdl=r"""	# SDL2
	if(ANDROID)
		if(NOT EXISTS "${OAGIN_JK2MV_SDL2_LIBRARY}" OR NOT IS_DIRECTORY "${OAGIN_JK2MV_SDL2_INCLUDE_DIR}")
			message(FATAL_ERROR "OAgin SDL2 Android library or headers are missing.")
		endif()
		add_library(OaginSDL2 SHARED IMPORTED GLOBAL)
		set_target_properties(OaginSDL2 PROPERTIES IMPORTED_LOCATION "${OAGIN_JK2MV_SDL2_LIBRARY}")
		set(MVMPIncludeDirs ${MVMPIncludeDirs} "${OAGIN_JK2MV_SDL2_INCLUDE_DIR}")
		set(MVMPLibraries ${MVMPLibraries} OaginSDL2)
	elseif(UseInternalSDL2)
		set(MVMPLibraries ${MVMPLibraries}
			${LIBDir}/SDL2/lib/${Architecture}/SDL2main.lib
			${LIBDir}/SDL2/lib/${Architecture}/SDL2.lib
		)
		set(MVMPIncludeDirs ${MVMPIncludeDirs} "${LIBDir}/SDL2/include")
	else()
		find_package(SDL2)
		if(NOT SDL2_FOUND)
			message(FATAL_ERROR "libsdl2 dev files not found!")
		endif()
		set(MVMPIncludeDirs ${MVMPIncludeDirs} ${SDL2_INCLUDE_DIR})
		set(MVMPLibraries ${MVMPLibraries} ${SDL2_LIBRARY})
	endif()
"""
    if "add_library(OaginSDL2 SHARED IMPORTED" not in t:
        t=between(t,"\t# SDL2\n","\t# EAX\n",sdl,"SDL2")
    pos=t.index("\t# Project\n")
    tail=once(t[pos:],"\t# Project\n\tif(WIN32)\n",
        "\t# Project\n\tif(ANDROID)\n\t\tadd_library(${MVMP} SHARED ${MVMPFiles})\n\telseif(WIN32)\n",
        "Android client target")
    t=t[:pos]+tail
    link=d("\ttarget_link_libraries(${MVMP} ${MVMPLibraries} ${JPEG_LIBRARIES} ${PNG_LIBRARIES} ${MINIZIP_LIBRARIES} ${ZLIB_LIBRARIES})")
    if "GLESv1_CM GLESv2" not in t:
        t=once(t,link,link+r"""

	if(ANDROID)
		target_link_libraries(${MVMP} android log EGL GLESv1_CM GLESv2)
		set_target_properties(${MVMP} PROPERTIES PREFIX "lib" OUTPUT_NAME "jk2mvmp" SUFFIX ".so")
	endif()
""","Android platform libraries")
    path.write_text(d(t),encoding="utf-8",newline="\n")

def patch_unix(src):
    path=src/"src/sys/sys_unix.cpp"; t=path.read_text(encoding="utf-8")
    fn=t.index("void Sys_PlatformInit( int argc, char *argv[] )")
    sub=t[fn:]
    m=re.search(r"(?m)^[ \t]*int[ \t]+crashfd\[2\];",sub)
    if not m: raise RuntimeError("Sys_PlatformInit crash pipe declaration not found")
    start=fn+m.start()
    end=t.index("\tstruct sigaction act;",start)
    if "#if !defined(__ANDROID__)" not in t[fn:end+100]:
        t=t[:start]+"#if !defined(__ANDROID__)\n"+t[start:end]+"#else\n\tcrashlogfd = -1; // No fork-based crash logger on Android.\n#endif\n"+t[end:]
    hs=t.index("char *Sys_DefaultHomePath(void)"); he=t.index("\n}\n",hs)+3; home=t[hs:he]
    if "#if defined(__ANDROID__)" not in home:
        home=home.replace("#if defined(INSTALLED)", """#if defined(__ANDROID__)
	if (*homePath) return homePath;
	const char *androidHome = getenv("HOME");
	if (androidHome && *androidHome) {
		Q_strncpyz(homePath, androidHome, sizeof(homePath));
		if (mkdir(homePath, 0777) && errno != EEXIST) return "";
		return homePath;
	}
	return Sys_Cwd();
#elif defined(INSTALLED)""",1)
        if "#if defined(__ANDROID__)" not in home: raise RuntimeError("Sys_DefaultHomePath patch failed")
        t=t[:hs]+home+t[he:]
    path.write_text(t,encoding="utf-8",newline="\n")

def patch_sound(src):
    path=src/"src/client/snd_local.h"
    t=path.read_text(encoding="utf-8")
    old="#define USE_OPENAL"
    new="""#if !defined(__ANDROID__)
#define USE_OPENAL
#endif
"""
    if "OAGIN_ANDROID_DISABLE_OPENAL_BACKEND" not in t:
        t=once(t, old, "#define OAGIN_ANDROID_DISABLE_OPENAL_BACKEND 1\n"+new.rstrip("\n"), "Android SDL audio backend")
        path.write_text(t,encoding="utf-8",newline="\n")


    mp3 = src/"libs/mp3/towave.c"
    mt = mp3.read_text(encoding="utf-8")
    old_oss = "#ifdef __linux__\\n#include <sys/ioctl.h>\\n#include <sys/soundcard.h>\\n#include <fcntl.h>\\n#include <errno.h>\\n#endif"
    new_oss = "#if defined(__linux__) && !defined(__ANDROID__)\\n#include <sys/ioctl.h>\\n#include <sys/soundcard.h>\\n#include <fcntl.h>\\n#include <errno.h>\\n#endif // OAGIN_ANDROID_SKIP_OSS_HEADERS"
    if "OAGIN_ANDROID_SKIP_OSS_HEADERS" not in mt:
        if old_oss not in mt:
            raise RuntimeError("legacy MP3 OSS include block not found")
        mt = mt.replace(old_oss, new_oss + "\n#endif // OAGIN_ANDROID_SKIP_OSS_HEADERS", 1)
        mp3.write_text(mt, encoding="utf-8")

    dma = src/"src/client/snd_dma.cpp"
    dt = dma.read_text(encoding="utf-8")
    stub_marker = "OAGIN_ANDROID_SDL_AUDIO_OPENAL_STUB"
    if stub_marker not in dt:
        include = '#include "client.h"'
        if include not in dt:
            raise RuntimeError("snd_dma.cpp include anchor not found")
        dt = dt.replace(include, include + """

#ifndef USE_OPENAL
// The Android client uses SDL's DMA backend; keep legacy OpenAL state checks false.
int s_UseOpenAL = 0;
#endif
// OAGIN_ANDROID_SDL_AUDIO_OPENAL_STUB
""", 1)
        dma.write_text(dt,encoding="utf-8",newline="\n")

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--source",required=True,type=Path)
    src=parser.parse_args().source.resolve()
    if not (src/"src/mvsdk/code/ui/CMakeLists.txt").is_file():
        print(f"ERROR: recursive JK2MV source tree incomplete: {src}",file=sys.stderr); return 2
    try: patch_root(src); patch_src(src); patch_unix(src); patch_sound(src)
    except Exception as exc:
        print(f"ERROR: JK2MV Android patch failed safely: {exc}",file=sys.stderr); return 3
    print("PASS: pinned JK2MV Android compatibility patch applied."); return 0
if __name__=="__main__": raise SystemExit(main())
