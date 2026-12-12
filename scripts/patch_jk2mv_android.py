#!/usr/bin/env python3
"""Patch the pinned JK2MV source for OAgin Android ARM64."""
from pathlib import Path
import argparse, sys
def once(text, old, new, label):
    n=text.count(old)
    if n!=1: raise RuntimeError(f"{label}: expected one source block, found {n}")
    return text.replace(old,new,1)
def dollar(text): return text.replace("${", chr(36)+"{")
def patch_root(src):
    p=src/"CMakeLists.txt"; t=p.read_text(encoding="utf-8")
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
        t=once(t,marker,block,"root CMake Android configuration"); p.write_text(dollar(t),encoding="utf-8",newline="\n")
def patch_src(src):
    p=src/"src/CMakeLists.txt"; t=p.read_text(encoding="utf-8")
    old=dollar(r"""	# OpenGL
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
    old=dollar(r"""	if(UseInternalOpenAL)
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
""")
    new=r"""	if(NOT ANDROID)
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
    if "if(NOT ANDROID)\n\t\tif(UseInternalOpenAL)" not in t: t=once(t,old,new,"OpenAL")
    old=dollar(r"""	# SDL2
	if(UseInternalSDL2)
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
""")
    new=r"""	# SDL2
	if(ANDROID)
		if(NOT EXISTS "${OAGIN_JK2MV_SDL2_LIBRARY}" OR NOT IS_DIRECTORY "${OAGIN_JK2MV_SDL2_INCLUDE_DIR}")
			message(FATAL_ERROR "OAgin SDL2 Android library or headers are missing.")
		endif()
		add_library(OaginSDL2 SHARED IMPORTED GLOBAL)
		set_target_properties(OaginSDL2 PROPERTIES IMPORTED_LOCATION "${OAGIN_JK2MV_SDL2_LIBRARY}")
		set(MVMPIncludeDirs ${MVMPIncludeDirs} "${OAGIN_JK2MV_SDL2_INCLUDE_DIR}")
		set(MVMPLibraries ${MVMPLibraries} OaginSDL2)
	elseif(UseInternalSDL2)
		set(MVMPLibraries ${MVMPLibraries} ${LIBDir}/SDL2/lib/${Architecture}/SDL2main.lib ${LIBDir}/SDL2/lib/${Architecture}/SDL2.lib)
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
    if "add_library(OaginSDL2 SHARED IMPORTED" not in t: t=once(t,old,new,"SDL2")
    pos=t.index("\t# Project\n")
    tail=once(t[pos:],"\t# Project\n\tif(WIN32)\n",
        "\t# Project\n\tif(ANDROID)\n\t\tadd_library(${MVMP} SHARED ${MVMPFiles})\n\telseif(WIN32)\n","Android shared client target")
    t=t[:pos]+tail
    link=dollar("\ttarget_link_libraries(${MVMP} ${MVMPLibraries} ${JPEG_LIBRARIES} ${PNG_LIBRARIES} ${MINIZIP_LIBRARIES} ${ZLIB_LIBRARIES})")
    if "GLESv1_CM GLESv2" not in t:
        t=once(t,link,link+r"""

	if(ANDROID)
		target_link_libraries(${MVMP} PRIVATE android log EGL GLESv1_CM GLESv2)
		set_target_properties(${MVMP} PROPERTIES PREFIX "lib" OUTPUT_NAME "jk2mvmp" SUFFIX ".so")
	endif()
""","Android platform libraries")
    p.write_text(dollar(t),encoding="utf-8",newline="\n")
def patch_unix(src):
    p=src/"src/sys/sys_unix.cpp"; t=p.read_text(encoding="utf-8")
    fn=t.index("void Sys_PlatformInit( int argc, char *argv[] )")
    start=t.index("\tint\t\tcrashfd[2];",fn); end=t.index("\tstruct sigaction act;",start)
    if "#if !defined(__ANDROID__)" not in t[fn:end+100]:
        t=t[:start]+"#if !defined(__ANDROID__)\n"+t[start:end]+"#else\n\tcrashlogfd = -1; // No fork-based crash logger on Android.\n#endif\n"+t[end:]
    hs=t.index("char *Sys_DefaultHomePath(void)"); he=t.index("\n}\n",hs)+3; home=t[hs:he]
    if "#if defined(__ANDROID__)" not in home:
        home=home.replace("#if defined(INSTALLED)", """#if defined(__ANDROID__)
	if (*homePath) return homePath;
	const char *androidHome = getenv("HOME");
	if (androidHome && *androidHome) {
		Q_strncpyz(homePath, androidHome, sizeof(homePath));
		if (!Sys_Mkdir(homePath)) return "";
		return homePath;
	}
	return Sys_Cwd();
#elif defined(INSTALLED)""",1)
        if "#if defined(__ANDROID__)" not in home: raise RuntimeError("Sys_DefaultHomePath patch failed")
        t=t[:hs]+home+t[he:]
    p.write_text(t,encoding="utf-8",newline="\n")
def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--source",required=True,type=Path)
    src=parser.parse_args().source.resolve()
    if not (src/"src/mvsdk/code/ui/CMakeLists.txt").is_file():
        print(f"ERROR: recursive JK2MV source checkout incomplete: {src}",file=sys.stderr); return 2
    try: patch_root(src); patch_src(src); patch_unix(src)
    except Exception as exc:
        print(f"ERROR: patch failed safely: {exc}",file=sys.stderr); return 3
    print("PASS: pinned JK2MV Android patch applied."); return 0
if __name__=="__main__": raise SystemExit(main())
