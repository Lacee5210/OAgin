#!/usr/bin/env python3
"""Verify the pinned BFG source and OAgin-specific CMake patches without building."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

EXPECTED_COMMIT = "413a7b318078286ce5c4f2c4c1923491586999c1"
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / ".cache/doom3bfg-upstream")
    args = parser.parse_args()
    source = args.source.resolve()
    if not (source / ".git").exists():
        raise SystemExit(f"ERROR: pinned source checkout is missing: {source}")
    commit = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if commit != EXPECTED_COMMIT:
        raise SystemExit(f"ERROR: expected source commit {EXPECTED_COMMIT}, found {commit}")

    root = (source / "Q3E/src/main/jni/CMakeLists.txt").read_text(encoding="utf-8")
    bfg = (source / "Q3E/src/main/jni/doom3bfg/CMakeLists.txt").read_text(encoding="utf-8")
    sdl = (source / "Q3E/src/main/jni/deplibs/SDL2/CMakeLists.txt").read_text(encoding="utf-8")
    openal_source = (source / "doom3/neo/externlibs/openal-soft/CMakeLists.txt").read_text(encoding="utf-8")
    oboe = (source / "Q3E/src/main/jni/deplibs/oboe/CMakeLists.txt").read_text(encoding="utf-8")
    backtrace = (source / "Q3E/src/main/jni/common/bt/CMakeLists.txt").read_text(encoding="utf-8")
    engine = (source / "Q3E/src/main/jni/doom3bfg/neo/CMakeLists.txt").read_text(encoding="utf-8")
    sdl_android = (source / "Q3E/src/main/jni/deplibs/SDL2/src/core/android/SDL_android.c").read_text(encoding="utf-8")
    q3e_sdl = (source / "Q3E/src/main/jni/q3e/q3esdl2.c").read_text(encoding="utf-8")
    q3e_sdl_header = (source / "Q3E/src/main/jni/q3e/q3esdl2.h").read_text(encoding="utf-8")
    q3e_jni = (source / "Q3E/src/main/jni/q3e/q3e.c").read_text(encoding="utf-8")
    bfg_android_api = (source / "doom3/neo/sys/android/sys_android.cpp").read_text(encoding="utf-8")
    q3e_event_queue = (source / "Q3E/src/main/jni/q3e/q3eeventqueue.cpp").read_text(encoding="utf-8")
    q3e_misc_c = (source / "Q3E/src/main/jni/q3e/q3emisc.c").read_text(encoding="utf-8")
    q3e_misc_h = (source / "Q3E/src/main/jni/q3e/q3emisc.h").read_text(encoding="utf-8")
    for marker in ('set(SDL_SHARED OFF CACHE BOOL "OAgin BFG uses static SDL2" FORCE)',
                   'set(SDL_STATIC ON CACHE BOOL "OAgin BFG uses static SDL2" FORCE)',
                   'set(SDL_STATIC_PIC ON CACHE BOOL "OAgin BFG static SDL2 must be PIC" FORCE)'):
        if marker not in root:
            raise SystemExit(f"ERROR: missing source preparation marker: {marker}")
    if 'if(NOT ANDROID)' not in bfg or 'add_subdirectory (neo "vkdoom3bfg")' not in bfg:
        raise SystemExit("ERROR: Android Vulkan target has not been fenced off.")
    if 'set(SDLx_LIBRARY SDL2-static)' not in engine or "if(ANDROID)" not in engine:
        raise SystemExit("ERROR: BFG Android target is not linked to the Q3E SDL2 static target in neo/CMakeLists.txt.")
    if "add_library(SDL2-static STATIC ${SOURCE_FILES})" not in sdl:
        raise SystemExit("ERROR: pinned SDL2 source does not define the SDL2-static target.")
    if '__attribute__((visibility("default"))) void SDL_Android_GetAPI(' not in sdl_android:
        raise SystemExit("ERROR: pinned SDL2 Android source no longer exports SDL_Android_GetAPI.")

    jni_onload_match = re.search(
        r"JNIEXPORT\s+int\s+JNICALL\s+JNI_OnLoad\s*\([^)]*\)\s*\{(?P<body>.*?)\}",
        sdl_android,
        re.DOTALL,
    )
    if (
        jni_onload_match is None
        or "return JNI_VERSION_1_6;" not in jni_onload_match.group("body")
        or "return 0;" in jni_onload_match.group("body")
    ):
        raise SystemExit(
            "ERROR: SDL JNI_OnLoad must return JNI_VERSION_1_6; return 0 makes Android reject libRBDoom3BFG.so."
        )
    if 'dlsym(libdl, "SDL_Android_GetAPI")' not in q3e_sdl:
        raise SystemExit("ERROR: pinned Q3E loader no longer resolves SDL_Android_GetAPI dynamically.")
    if 'LINK_FLAGS " -Wl,-u,SDL_Android_GetAPI"' not in engine:
        raise SystemExit("ERROR: BFG link does not force-retain SDL_Android_GetAPI from SDL2-static.")
    static_openal = openal_source.split('if(LIBTYPE STREQUAL "STATIC")', 1)[1].split('\nelse()\n    set(RC_CONFIG', 1)[0]
    if "add_library(openal INTERFACE)" not in static_openal or "target_link_libraries(openal INTERFACE ${IMPL_TARGET})" not in static_openal:
        raise SystemExit("ERROR: Android OpenAL Soft static branch does not expose the openal interface target required by BFG.")
    if 'set(OPENAL_LIBRARY "openal")' not in engine or 'set(RBDoom3BFG_sys_libs openal android z log)' not in engine:
        raise SystemExit("ERROR: BFG Android OpenAL consumers changed; re-review the static target bridge.")
    if "add_library(oboe STATIC ${oboe_sources})" not in oboe:
        raise SystemExit("ERROR: Oboe is not configured as a static dependency.")
    if "add_library(q3e_bt STATIC" not in backtrace:
        raise SystemExit("ERROR: Q3E backtrace helper is not configured as a static dependency.")
    if 'add_library(RBDoom3BFG${RBDOOM3BFG_BACKEND} SHARED ${RBDOOM3_SOURCES})' not in engine:
        raise SystemExit("ERROR: upstream Android shared engine target is missing.")

    if "int Q3E_RedirectOutputAt(const char *directory);" not in q3e_misc_h:
        raise SystemExit("ERROR: Q3E has no absolute-path stdout/stderr redirect declaration.")
    if "int Q3E_RedirectOutputAt(const char *directory)" not in q3e_misc_c:
        raise SystemExit("ERROR: Q3E has no absolute-path stdout/stderr redirect implementation.")
    if 'freopen(stdoutPath, "w", stdout)' not in q3e_misc_c or 'freopen(stderrPath, "w", stderr)' not in q3e_misc_c:
        raise SystemExit("ERROR: early BFG output redirection does not open both native streams.")

    init_body = q3e_jni.split(
        "JNIEXPORT jboolean JNICALL Java_com_oagin_doom3bfg_runtime_Q3EJNI_init", 1
    )[1]
    early_redirect = init_body.find("Q3E_RedirectOutputAt(game_data_dir)")
    env_init = init_body.find("Q3E_InitEnvKey()")
    backtrace_init = init_body.find("setup_backtrace()")
    load_library = init_body.find("int res = loadLib(engineLibPath)")
    if min(early_redirect, env_init, backtrace_init, load_library) < 0:
        raise SystemExit("ERROR: Q3E native startup phases are missing an early-output diagnostic boundary.")
    if not (early_redirect < env_init < backtrace_init < load_library):
        raise SystemExit("ERROR: native output must be redirected before Q3E env, backtrace and dlopen setup.")
    if "OAGIN_BFG_INIT_PHASE=EARLY_OUTPUT_REDIRECT" not in init_body:
        raise SystemExit("ERROR: Q3E does not emit its earliest native initialization phase marker.")
    if 'Q3E_RedirectOutput();' in init_body:
        raise SystemExit("ERROR: Q3E still redirects output only after dlopen/SDL initialization.")

    # The pinned JNI bridge must call Java InitSDL() using its exact ()V return type.
    if "int Q3E_InitSDL(void)" not in q3e_sdl:
        raise SystemExit("ERROR: Q3E SDL initializer does not return a checked status.")
    if "int Q3E_InitSDL(void);" not in q3e_sdl_header:
        raise SystemExit("ERROR: Q3E SDL header does not declare the checked initializer status.")
    if "(*env)->CallStaticVoidMethod(env, Q3ESDL, InitSDL);" not in q3e_sdl:
        raise SystemExit("ERROR: Q3E SDL Java InitSDL() must use CallStaticVoidMethod for its ()V signature.")
    if "CallStaticObjectMethod(env, Q3ESDL, InitSDL)" in q3e_sdl:
        raise SystemExit("ERROR: Q3E SDL Java InitSDL() still uses an object-return JNI call.")
    for marker in (
        "OAGIN_BFG_SDL_PHASE=API_EXPORT_RESOLVED",
        "OAGIN_BFG_SDL_PHASE=INTERFACE_TABLE_READY",
        "OAGIN_BFG_SDL_PHASE=CORE_JNI_READY",
        "OAGIN_BFG_SDL_PHASE=AUDIO_JNI_READY",
        "OAGIN_BFG_SDL_PHASE=CONTROLLER_JNI_READY",
        "OAGIN_BFG_SDL_PHASE=JAVA_CLASS_LOOKUP_BEGIN",
        "OAGIN_BFG_SDL_PHASE=JAVA_VOID_CALL_BEGIN",
        "OAGIN_BFG_SDL_PHASE=JAVA_VOID_CALL_COMPLETE",
        "OAGIN_BFG_SDL_PHASE=SDL2_INITIALIZED",
    ):
        if marker not in q3e_sdl:
            raise SystemExit(f"ERROR: missing native SDL startup diagnostic marker: {marker}")
    if "(*env)->ExceptionCheck(env)" not in q3e_sdl:
        raise SystemExit("ERROR: Q3E SDL bridge does not validate pending JNI exceptions.")
    if "int sdlInitResult = INIT_SDL();" not in q3e_jni or "if (sdlInitResult != 0)" not in q3e_jni:
        raise SystemExit("ERROR: Q3E JNI init does not fail closed when SDL initialization fails.")
    if "#define INIT_SDL() 0" not in q3e_jni:
        raise SystemExit("ERROR: non-SDL fallback does not provide a zero initialization status.")

    if "ptr->mouseEvent = NULL;" not in bfg_android_api:
        raise SystemExit("ERROR: pinned BFG Android interface no longer declares mouseEvent optional.")
    if "if(onMouseEvent)\n    onMouseEvent(x, y, relativeMode);" not in q3e_jni:
        raise SystemExit("ERROR: Q3E direct mouse-event JNI entry point is not guarded against a NULL callback.")
    if "if(onMouseEvent)\n    Q3E_PushMouseEvent(x, y, relativeMode);" not in q3e_jni:
        raise SystemExit("ERROR: Q3E queued mouse-event JNI entry point is not guarded against a NULL callback.")
    if "sendMouse(mouseEvent.x, mouseEvent.y, mouseEvent.relativeMode);" not in q3e_event_queue:
        raise SystemExit("ERROR: pinned Q3E event manager mouse callback path changed; re-review NULL safety.")

    load_body = q3e_jni.split("static int loadLib", 1)[1].split("void initAudio", 1)[0]
    for marker in (
        "symbolError = dlerror();",
        "if (symbolError || !GetIDTechAPI)",
        "OAGIN_BFG_GETIDTECHAPI_BEGIN",
        "OAGIN_BFG_GETIDTECHAPI_COMPLETE",
        "OAGIN_BFG_INTERFACE_INVALID",
        "OAGIN_BFG_OPTIONAL_MOUSE_EVENT",
        "!d3interface.main",
        "!d3interface.setCallbacks",
        "!d3interface.setInitialContext",
        "!d3interface.pause",
        "!d3interface.resume",
        "!d3interface.exit",
        "!d3interface.setGLContext",
        "!d3interface.requestThreadQuit",
        "!d3interface.keyEvent",
        "!d3interface.analogEvent",
        "!d3interface.motionEvent",
    ):
        if marker not in load_body:
            raise SystemExit(f"ERROR: Q3E dynamic engine interface guard is missing: {marker}")

    if "!d3interface.mouseEvent" in load_body:
        raise SystemExit("ERROR: optional Q3E mouseEvent must not be part of the required callback guard.")

    if "Java_com_oagin_doom3bfg_runtime_Q3EJNI_init" not in q3e_jni:
        raise SystemExit("ERROR: Q3E JNI init export has not been relocated to the OAgin namespace.")
    if "Java_com_n0n3m4_q3e_Q3EJNI_" in q3e_jni:
        raise SystemExit("ERROR: stale upstream Q3E JNI exports remain.")
    if "com/oagin/doom3bfg/runtime/sdl/SDLControllerManager" not in q3e_sdl:
        raise SystemExit("ERROR: SDL controller manager lookup path was not relocated.")
    if "com/oagin/doom3bfg/runtime/sdl/Q3ESDL" not in q3e_sdl:
        raise SystemExit("ERROR: Q3ESDL lookup path was not relocated.")
    if "com/n0n3m4/q3e/sdl/" in q3e_sdl:
        raise SystemExit("ERROR: stale upstream SDL Java package lookup remains.")

    # Verify the exact resource that the Android renderer loads at runtime.
    # The loose HLSL source was already corrected upstream, but the committed
    # embedded header was stale and caused the GLES float/int shader failure.
    shader_relative = "builtin/lighting/ambient_lightgrid_IBL.ps.hlsl"
    shader_source = (
        source / "Q3E/src/main/jni/doom3bfg/base/renderprogs" / shader_relative
    ).read_text(encoding="utf-8")
    embedded_header_path = (
        source / "Q3E/src/main/jni/doom3bfg/neo/renderer/RenderProgs_embedded.h"
    )
    embedded_header = embedded_header_path.read_text(encoding="utf-8")
    required_shader_lines = (
        "float invXZ = ( 1.0 / ( float(lightGridBounds[0] * lightGridBounds[2]) ) );",
        "float invY = ( 1.0 / float(lightGridBounds[1]) );",
        "v = max( 0.0, lightOrigin[i] * ( 1.0 / float(lightGridSize[i]) ) );",
    )
    for line in required_shader_lines:
        if line not in shader_source:
            raise SystemExit(f"ERROR: pinned light-grid HLSL is missing required GLES conversion: {line}")
        if line + '\\n"' not in embedded_header:
            raise SystemExit(f"ERROR: embedded GLES shader is stale or missing conversion: {line}")
    stale_shader_lines = (
        "float invXZ = ( 1.0 / ( lightGridBounds[0] * lightGridBounds[2] ) );",
        "float invY = ( 1.0 / lightGridBounds[1] );",
        "v = max( 0, lightOrigin[i] * ( 1.0 / lightGridSize[i] ) );",
        "v = max ( 0 , lightOrigin [ i ] * ( 1.0 / lightGridSize [ i ] ) ) ;",
    )
    if any(line in embedded_header for line in stale_shader_lines):
        raise SystemExit("ERROR: stale float/int expressions remain in embedded ambient_lightgrid_IBL HLSL.")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("upstreamCommit") != EXPECTED_COMMIT:
        raise SystemExit("ERROR: runtime manifest source commit does not match the reviewed pin.")
    if manifest.get("q3eJniNamespaceRelocated") is not True or manifest.get("q3eJniPackage") != "com.oagin.doom3bfg.runtime":
        raise SystemExit("ERROR: the runtime manifest does not attest the relocated OAgin JNI namespace.")
    if manifest.get("sourceImportCompleted") is not True or manifest.get("sourceCmakePrepared") is not True:
        raise SystemExit("ERROR: runtime manifest does not attest successful source preparation.")
    if manifest.get("embeddedRenderProgsGenerated") is not True:
        raise SystemExit("ERROR: runtime manifest does not attest regenerated embedded BFG render-progs.")
    if manifest.get("embeddedRenderProgsGenerator") != "scripts/embed_doom3bfg_renderprogs.py":
        raise SystemExit("ERROR: runtime manifest does not identify the embedded render-prog generator.")
    embedded_hash = hashlib.sha256(embedded_header_path.read_bytes()).hexdigest()
    if manifest.get("embeddedRenderProgsSha256") != embedded_hash:
        raise SystemExit("ERROR: embedded BFG render-prog header SHA-256 does not match the runtime manifest.")
    source_patches = set(manifest.get("sourceJniPatches", []))
    required_source_patches = {
        "Q3E stdout/stderr redirect to the private BFG base directory before Q3E_InitEnvKey, backtrace setup, dlopen and SDL initialization",
        "Check dlsym(GetIDTechAPI) and all required Q3E engine callbacks before invoking the engine API",
        "Record native init phases in stdout/stderr and Android logcat so SIGABRT before Q3E output redirection can be localized",
        "Call Q3ESDL.InitSDL() with CallStaticVoidMethod for its ()V signature; check Java class/method/exception state and fail native initialization cleanly",
        "Record SDL API-table, native JNI setup and Java SDL initialization boundaries; propagate SDL initialization failure to Q3EJNI.init",
        "Treat Q3E mouseEvent as optional because the pinned BFG Android interface explicitly sets it to NULL and the Q3E JNI mouse-event entry points guard use; log availability without rejecting the interface",
    }
    if not required_source_patches.issubset(source_patches):
        raise SystemExit("ERROR: BFG native startup diagnostics/loader guards are not attested in the source manifest.")
    expected_notices = {
        "doom3bfg/licenses/LICENSE.md",
        "doom3bfg/licenses/LICENSE_EXCEPTIONS.md",
        "doom3bfg/licenses/README.md",
    }
    if set(manifest.get("engineAssets", [])) != expected_notices:
        raise SystemExit("ERROR: BFG license asset inventory is incomplete.")
    if set(manifest.get("engineAssetSha256", {})) != expected_notices:
        raise SystemExit("ERROR: BFG license asset SHA-256 inventory is incomplete.")
    for asset in expected_notices:
        path = ROOT / "doom3bfg-runtime/src/main/assets" / asset
        if not path.is_file():
            raise SystemExit(f"ERROR: required BFG license asset is missing: {asset}")
    if manifest.get("nativeBuildCompleted") is not False:
        raise SystemExit("ERROR: native build status must remain false before the isolated build.")

    print(f"PASS: DOOM 3 BFG source preparation verified at {commit}.")
    print("PASS: SDL2-static is linked and the dlsym-required SDL_Android_GetAPI export is force-retained.")
    print("PASS: static OpenAL/Oboe/Q3E-backtrace dependencies and Android GLES-only selection are present.")
    print("PASS: Q3E JNI exports use the OAgin-owned package namespace.")
    print("PASS: SDL JNI_OnLoad returns the Android-supported JNI_VERSION_1_6.")
    print("PASS: BFG stdout/stderr are redirected before backtrace setup and engine dlopen.")
    print("PASS: Q3E checks GetIDTechAPI and all mandatory engine callbacks before use.")
    print("PASS: Q3E calls the void-return SDL Java initializer with CallStaticVoidMethod and validates JNI exceptions.")
    print("PASS: SDL initialization reports phase markers and propagates controlled failure to Q3EJNI.init.")
    print("PASS: the pinned Android mouseEvent callback is optional and its absence does not reject the interface.")
    print("PASS: BFG runtime manifest attests the early native diagnostic and loader guards.")
    print("PASS: embedded render-progs match the pinned GLES-safe HLSL and manifest checksum.")
    print("PASS: no native build success is asserted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
