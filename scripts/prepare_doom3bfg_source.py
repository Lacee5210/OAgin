#!/usr/bin/env python3
"""Apply the reviewed OAgin-only Android build configuration to pinned BFG sources."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

EXPECTED_COMMIT = "413a7b318078286ce5c4f2c4c1923491586999c1"
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"


def patch_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label} patch anchor in {path}, found {count}.")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def prepare(source: Path) -> None:
    source = source.resolve()
    commit = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if commit != EXPECTED_COMMIT:
        raise RuntimeError(f"Refusing unreviewed BFG source commit {commit}; expected {EXPECTED_COMMIT}.")

    root_cmake = source / "Q3E/src/main/jni/CMakeLists.txt"
    bfg_cmake = source / "Q3E/src/main/jni/doom3bfg/CMakeLists.txt"
    bfg_neo_cmake = source / "Q3E/src/main/jni/doom3bfg/neo/CMakeLists.txt"
    sdl_cmake = source / "Q3E/src/main/jni/deplibs/SDL2/CMakeLists.txt"
    sdl_android_source = source / "Q3E/src/main/jni/deplibs/SDL2/src/core/android/SDL_android.c"
    q3e_bridge = source / "Q3E/src/main/jni/q3e/q3e.c"
    q3e_misc_c = source / "Q3E/src/main/jni/q3e/q3emisc.c"
    q3e_misc_h = source / "Q3E/src/main/jni/q3e/q3emisc.h"
    openal_cmake = source / "doom3/neo/externlibs/openal-soft/CMakeLists.txt"
    oboe_cmake = source / "Q3E/src/main/jni/deplibs/oboe/CMakeLists.txt"
    required = [
        root_cmake,
        bfg_cmake,
        oboe_cmake,
        source / "Q3E/src/main/jni/doom3bfg/neo/CMakeLists.txt",
        source / "Q3E/src/main/jni/q3e/CMakeLists.txt",
        sdl_cmake,
        sdl_android_source,
        q3e_bridge,
        source / "Q3E/src/main/jni/q3e/q3esdl2.h",
        q3e_misc_c,
        q3e_misc_h,
        source / "Q3E/src/main/jni/deplibs/libdwarf/CMakeLists.txt",
        source / "Q3E/src/main/jni/common/bt/CMakeLists.txt",
        openal_cmake,
        source / "doom3/neo/sys/android/sys_android.h",
    ]
    missing = [str(path.relative_to(source)) for path in required if not path.is_file()]
    if missing:
        raise RuntimeError("Pinned BFG Android source checkout is incomplete: " + ", ".join(missing))

    # SDL2 is linked statically into RBDoom3BFG. This prevents a second generic
    # libSDL2.so from colliding with the isolated SDL runtimes already in OAgin.
    patch_once(
        root_cmake,
        'if(Q3E_SDL)\n    set(Q3E_SDL2_INCLUDE_PATH',
        '''if(Q3E_SDL)
    # OAgin: statically link SDL2 into the BFG engine to avoid a generic libSDL2.so.
    set(SDL_SHARED OFF CACHE BOOL "OAgin BFG uses static SDL2" FORCE)
    set(SDL_STATIC ON CACHE BOOL "OAgin BFG uses static SDL2" FORCE)
    set(SDL_STATIC_PIC ON CACHE BOOL "OAgin BFG static SDL2 must be PIC" FORCE)
    set(Q3E_SDL2_INCLUDE_PATH''',
        "static SDL2 configuration",
    )

    # The initial OAgin port intentionally uses the Android GLES backend only.
    # Upstream builds the Vulkan subdirectory as a second target; skip it on Android.
    patch_once(
        bfg_cmake,
        '''# Vulkan backend
set(RBDOOM3BFG_BACKEND "Vulkan")
add_subdirectory (neo "vkdoom3bfg")''',
        '''# OAgin: the first Android runtime is GLES-only; Vulkan is a separate follow-up.
if(NOT ANDROID)
    set(RBDOOM3BFG_BACKEND "Vulkan")
    add_subdirectory (neo "vkdoom3bfg")
endif()''',
        "Android GLES-only backend selection",
    )

    # Upstream's SDL selection lives in the BFG renderer CMakeLists, not
    # doom3bfg/CMakeLists.txt. Keep desktop discovery unchanged, but make Android
    # link the Q3E parent's SDL2-static target explicitly.
    patch_once(
        bfg_neo_cmake,
        """if(NOT ANDROID)
		if(SDL2)
			find_package(SDL2 REQUIRED)
			include_directories(${SDL2_INCLUDE_DIRS})
			set(SDLx_LIBRARY ${SDL2_LIBRARIES})
		else()
			find_package(SDL REQUIRED)
			include_directories(${SDL_INCLUDE_DIR})
			set(SDLx_LIBRARY ${SDL_LIBRARY})
		endif()
		endif()""",
        """if(ANDROID)
			# OAgin: use the static SDL2 target created by Q3E's SDL subdirectory.
			set(SDLx_LIBRARY SDL2-static)
		else()
			if(SDL2)
				find_package(SDL2 REQUIRED)
				include_directories(${SDL2_INCLUDE_DIRS})
				set(SDLx_LIBRARY ${SDL2_LIBRARIES})
			else()
				find_package(SDL REQUIRED)
				include_directories(${SDL_INCLUDE_DIR})
				set(SDLx_LIBRARY ${SDL_LIBRARY})
			endif()
		endif()""",
        "explicit Android SDL2 target link",
    )

    # Q3E's loader resolves SDL_Android_GetAPI dynamically from the game
    # library, so a regular static archive link can otherwise dead-strip it.
    patch_once(
        bfg_neo_cmake,
        """	    	${CMAKE_DL_LIBS}
			)
	endif()""",
        """	    	${CMAKE_DL_LIBS}
			)

        if(ANDROID)
            # q3esdl2.c resolves this SDL entry point through dlsym() on the
            # game library handle. Force extraction from SDL2-static and keep
            # the default-visible function in libRBDoom3BFG.so's .dynsym table.
            set_property(TARGET RBDoom3BFG${RBDOOM3BFG_BACKEND}
                APPEND_STRING PROPERTY LINK_FLAGS " -Wl,-u,SDL_Android_GetAPI")
        endif()
	endif()""",
        "retain SDL_Android_GetAPI dynamic export",
    )

    # Fail during source preparation, rather than at Ninja generation, if the
    # pinned SDL CMake no longer declares the static target we link above.
    sdl_text = sdl_cmake.read_text(encoding="utf-8")
    if "add_library(SDL2-static STATIC ${SOURCE_FILES})" not in sdl_text:
        raise RuntimeError("Pinned SDL2 CMake does not define the expected SDL2-static target.")

    # SDL2 is statically linked into libRBDoom3BFG.so. Android calls the
    # library's JNI_OnLoad during System.load(); returning 0 is an invalid
    # JNI version and causes the entire BFG Core load to fail.
    patch_once(
        sdl_android_source,
        """JNIEXPORT int JNICALL JNI_OnLoad(JavaVM *vm, void *reserved)
{
    return 0;
}""",
        """JNIEXPORT int JNICALL JNI_OnLoad(JavaVM *vm, void *reserved)
{
    (void)vm;
    (void)reserved;
    return JNI_VERSION_1_6;
}""",
        "SDL JNI_OnLoad version contract",
    )

    # The 0.5.80 device log ends inside Q3EJNI.init before upstream redirects
    # stdout/stderr. Redirect to the already-created private BFG base directory
    # before signal setup, dlopen/dlsym and SDL initialization so an early abort
    # cannot erase the only useful startup trace.
    patch_once(
        q3e_misc_h,
        "void Q3E_RedirectOutput(void);",
        "void Q3E_RedirectOutput(void);\nint Q3E_RedirectOutputAt(const char *directory);",
        "absolute-path native output declaration",
    )
    patch_once(
        q3e_misc_c,
        """void Q3E_RedirectOutput(void)
{
	LOGI("Q3E open redirect output");
	f_stdout = freopen("stdout.txt","w",stdout);
	setvbuf(stdout, NULL, _IONBF, 0);
	f_stderr = freopen("stderr.txt","w",stderr);
	setvbuf(stderr, NULL, _IONBF, 0);
}""",
        """void Q3E_RedirectOutput(void)
{
	Q3E_RedirectOutputAt(".");
}

int Q3E_RedirectOutputAt(const char *directory)
{
	char stdoutPath[4096];
	char stderrPath[4096];
	int stdoutLength;
	int stderrLength;

	if (!directory || !*directory)
		return -1;
	stdoutLength = snprintf(stdoutPath, sizeof(stdoutPath), "%s/%s", directory, "stdout.txt");
	stderrLength = snprintf(stderrPath, sizeof(stderrPath), "%s/%s", directory, "stderr.txt");
	if (stdoutLength <= 0 || stdoutLength >= (int)sizeof(stdoutPath)
			|| stderrLength <= 0 || stderrLength >= (int)sizeof(stderrPath))
		return -1;

	LOGI("Q3E open redirect output at %s", directory);
	f_stdout = freopen(stdoutPath, "w", stdout);
	if (f_stdout)
		setvbuf(stdout, NULL, _IONBF, 0);
	f_stderr = freopen(stderrPath, "w", stderr);
	if (f_stderr)
		setvbuf(stderr, NULL, _IONBF, 0);
	LOGI("Q3E output redirect result: stdout=%d stderr=%d",
			f_stdout != NULL, f_stderr != NULL);
	return (f_stdout && f_stderr) ? 0 : -1;
}""",
        "absolute-path native output implementation",
    )

    # Q3E's loader used dlsym() without checking its result before calling it.
    # Make the dynamic API boundary fail closed and print a useful error rather
    # than dereferencing a null/invalid GetIDTechAPI pointer.
    patch_once(
        q3e_bridge,
        """	void (*GetIDTechAPI)(void *);

	GetIDTechAPI = dlsym(libdl, "GetIDTechAPI");
	Q3E_Interface_t d3interface;
	GetIDTechAPI(&d3interface);

	Q3E_PrintInterface(&d3interface);""",
        """	void (*GetIDTechAPI)(void *);
	const char *symbolError;

	dlerror();
	GetIDTechAPI = (void (*)(void *))dlsym(libdl, "GetIDTechAPI");
	symbolError = dlerror();
	if (symbolError || !GetIDTechAPI)
	{
		LOGE("OAGIN_BFG_GETIDTECHAPI_MISSING: %s",
				symbolError ? symbolError : "dlsym returned NULL");
		fprintf(stderr, "OAGIN_BFG_GETIDTECHAPI_MISSING: %s\\n",
				symbolError ? symbolError : "dlsym returned NULL");
		fflush(stderr);
		dlclose(libdl);
		libdl = NULL;
		return 2;
	}

	Q3E_Interface_t d3interface;
	memset(&d3interface, 0, sizeof(d3interface));
	LOGI("OAGIN_BFG_GETIDTECHAPI_BEGIN");
	fprintf(stdout, "OAGIN_BFG_GETIDTECHAPI_BEGIN\\n");
	fflush(stdout);
	GetIDTechAPI(&d3interface);
	LOGI("OAGIN_BFG_GETIDTECHAPI_COMPLETE");
	fprintf(stdout, "OAGIN_BFG_GETIDTECHAPI_COMPLETE\\n");
	fflush(stdout);

	if (!d3interface.main || !d3interface.setCallbacks
			|| !d3interface.setInitialContext || !d3interface.pause
			|| !d3interface.resume || !d3interface.exit
			|| !d3interface.setGLContext || !d3interface.requestThreadQuit
			|| !d3interface.keyEvent || !d3interface.analogEvent
			|| !d3interface.motionEvent)
	{
		LOGE("OAGIN_BFG_INTERFACE_INVALID: one or more required callbacks are NULL");
		fprintf(stderr, "OAGIN_BFG_INTERFACE_INVALID: required callback is NULL\\n");
		fflush(stderr);
		dlclose(libdl);
		libdl = NULL;
		return 3;
	}

	LOGI("OAGIN_BFG_OPTIONAL_MOUSE_EVENT=%s",
			d3interface.mouseEvent ? "available" : "not compiled");
	fprintf(stdout, "OAGIN_BFG_OPTIONAL_MOUSE_EVENT=%s\\n",
			d3interface.mouseEvent ? "available" : "not compiled");
	fflush(stdout);

	Q3E_PrintInterface(&d3interface);""",
        "checked GetIDTechAPI dynamic interface",
    )

    # Prepare the data path and create stdout/stderr before code that can abort
    # inside signal setup, dlopen, the engine interface callback or SDL startup.
    patch_once(
        q3e_bridge,
        """    char **argv;
    int argc;
	jboolean iscopy;

    Q3E_InitEnvKey();

	if(signalsHandler == SIGNAL_HANDLER_BT) // using backtrace
	{
		setup_backtrace();
	}

	const char *engineLibPath = (*env)->GetStringUTFChars(env, LibPath, &iscopy);""",
        """    char **argv;
    int argc;
	jboolean iscopy;
    char *game_type = NULL;
    const char *dir = (*env)->GetStringUTFChars(env, GameDir, &iscopy);
    if (!dir)
        return JNI_FALSE;
    game_data_dir = strdup(dir);
    (*env)->ReleaseStringUTFChars(env, GameDir, dir);
    if (!game_data_dir)
        return JNI_FALSE;

    if (gameSubDir)
    {
        const char *gameSubDirStr = (*env)->GetStringUTFChars(env, gameSubDir, &iscopy);
        if (!gameSubDirStr)
            return JNI_FALSE;
        game_type = strdup(gameSubDirStr);
        (*env)->ReleaseStringUTFChars(env, gameSubDir, gameSubDirStr);
        if (!game_type)
            return JNI_FALSE;
        const int Len = strlen(game_data_dir) + 1 + strlen(game_type);
        char *game_path = malloc(Len + 1);
        if (!game_path)
            return JNI_FALSE;
        snprintf(game_path, Len + 1, "%s/%s", game_data_dir, game_type);
        free(game_data_dir);
        game_data_dir = game_path;
    }

    if (redirectOutputToFile)
    {
        int redirectResult = Q3E_RedirectOutputAt(game_data_dir);
        LOGI("OAGIN_BFG_INIT_PHASE=EARLY_OUTPUT_REDIRECT result=%d directory=%s",
                redirectResult, game_data_dir);
        fprintf(stdout, "OAGIN_BFG_INIT_PHASE=EARLY_OUTPUT_REDIRECT result=%d directory=%s\\n",
                redirectResult, game_data_dir);
        fflush(stdout);
        if (redirectResult != 0)
            LOGE("OAGIN_BFG_EARLY_OUTPUT_REDIRECT_FAILED directory=%s", game_data_dir);
    }

    LOGI("OAGIN_BFG_INIT_PHASE=ENV_INIT_BEGIN");
    Q3E_InitEnvKey();
    LOGI("OAGIN_BFG_INIT_PHASE=ENV_INIT_COMPLETE");
    if (signalsHandler == SIGNAL_HANDLER_BT) // using backtrace
    {
        LOGI("OAGIN_BFG_INIT_PHASE=BACKTRACE_SETUP_BEGIN");
        fprintf(stdout, "OAGIN_BFG_INIT_PHASE=BACKTRACE_SETUP_BEGIN\\n");
        fflush(stdout);
        setup_backtrace();
        LOGI("OAGIN_BFG_INIT_PHASE=BACKTRACE_SETUP_COMPLETE");
        fprintf(stdout, "OAGIN_BFG_INIT_PHASE=BACKTRACE_SETUP_COMPLETE\\n");
        fflush(stdout);
    }

    const char *engineLibPath = (*env)->GetStringUTFChars(env, LibPath, &iscopy);
    if (!engineLibPath)
        return JNI_FALSE;
    LOGI("OAGIN_BFG_INIT_PHASE=ENGINE_LOADLIB_BEGIN");""",
        "early BFG native startup logging and data path",
    )

    patch_once(
        q3e_bridge,
        """	int res = loadLib(engineLibPath);
	if(res != 0)
	{
		(*env)->ReleaseStringUTFChars(env, LibPath, engineLibPath);
		return JNI_FALSE; // init fail
	}

    INIT_SDL();
	EXEC_SDL(Q3E_SDL_SetAudioDriver, sdlAudioDriver);

	const char *dir = (*env)->GetStringUTFChars(env, GameDir, &iscopy);
    game_data_dir = strdup(dir);
	(*env)->ReleaseStringUTFChars(env, GameDir, dir);

    char *game_type = NULL;
	if(gameSubDir)
	{
        const char *gameSubDirStr = (*env)->GetStringUTFChars(env, gameSubDir, &iscopy);
        game_type = strdup(gameSubDirStr);
        (*env)->ReleaseStringUTFChars(env, gameSubDir, gameSubDirStr);
		const int Len = strlen(game_data_dir) + 1 + strlen(game_type);
		char *game_path = malloc(Len + 1);
		sprintf(game_path, "%s/%s", game_data_dir, game_type);
		game_path[Len] = '\\0';
		free(game_data_dir);
		game_data_dir = game_path;
	}
	chdir(game_data_dir);

	if(redirectOutputToFile)
		Q3E_RedirectOutput();""",
        """	int res = loadLib(engineLibPath);
	if(res != 0)
	{
		LOGE("OAGIN_BFG_INIT_PHASE=ENGINE_LOADLIB_FAILED result=%d", res);
		(*env)->ReleaseStringUTFChars(env, LibPath, engineLibPath);
		return JNI_FALSE; // init fail
	}
	LOGI("OAGIN_BFG_INIT_PHASE=ENGINE_LOADLIB_COMPLETE");
	fprintf(stdout, "OAGIN_BFG_INIT_PHASE=ENGINE_LOADLIB_COMPLETE\\n");
	fflush(stdout);

    LOGI("OAGIN_BFG_INIT_PHASE=SDL_INIT_BEGIN");
    INIT_SDL();
    LOGI("OAGIN_BFG_INIT_PHASE=SDL_INIT_COMPLETE");
	EXEC_SDL(Q3E_SDL_SetAudioDriver, sdlAudioDriver);

	if (chdir(game_data_dir) != 0)
	{
		LOGE("OAGIN_BFG_CHDIR_FAILED directory=%s errno=%d", game_data_dir, errno);
		fprintf(stderr, "OAGIN_BFG_CHDIR_FAILED directory=%s errno=%d\\n", game_data_dir, errno);
		fflush(stderr);
		(*env)->ReleaseStringUTFChars(env, LibPath, engineLibPath);
		return JNI_FALSE;
	}
	LOGI("OAGIN_BFG_INIT_PHASE=GAME_DIRECTORY_READY");
	fprintf(stdout, "OAGIN_BFG_INIT_PHASE=GAME_DIRECTORY_READY\\n");
	fflush(stdout);""",
        "single early BFG data path and native startup phases",
    )

    # OpenAL Soft's pinned CMakeLists only creates the Android `openal`
    # interface target in its SHARED branch. OAgin builds it as STATIC, while
    # the upstream BFG link list still references `openal` (twice). Expose the
    # same interface target for the static implementation so CMake links the
    # actual OpenAL target instead of emitting a dangling -lopenal search flag.
    patch_once(
        openal_cmake,
        """if(LIBTYPE STREQUAL "STATIC")
    add_library(${IMPL_TARGET} STATIC ${COMMON_OBJS} ${OPENAL_OBJS} ${ALC_OBJS} ${CORE_OBJS})
    target_compile_definitions(${IMPL_TARGET} PUBLIC AL_LIBTYPE_STATIC)
    target_link_libraries(${IMPL_TARGET} PRIVATE ${LINKER_FLAGS} ${EXTRA_LIBS} ${MATH_LIB})
""",
        """if(LIBTYPE STREQUAL "STATIC")
    add_library(${IMPL_TARGET} STATIC ${COMMON_OBJS} ${OPENAL_OBJS} ${ALC_OBJS} ${CORE_OBJS})
    target_compile_definitions(${IMPL_TARGET} PUBLIC AL_LIBTYPE_STATIC)
    target_link_libraries(${IMPL_TARGET} PRIVATE ${LINKER_FLAGS} ${EXTRA_LIBS} ${MATH_LIB})

    if(ANDROID)
        # OAgin: keep the upstream Android link name when OpenAL Soft is static.
        add_library(openal INTERFACE)
        target_link_libraries(openal INTERFACE ${IMPL_TARGET})
    endif()
""",
        "Android OpenAL Soft static interface target",
    )

    # Oboe is consumed by the static OpenAL Soft target. Keep it static too so
    # the runtime has no generic liboboe.so that can collide with another engine.
    patch_once(
        oboe_cmake,
        "add_library(oboe SHARED ${oboe_sources})",
        "add_library(oboe STATIC ${oboe_sources}) # OAgin BFG: link Oboe into static OpenAL",
        "static Oboe library",
    )

    # The upstream Q3E loader links q3e_bt as a shared library by default.
    # Make it static so the BFG runtime has no additional generic .so dependency.
    backtrace_cmake = source / "Q3E/src/main/jni/common/bt/CMakeLists.txt"
    patch_once(
        backtrace_cmake,
        "add_library(q3e_bt SHARED",
        "add_library(q3e_bt STATIC",
        "static q3e backtrace helper",
    )

    # Relocate the Q3E JNI export namespace and the SDL Java bridge class paths.
    # The Android host is OAgin-owned; legacy upstream package symbols are not shipped.
    q3e_bridge = source / "Q3E/src/main/jni/q3e/q3e.c"
    q3e_sdl_bridge = source / "Q3E/src/main/jni/q3e/q3esdl2.c"
    legacy_jni = "Java_com_n0n3m4_q3e_Q3EJNI_"
    oagin_jni = "Java_com_oagin_doom3bfg_runtime_Q3EJNI_"
    bridge_text = q3e_bridge.read_text(encoding="utf-8")
    if legacy_jni in bridge_text:
        bridge_text = bridge_text.replace(legacy_jni, oagin_jni)
        q3e_bridge.write_text(bridge_text, encoding="utf-8")
    elif oagin_jni not in bridge_text:
        raise RuntimeError("Q3E JNI export namespace was not found in the pinned q3e.c source.")
    if legacy_jni in bridge_text:
        raise RuntimeError("Legacy Q3E JNI exports remain after namespace relocation.")

    sdl_text = q3e_sdl_bridge.read_text(encoding="utf-8")
    sdl_relocations = {
        "com/n0n3m4/q3e/sdl/SDLControllerManager": "com/oagin/doom3bfg/runtime/sdl/SDLControllerManager",
        "com/n0n3m4/q3e/sdl/Q3ESDL": "com/oagin/doom3bfg/runtime/sdl/Q3ESDL",
    }
    for old_name, new_name in sdl_relocations.items():
        if old_name in sdl_text:
            sdl_text = sdl_text.replace(old_name, new_name)
        elif new_name not in sdl_text:
            raise RuntimeError(f"SDL JNI class relocation anchor is missing: {old_name}")
    q3e_sdl_bridge.write_text(sdl_text, encoding="utf-8")

    # The pinned Q3E bridge calls Java InitSDL() with CallStaticObjectMethod,
    # even though its declared JNI signature is ()V. Use the matching void JNI
    # entry point; CheckJNI on Android can abort on this return-type mismatch.
    patch_once(
        q3e_sdl_bridge,
        """void Q3E_InitSDL(void)
{
    if(!libdl)
    {
        LOGW("Please load game library first");
        return;
    }

    if(sdl_api)
    {
        LOGW("Q3E SDL2 has initialized");
        return;
    }

    void *ptr = dlsym(libdl, "SDL_Android_GetAPI");
    if(!ptr)
    {
        LOGI("Game library not use SDL2");
        return;
    }

    LOGI("SDL2 API found!");

    sdl_api = (SDL_Android_GetAPI_f)ptr;
    SDL_Android_Callback_t callbacks;
#define CALLBACK_METHOD(ret, name, args) callbacks.name = name;
#include "../deplibs/SDL2/src/core/android/SDL_android_callback.h"
            
    SDL_Android_Interface_t interfaces;

    sdl_api(&callbacks, &interfaces);

#define INTERFACE_METHOD(ret, name, args) name = interfaces.name;
#include "../deplibs/SDL2/src/core/android/SDL_android_interface.h"

    CALL_SDL(nativeSetupJNI);
    CALL_SDL(audio_nativeSetupJNI);
    CALL_SDL(controller_nativeSetupJNI);

    GET_JNI(env)
    jclass Q3ESDL = (*env)->FindClass(env, "com/oagin/doom3bfg/runtime/sdl/Q3ESDL");
    jmethodID InitSDL = (*env)->GetStaticMethodID(env, Q3ESDL, "InitSDL", "()V");
    (*env)->CallStaticObjectMethod(env, Q3ESDL, InitSDL);

    atexit(Q3E_ShutdownSDL);

    void *SDL_SetHint = dlsym(libdl, "SDL_SetHint");
    SDL_SetHint_f = (SDL_bool (*)(const char *name, const char *value))SDL_SetHint;

    //Q3E_SDL_SetHint(SDL_HINT_EGL_Q3E_SPECIAL_CONFIG, "1");

    USING_SDL = 1;
    LOGI("Game library SDL2 initialized!");
}""",
        """int Q3E_InitSDL(void)
{
    if(!libdl)
    {
        LOGW("Please load game library first");
        return 0;
    }

    if(sdl_api)
    {
        LOGW("Q3E SDL2 has initialized");
        return USING_SDL ? 0 : -1;
    }

    LOGI("OAGIN_BFG_SDL_PHASE=API_LOOKUP_BEGIN");
    void *ptr = dlsym(libdl, "SDL_Android_GetAPI");
    if(!ptr)
    {
        LOGI("Game library not use SDL2");
        LOGI("OAGIN_BFG_SDL_PHASE=SDL2_NOT_PRESENT");
        return 0;
    }

    LOGI("SDL2 API found!");
    LOGI("OAGIN_BFG_SDL_PHASE=API_EXPORT_RESOLVED");

    sdl_api = (SDL_Android_GetAPI_f)ptr;
    SDL_Android_Callback_t callbacks;
#define CALLBACK_METHOD(ret, name, args) callbacks.name = name;
#include "../deplibs/SDL2/src/core/android/SDL_android_callback.h"

    SDL_Android_Interface_t interfaces;
    sdl_api(&callbacks, &interfaces);
    LOGI("OAGIN_BFG_SDL_PHASE=INTERFACE_TABLE_READY");

#define INTERFACE_METHOD(ret, name, args) name = interfaces.name;
#include "../deplibs/SDL2/src/core/android/SDL_android_interface.h"

    if (!nativeSetupJNI || !audio_nativeSetupJNI || !controller_nativeSetupJNI)
    {
        LOGE("OAGIN_BFG_SDL_INTERFACE_INVALID: required JNI setup callback is missing");
        return -1;
    }

    CALL_SDL(nativeSetupJNI);
    LOGI("OAGIN_BFG_SDL_PHASE=CORE_JNI_READY");
    CALL_SDL(audio_nativeSetupJNI);
    LOGI("OAGIN_BFG_SDL_PHASE=AUDIO_JNI_READY");
    CALL_SDL(controller_nativeSetupJNI);
    LOGI("OAGIN_BFG_SDL_PHASE=CONTROLLER_JNI_READY");

    GET_JNI(env)
    if (!env)
    {
        LOGE("OAGIN_BFG_SDL_JNI_ENV_MISSING");
        return -1;
    }

    LOGI("OAGIN_BFG_SDL_PHASE=JAVA_CLASS_LOOKUP_BEGIN");
    jclass Q3ESDL = (*env)->FindClass(env, "com/oagin/doom3bfg/runtime/sdl/Q3ESDL");
    if (!Q3ESDL || (*env)->ExceptionCheck(env))
    {
        LOGE("OAGIN_BFG_SDL_JAVA_CLASS_LOOKUP_FAILED");
        if ((*env)->ExceptionCheck(env))
        {
            (*env)->ExceptionDescribe(env);
            (*env)->ExceptionClear(env);
        }
        return -1;
    }

    jmethodID InitSDL = (*env)->GetStaticMethodID(env, Q3ESDL, "InitSDL", "()V");
    if (!InitSDL || (*env)->ExceptionCheck(env))
    {
        LOGE("OAGIN_BFG_SDL_JAVA_METHOD_LOOKUP_FAILED: Q3ESDL.InitSDL()V");
        if ((*env)->ExceptionCheck(env))
        {
            (*env)->ExceptionDescribe(env);
            (*env)->ExceptionClear(env);
        }
        (*env)->DeleteLocalRef(env, Q3ESDL);
        return -1;
    }

    LOGI("OAGIN_BFG_SDL_PHASE=JAVA_VOID_CALL_BEGIN");
    (*env)->CallStaticVoidMethod(env, Q3ESDL, InitSDL);
    if ((*env)->ExceptionCheck(env))
    {
        LOGE("OAGIN_BFG_SDL_JAVA_INIT_EXCEPTION");
        (*env)->ExceptionDescribe(env);
        (*env)->ExceptionClear(env);
        (*env)->DeleteLocalRef(env, Q3ESDL);
        return -1;
    }
    (*env)->DeleteLocalRef(env, Q3ESDL);
    LOGI("OAGIN_BFG_SDL_PHASE=JAVA_VOID_CALL_COMPLETE");

    atexit(Q3E_ShutdownSDL);

    void *SDL_SetHint = dlsym(libdl, "SDL_SetHint");
    SDL_SetHint_f = (SDL_bool (*)(const char *name, const char *value))SDL_SetHint;

    USING_SDL = 1;
    LOGI("OAGIN_BFG_SDL_PHASE=SDL2_INITIALIZED");
    LOGI("Game library SDL2 initialized!");
    return 0;
}""",
        "checked SDL2 initialization and matching JNI void-call contract",
    )

    q3e_sdl_header = source / "Q3E/src/main/jni/q3e/q3esdl2.h"
    patch_once(
        q3e_sdl_header,
        "void Q3E_InitSDL(void);",
        "int Q3E_InitSDL(void);",
        "SDL init status declaration",
    )
    patch_once(
        q3e_bridge,
        "#define INIT_SDL()\n",
        "#define INIT_SDL() 0\n",
        "non-SDL init status fallback",
    )
    patch_once(
        q3e_bridge,
        """    LOGI("OAGIN_BFG_INIT_PHASE=SDL_INIT_BEGIN");
    INIT_SDL();
    LOGI("OAGIN_BFG_INIT_PHASE=SDL_INIT_COMPLETE");""",
        """    LOGI("OAGIN_BFG_INIT_PHASE=SDL_INIT_BEGIN");
    int sdlInitResult = INIT_SDL();
    if (sdlInitResult != 0)
    {
        LOGE("OAGIN_BFG_INIT_PHASE=SDL_INIT_FAILED result=%d", sdlInitResult);
        (*env)->ReleaseStringUTFChars(env, LibPath, engineLibPath);
        return JNI_FALSE;
    }
    LOGI("OAGIN_BFG_INIT_PHASE=SDL_INIT_COMPLETE");""",
        "fail-closed SDL initialization result",
    )

    license_names = ("LICENSE.md", "LICENSE_EXCEPTIONS.md", "README.md")
    license_assets = [f"doom3bfg/licenses/{name}" for name in license_names]
    license_root = ROOT / "doom3bfg-runtime/src/main/assets"
    missing_licenses = [name for name in license_names if not (license_root / "doom3bfg/licenses" / name).is_file()]
    if missing_licenses:
        raise RuntimeError("Pinned BFG license notices were not copied into Android assets: " + ", ".join(missing_licenses))
    license_hashes = {
        relative: hashlib.sha256((license_root / relative).read_bytes()).hexdigest()
        for relative in license_assets
    }

    # The pinned upstream checkout commits current HLSL sources alongside a
    # stale RenderProgs_embedded.h. Runtime shader lookup uses the embedded
    # resource array, so regenerate it before CMake/Ninja compiles the renderer.
    # This is the deterministic Python equivalent of upstream "premake4 embed".
    embedded_generator = ROOT / "scripts/embed_doom3bfg_renderprogs.py"
    subprocess.run(
        [sys.executable, str(embedded_generator), "--source", str(source)],
        check=True,
    )
    embedded_header = (
        source / "Q3E/src/main/jni/doom3bfg/neo/renderer/RenderProgs_embedded.h"
    )
    embedded_header_hash = hashlib.sha256(embedded_header.read_bytes()).hexdigest()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest.update(
        {
            "upstreamCommit": commit,
            "engineAssets": license_assets,
            "engineAssetSha256": license_hashes,
            "sourceImportCompleted": True,
            "sourceCmakePrepared": True,
            "embeddedRenderProgsGenerated": True,
            "embeddedRenderProgsGenerator": "scripts/embed_doom3bfg_renderprogs.py",
            "embeddedRenderProgsSha256": embedded_header_hash,
            "sourceShaderPatches": [
                "Regenerate neo/renderer/RenderProgs_embedded.h from base/renderprogs/_manifest.lua before native compilation; the pinned upstream embedded header lagged its HLSL sources and emitted invalid GLES float/int arithmetic.",
            ],
            "q3eJniNamespaceRelocated": True,
            "q3eJniPackage": "com.oagin.doom3bfg.runtime",
            "sdlJavaPackage": "com.oagin.doom3bfg.runtime.sdl",
            "sourceJniPatches": [
                "SDL2 JNI_OnLoad returns JNI_VERSION_1_6; the upstream return 0 is rejected by Android System.load",
                "Q3E stdout/stderr redirect to the private BFG base directory before Q3E_InitEnvKey, backtrace setup, dlopen and SDL initialization",
                "Check dlsym(GetIDTechAPI) and all required Q3E engine callbacks before invoking the engine API",
                "Treat Q3E mouseEvent as optional because the pinned BFG Android interface explicitly sets it to NULL and the Q3E JNI mouse-event entry points guard use; log availability without rejecting the interface",
                "Record native init phases in stdout/stderr and Android logcat so SIGABRT before Q3E output redirection can be localized",
                "Call Q3ESDL.InitSDL() with CallStaticVoidMethod for its ()V signature; check Java class/method/exception state and fail native initialization cleanly",
                "Record SDL API-table, native JNI setup and Java SDL initialization boundaries; propagate SDL initialization failure to Q3EJNI.init",
            ],
            "sourceCmakePatches": [
                "SDL2 static/PIC and explicitly linked from BFG neo/CMakeLists.txt to SDL2-static",
                "Force-retain SDL_Android_GetAPI from SDL2-static for Q3E dynamic lookup",
                "Android OpenGL ES only; Vulkan subdirectory disabled",
                "OpenAL Soft static; Android openal interface target forwards to its static OpenAL target",
                "Oboe static",
                "Q3E backtrace helper static",
                "Relocate Q3EJNI native exports into the OAgin-owned Java namespace",
                "Relocate SDLControllerManager and Q3ESDL JNI class lookup paths",
            ],
            "nativeBuildCompleted": False,
            "nativeBuildNdkVersion": "",
            "nativeBuildAbi": "",
            "native16kAligned": False,
            "nativeSonameInventoryVerified": False,
            "nativeLibrariesPackaged": [],
            "nativeLibrarySha256": {},
            "androidLaunchHostIntegrated": False,
            "androidDeviceSmokeTested": False,
        }
    )
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("PASS: pinned DOOM 3 BFG sources received the OAgin Android-only CMake preparation.")
    print("NOTE: source preparation is not a native build and does not make the game launchable.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Pinned idTech4A++ checkout")
    args = parser.parse_args()
    prepare(args.source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
