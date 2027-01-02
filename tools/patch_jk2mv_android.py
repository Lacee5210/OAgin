#!/usr/bin/env python3
"""Idempotent Android patcher for pinned JK2MV + MVSDK sources."""
from __future__ import annotations
import argparse
import re
from pathlib import Path

def unmask(s):
    return s.replace("@{", "$" + "{")

def read(p):
    if not p.is_file(): raise RuntimeError(f"missing JK2MV source: {p}")
    return p.read_text(encoding="utf-8")

def write(p, s):
    p.write_text(s, encoding="utf-8", newline="\n")

def once(p, old, new, marker):
    s, old, new = read(p), unmask(old), unmask(new)
    if marker in s: return
    if marker not in new:
        raise RuntimeError(f"replacement missing idempotency marker ({marker}): {p}")
    if old not in s: raise RuntimeError(f"anchor missing ({marker}): {p}")
    write(p, s.replace(old, new, 1))

def inject(p, anchor, addition, marker):
    s, anchor, addition = read(p), unmask(anchor), unmask(addition)
    if marker in s: return
    if marker not in addition:
        raise RuntimeError(f"injected block missing idempotency marker ({marker}): {p}")
    if anchor not in s: raise RuntimeError(f"anchor missing ({marker}): {p}")
    write(p, s.replace(anchor, anchor + addition, 1))

def defer_android_module_load_failures(body: str) -> str:
    """Keep desktop fail-fast, but let both Android module paths reach dlopen fallback."""
    marker = "OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED"
    failure = re.compile(
        r'(?m)^([ \t]*)Com_DPrintf\(" failed: %s\\n", dlerror\(\)\);\n([ \t]*)return NULL;[ \t]*    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    root = parser.parse_args().source.resolve()
    cm = root / "CMakeLists.txt"
    src = root / "src/CMakeLists.txt"
    sdk = root / "src/mvsdk/CMakeLists.txt"
    sysmain = root / "src/sys/sys_main.cpp"
    sysunix = root / "src/sys/sys_unix.cpp"
    window = root / "src/sdl/sdl_window.cpp"
    renderer = root / "src/renderer/tr_init.cpp"
    shader_init = root / "src/renderer/tr_shader.cpp"
    sound = root / "src/client/snd_local.h"
    snd_dma = root / "src/client/snd_dma.cpp"
    mp3_towave = root / "libs/mp3/towave.c"
    minizip = root / "libs/minizip/CMakeLists.txt"
    mongoose = root / "libs/mongoose/CMakeLists.txt"
    jpeg = root / "libs/jpeg-9a/CMakeLists.txt"
    png = root / "libs/libpng/CMakeLists.txt"
    zlib = root / "libs/zlib/CMakeLists.txt"
    required = [
        cm, src, sdk, sysmain, sysunix, window, renderer, shader_init, sound, snd_dma, mp3_towave, minizip, mongoose, jpeg, png, zlib,
        root / "assets/CMakeLists.txt",
        root / "src/mvsdk/code/game/CMakeLists.txt",
        root / "src/mvsdk/code/cgame/CMakeLists.txt",
        root / "src/mvsdk/code/ui/CMakeLists.txt",
    ]
    missing = [str(x) for x in required if not x.is_file()]
    if missing: raise SystemExit("ERROR: incomplete JK2MV/MVSDK source: " + ", ".join(missing))

    # CMake can nest JK2MV below OpenJK; rebase the upstream source root.
    s = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_ROOT" not in s:
        s = s.replace(unmask("@{CMAKE_SOURCE_DIR}"), unmask("@{CMAKE_CURRENT_SOURCE_DIR}"))
        anchor = unmask("project(@{ProjectName})\n")
        if anchor not in s: raise RuntimeError("JK2MV project() anchor missing")
        block = unmask("""
# OAGIN_ANDROID_NATIVE_PORT_ROOT
if(ANDROID)
  set(CMAKE_POSITION_INDEPENDENT_CODE ON)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_SHARED_LINKER_FLAGS "@{CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
  set(CMAKE_MODULE_LINKER_FLAGS "@{CMAKE_MODULE_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
  set(BuildPortableVersion ON CACHE BOOL "" FORCE)
  set(BuildMVMP ON CACHE BOOL "" FORCE)
  set(BuildMVDED OFF CACHE BOOL "" FORCE)
  set(BuildMVSDK ON CACHE BOOL "" FORCE)
endif()
""")
        project_prefix = "if(ANDROID)\n  set(ProjectName \"JK2MV\")\nendif()\n"
        write(cm, s.replace(anchor, project_prefix + anchor + block, 1))

    # Re-apply output directories after JK2MV's upstream out/<config> defaults.
    cm_text = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT" not in cm_text:
        output_anchor = "# Compiler defines / settings\n"
        if output_anchor not in cm_text:
            raise RuntimeError("JK2MV output-directory anchor missing")
        output_block = unmask("""if(ANDROID)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-runtime")
  set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-archives")
endif()
# OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT
""")
        write(cm, cm_text.replace(output_anchor, output_block + output_anchor, 1))

    for p in (src, root / "assets/CMakeLists.txt"):
        s = read(p)
        if "OAGIN_ANDROID_NATIVE_PORT_PROJECT_ROOT" not in s:
            s = s.replace(unmask("@{CMAKE_SOURCE_DIR}"), unmask("@{PROJECT_SOURCE_DIR}"))
            s = s.replace(unmask("@{CMAKE_BINARY_DIR}"), unmask("@{PROJECT_BINARY_DIR}"))
            write(p, "# OAGIN_ANDROID_NATIVE_PORT_PROJECT_ROOT\n" + s)

    # MVSDK resets the library directory too; keep its ARM64 modules beside the clients.
    sdk_text = read(sdk)
    if "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT" not in sdk_text:
        output_anchor = "# Compiler defines / settings\n"
        if output_anchor not in sdk_text:
            raise RuntimeError("MVSDK output-directory anchor missing")
        output_block = unmask("""if(ANDROID)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-runtime")
  set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-archives")
endif()
# OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT
""")
        write(sdk, sdk_text.replace(output_anchor, output_block + output_anchor, 1))

    # InMV is ON for the upstream submodule build: disable its ARM64-hosted QVM
    # tools there, not in the standalone/not-InMV branch.
    once(sdk,
        """if(NOT InMV)
\toption(BuildQVMs "Whether to create targets for building QVM files" ON)
else()
\tset(BuildQVMs ON)
endif()
""",
        """if(NOT InMV)
\toption(BuildQVMs "Whether to create targets for building QVM files" ON)
else()
\tif(ANDROID)
\t\tset(BuildQVMs OFF)
\telse()
\t\tset(BuildQVMs ON)
\tendif()
endif()
# OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM
""",
        "OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM")

    once(sound, "#define USE_OPENAL\n",
        "#if !defined(__ANDROID__)\n#define USE_OPENAL\n#endif\n/* OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO */\n",
        "OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO")

    # S_CheckChannelStomp shares the software-mixer channel check, but its
    # OpenAL selector was outside #ifdef USE_OPENAL. Keep the selector on
    # desktop; when Android compiles with SDL audio and no OpenAL, run the
    # software-mixer check unconditionally.
    once(snd_dma,
        "\tif (!s_UseOpenAL)\n \t{\n",
        "/* OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO_FALLBACK */\n#ifdef USE_OPENAL\n\tif (!s_UseOpenAL)\n#endif\n \t{\n",
        "OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO_FALLBACK")

    # Android defines __linux__ in the NDK too, but its libc does not expose
    # the Linux desktop OSS soundcard API. The MP3 decoder does not use this
    # OSS block on Android; SDL remains the active game-audio backend.
    once(mp3_towave,
        "#ifdef __linux__\n#include <sys/ioctl.h>\n#include <sys/soundcard.h>\n",
        "#if defined(__linux__) && !defined(__ANDROID__) /* OAGIN_ANDROID_NATIVE_PORT_NO_OSS */\n#include <sys/ioctl.h>\n#include <sys/soundcard.h>\n",
        "OAGIN_ANDROID_NATIVE_PORT_NO_OSS")

    # Android Java loads these modules by System.loadLibrary(), which requires
    # the standard lib<name>.so SONAME. Upstream deliberately removes "lib".
    prefix_patches = [
    # Match the complete upstream lines, including trailing comments; once() appends a newline.
        (src, 'set_target_properties(${MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files',
         '# OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX\nif(ANDROID)\n  set_target_properties(${MVMENU} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVMENU} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX"),
        (root / "src/mvsdk/code/game/CMakeLists.txt",
         'set_target_properties(${MVGAME} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
         '# OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX\nif(ANDROID)\n  set_target_properties(${MVGAME} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVGAME} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX"),
        (root / "src/mvsdk/code/cgame/CMakeLists.txt",
         'set_target_properties(${MVCGAME} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
         '# OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX\nif(ANDROID)\n  set_target_properties(${MVCGAME} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVCGAME} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX"),
        (root / "src/mvsdk/code/ui/CMakeLists.txt",
         'set_target_properties(${MVUI} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
         '# OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX\nif(ANDROID)\n  set_target_properties(${MVUI} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVUI} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX"),
    ]
    for path, old, new, marker in prefix_patches:
        once(path, old + "\n", new + "\n", marker)

    # The MVSDK template generates mvsdk_setup.h in the top-level CMake
    # binary directory. JK2MV compiles the menu in a separate target, so add
    # that generated-header directory to the menu target explicitly.
    once(src,
        "set(MVMENUIncludeDirs ${MVGLOBALIncludeDirs})\n",
        """set(MVMENUIncludeDirs ${MVGLOBALIncludeDirs})
# OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE
if(ANDROID)
    list(APPEND MVMENUIncludeDirs "${CMAKE_BINARY_DIR}")
endif()
""",
        "OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE")

    # Upstream uses CMAKE_SOURCE_DIR for the bundled-library include exports.
    # In a nested OpenJK build that points at the parent OpenJK tree, not JK2MV.
    once(minizip,
        unmask("set(MINIZIP_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/minizip/include/minizip PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE\nset(MINIZIP_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include/minizip PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE")
    once(mongoose,
        unmask("set(MONGOOSE_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/mongoose/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE\nset(MONGOOSE_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE")

    # The same nested-project CMAKE_SOURCE_DIR problem affects the image
    # libraries; export their own include roots to the JK2MV parent target.
    once(jpeg,
        unmask("set(JPEG_INCLUDE_DIR @{CMAKE_SOURCE_DIR}/libs/jpeg-9a/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE\nset(JPEG_INCLUDE_DIR @{CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE")
    once(png,
        unmask("set(PNG_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/libpng/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE\nset(PNG_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE")
    once(zlib,
        unmask("set(ZLIB_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/zlib/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE\nset(ZLIB_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE")

    # QVM cross-tools are disabled on Android; their optional assetsmv2 target
    # is also absent then and must not remain a dependency of the native client.
    once(src,
        """\tif(BuildMVSDK)
\t\tadd_dependencies(${MVMP} assetsmv2)
\tendif()
""",
        """# OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY
\tif(BuildMVSDK AND TARGET assetsmv2)
\t\tadd_dependencies(${MVMP} assetsmv2)
\tendif()
""",
        "OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY")
    inject(sysmain, '#ifndef DEDICATED\n#include "SDL.h"\n#endif\n',
        '#if defined(__ANDROID__)\n#include <SDL_main.h>\n#endif\n/* OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN */\n',
        "OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN")
    inject(sysmain, '#include <sys/stat.h>\n',
        '#if defined(__ANDROID__)\n#include <android/log.h>\n#include <errno.h>\n#include <fcntl.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <unistd.h>\n#endif\n/* OAGIN_ANDROID_NATIVE_STARTUP_LOGGING_INCLUDE */\n',
        "OAGIN_ANDROID_NATIVE_STARTUP_LOGGING_INCLUDE")
    inject(sysmain, 'static volatile sig_atomic_t sys_signal = 0;\n',
        """
#if defined(__ANDROID__)
/* OAGIN_ANDROID_NATIVE_STARTUP_LOGGING */
static int oaginAndroidNativeLogFd = -1;
static void Oagin_AndroidNativeLogWrite(const char *data, size_t length)
{
    if (oaginAndroidNativeLogFd < 0 || !data) return;
    while (length > 0) {
        const ssize_t written = write(oaginAndroidNativeLogFd, data, length);
        if (written > 0) { data += written; length -= (size_t)written; }
        else if (written < 0 && errno == EINTR) continue;
        else break;
    }
}
static void Oagin_AndroidNativeAppendText(char *buffer, size_t capacity, size_t *used, const char *text)
{
    if (!buffer || !used || !text) return;
    while (*text && *used < capacity) buffer[(*used)++] = *text++;
}
static void Oagin_AndroidNativeAppendUnsigned(char *buffer, size_t capacity, size_t *used,
                                              unsigned long value, unsigned int radix)
{
    char reversed[2 * sizeof(unsigned long) + 1];
    size_t digits = 0;
    if (!buffer || !used || radix < 2 || radix > 16) return;
    do {
        const unsigned int digit = (unsigned int)(value % radix);
        reversed[digits++] = (char)(digit < 10 ? ('0' + digit) : ('a' + digit - 10));
        value /= radix;
    } while (value && digits < sizeof(reversed));
    while (digits > 0 && *used < capacity) buffer[(*used)++] = reversed[--digits];
}
extern "C" void Oagin_AndroidNativeLogInit(void)
{
    const char *path = getenv("OAGIN_OPENJK_NATIVE_LOG_FILE");
    if (oaginAndroidNativeLogFd < 0 && path && path[0]) {
        oaginAndroidNativeLogFd = open(path, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC | O_NOFOLLOW, 0600);
    }
    static const char ready[] = "JK2MV_NATIVE_LOG_READY\\n";
    Oagin_AndroidNativeLogWrite(ready, sizeof(ready) - 1);
    __android_log_write(ANDROID_LOG_INFO, "OAgin.JK2MV",
        oaginAndroidNativeLogFd >= 0 ? "Native JK2MV file logging connected to OAgin/Logs/oagin.log"
                                    : "Native JK2MV file log unavailable; logcat fallback active");
}
static void Oagin_AndroidNativeLogConsole(const char *message)
{
    if (!message) return;
    char record[4096];
    const int formatted = snprintf(record, sizeof(record), "JK2MV_NATIVE %s", message);
    if (formatted <= 0) return;
    size_t length = (size_t)formatted;
    if (length >= sizeof(record)) length = sizeof(record) - 1;
    if (length == 0) return;
    if (record[length - 1] != '\\n' && length < sizeof(record)) record[length++] = '\\n';
    Oagin_AndroidNativeLogWrite(record, length);
    __android_log_write(ANDROID_LOG_INFO, "OAgin.JK2MV", message);
}
extern "C" void Oagin_AndroidNativeLogSignal(int signal, const void *faultAddress)
{
    /* Fatal-signal path: bounded local formatting and async-signal-safe write() only. */
    char record[160];
    size_t used = 0;
    Oagin_AndroidNativeAppendText(record, sizeof(record), &used, "OPENJK_NATIVE_SIGNAL signal=");
    Oagin_AndroidNativeAppendUnsigned(record, sizeof(record), &used,
            (unsigned long)(unsigned int)signal, 10);
    Oagin_AndroidNativeAppendText(record, sizeof(record), &used, " fault=0x");
    Oagin_AndroidNativeAppendUnsigned(record, sizeof(record), &used,
            (unsigned long)(uintptr_t)faultAddress, 16);
    if (used < sizeof(record)) record[used++] = '\\n';
    if (oaginAndroidNativeLogFd >= 0) (void)write(oaginAndroidNativeLogFd, record, used);
    (void)write(STDERR_FILENO, record, used);
}
#endif
/* OAGIN_ANDROID_NATIVE_LOG_HELPERS */
""",
        "OAGIN_ANDROID_NATIVE_LOG_HELPERS")
    once(sysmain, '\tConsoleLogAppend(msg);\n',
        '\tConsoleLogAppend(msg);\n#if defined(__ANDROID__)\n\tOagin_AndroidNativeLogConsole(msg);\n#endif\n/* OAGIN_ANDROID_NATIVE_CONSOLE_LOG */\n',
        "OAGIN_ANDROID_NATIVE_CONSOLE_LOG")
    once(sysmain, '\tCON_Init();\n\n\t// get the initial time base',
        '\tCON_Init();\n#if defined(__ANDROID__)\n\tCom_Printf("OAGIN_JK2MV_STARTUP: console-ready\\n");\n#endif\n/* OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE */\n\n\t// get the initial time base',
        "OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE")
    once(sysmain, '\tCom_Init(commandLine);\n\n\tif ( missingFuncs )',
        '\tCom_Init(commandLine);\n#if defined(__ANDROID__)\n\tCom_Printf("OAGIN_JK2MV_STARTUP: common-init-complete\\n");\n#endif\n/* OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON */\n\n\tif ( missingFuncs )',
        "OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON")

    inject(sysunix, '#include <signal.h>\n',
        '#if defined(__ANDROID__)\nextern "C" void Oagin_AndroidNativeLogInit(void);\nextern "C" void Oagin_AndroidNativeLogSignal(int signal, const void *faultAddress);\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_BRIDGE_DECLARATIONS */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_BRIDGE_DECLARATIONS")
    inject(sysunix, 'void Sys_PlatformInit( int argc, char *argv[] )\n{\n',
        '#if defined(__ANDROID__)\n\tOagin_AndroidNativeLogInit();\n#endif\n/* OAGIN_ANDROID_NATIVE_LOG_INIT */\n',
        "OAGIN_ANDROID_NATIVE_LOG_INIT")
    # Android app process does not start the desktop fork-based crash logger.
    once(sysunix,
        """\tint\t\tcrashfd[2];
\tpid_t\tcrashpid;

\tif (pipe(crashfd) == -1) {
\t\tperror("pipe()");
\t\tgoto skip_crash;
\t}

\tif ((crashpid = fork()) == -1) {
\t\tperror("fork()");
\t\tgoto skip_crash;
\t}

\tif (crashpid == 0) {
\t\tclose(crashfd[1]);
\t\tcrashlogfd = crashfd[0];
\t\tSys_CrashLogger(argc, argv);
\t} else {
\t\tclose(crashfd[0]);
\t\tcrashlogfd = crashfd[1];
\t}
skip_crash:
""",
        """#if !defined(__ANDROID__)
\tint\t\tcrashfd[2];
\tpid_t\tcrashpid;

\tif (pipe(crashfd) == -1) {
\t\tperror("pipe()");
\t\tgoto skip_crash;
\t}

\tif ((crashpid = fork()) == -1) {
\t\tperror("fork()");
\t\tgoto skip_crash;
\t}

\tif (crashpid == 0) {
\t\tclose(crashfd[1]);
\t\tcrashlogfd = crashfd[0];
\t\tSys_CrashLogger(argc, argv);
\t} else {
\t\tclose(crashfd[0]);
\t\tcrashlogfd = crashfd[1];
\t}
skip_crash:
#endif
/* OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER */
""",
        "OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER")

    once(sysunix, '\tucontext_t *ucontext = (ucontext_t *)context;\n',
        '#if !defined(__ANDROID__)\n\tucontext_t *ucontext = (ucontext_t *)context;\n#else\n\t(void)context;\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_CONTEXT_GUARD */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_CONTEXT_GUARD")
    once(sysunix, '\t\tbacktrace_t trace = { 0 };\n',
        '#if !defined(__ANDROID__)\n\t\tbacktrace_t trace = { 0 };\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_TRACE_GUARD */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_TRACE_GUARD")
    once(sysunix, '\t\tSys_CrashWrite(info, sizeof(*info));\n',
        '#if defined(__ANDROID__)\n/* OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN */\n\t\tOagin_AndroidNativeLogSignal(sig, info ? info->si_addr : NULL);\n#else\n\t\tSys_CrashWrite(info, sizeof(*info));\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN")
    once(sysunix, '\t\tclose(crashlogfd);\n',
        '\t\tclose(crashlogfd);\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END")
    # Android modules are preloaded by SDL/System.loadLibrary(). The Android
    # linker namespace may not resolve a bare SONAME with dlopen(), so try the
    # absolute extracted path from nativeLibraryDir before the SONAME fallback.
    # This is required for JK2MV's explicit mvOverride menu load as well as VMs.
    start = "void *Sys_LoadModuleLibrary("
    text = read(sysunix)
    a = text.find(start)
    b = text.find("\n}\n", a + len(start)) if a >= 0 else -1
    if a < 0 or b < 0: raise RuntimeError("Sys_LoadModuleLibrary body missing")
    body = text[a:b + 3]
    body = defer_android_module_load_failures(body)
    if "OAGIN_ANDROID_NATIVE_PORT_MODULE_PRIVATE_PATH" not in body:
        anchor = '\tdllEntry = (void (*)(intptr_t (*)(intptr_t,...))) dlsym(libHandle, "dllEntry");\n'
        fallback = """#if defined(__ANDROID__)
\tif (!libHandle) {
\t\tchar soname[MAX_QPATH];
\t\tCom_sprintf(soname, sizeof(soname), "lib%s", filename);
\t\tconst char *nativeDir = getenv("OAGIN_OPENJK_NATIVE_LIB_DIR");
\t\tCom_Printf("OAGIN_JK2MV_MODULE_LOAD: request name=%s mvOverride=%d nativeDir=%s\\n",
\t\t\tname, mvOverride ? 1 : 0, nativeDir && nativeDir[0] ? nativeDir : "(unset)");
\t\tif (nativeDir && nativeDir[0]) {
\t\t\tchar nativePath[MAX_OSPATH];
\t\t\tCom_sprintf(nativePath, sizeof(nativePath), "%s/%s", nativeDir, soname);
\t\t\tlibHandle = dlopen(nativePath, RTLD_NOW | RTLD_LOCAL);
\t\t\tif (!libHandle) {
\t\t\t\tconst char *loadError = dlerror();
\t\t\t\tCom_Printf("OAGIN_JK2MV_MODULE_LOAD: nativeLibraryDir failed: %s: %s\\n",
\t\t\t\t\t nativePath, loadError ? loadError : "unknown dlopen error");
\t\t\t} else {
\t\t\t\tCom_Printf("OAGIN_JK2MV_MODULE_LOAD: nativeLibraryDir loaded: %s\\n", nativePath);
\t\t\t}
\t\t}
\t\tif (!libHandle) {
\t\t\tlibHandle = dlopen(soname, RTLD_NOW | RTLD_LOCAL);
\t\t\tif (!libHandle) {
\t\t\t\tconst char *loadError = dlerror();
\t\t\t\tCom_Printf("OAGIN_JK2MV_MODULE_LOAD: SONAME failed: %s: %s\\n",
\t\t\t\t\t soname, loadError ? loadError : "unknown dlopen error");
\t\t\t} else {
\t\t\t\tCom_Printf("OAGIN_JK2MV_MODULE_LOAD: SONAME loaded: %s\\n", soname);
\t\t\t}
\t\t}
\t}
\tif (!libHandle) {
\t\tCom_Printf("OAGIN_JK2MV_MODULE_LOAD: no load path succeeded for %s\\n", filename);
\t\treturn NULL;
\t}
#endif
\t/* OAGIN_ANDROID_NATIVE_PORT_MODULE_PRIVATE_PATH */
\t/* OAGIN_ANDROID_NATIVE_PORT_MODULE_SONAME */
"""
        if anchor not in body: raise RuntimeError("module loader dlsym anchor missing")
        body = body.replace(anchor, fallback + anchor, 1)
    else:
        required_loader_fragments = (
            'getenv("OAGIN_OPENJK_NATIVE_LIB_DIR")',
            'dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)',
            'dlopen(soname, RTLD_NOW | RTLD_LOCAL)',
            'OAGIN_JK2MV_MODULE_LOAD',
        )
        for fragment in required_loader_fragments:
            if fragment not in body:
                raise RuntimeError("Android module loader patch is incomplete: " + fragment)
        if body.index("dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)") > body.index("dlopen(soname, RTLD_NOW | RTLD_LOCAL)"):
            raise RuntimeError("Android module loader must try nativeLibraryDir before the SONAME fallback")
    if body.count("OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED") != 2:
        raise RuntimeError("both JK2MV module-load failure returns must reach the Android fallback")
    write(sysunix, text[:a] + body + text[b + 3:])

    # The desktop OpenGL/OpenAL/SDL dependency region stays intact for desktop.
    s = read(src)
    if "OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO" not in s:
        start, end = "\t# OpenGL\n", "\t# EAX\n"
        a = s.find(start)
        b = s.find(end, a + len(start)) if a >= 0 else -1
        if a < 0 or b < 0: raise RuntimeError("JK2MV graphics/audio CMake region missing")
        desktop = s[a:b]
        android = unmask("""\t# OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO
\tif(ANDROID)
\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} @{OAGIN_GL4ES_SOURCE_DIR}/include @{OAGIN_SDL2_SOURCE_DIR}/include)
\t\tset(MVMPLibraries @{MVMPLibraries} GL SDL2)
\telse()
""") + desktop + "\tendif()\n"
        write(src, s[:a] + android + s[b:])

    once(src,
        unmask("""\tif(WIN32)
\t\tadd_executable(@{MVMP} WIN32 @{MVMPFiles})
\telseif(APPLE AND NOT BuildPortableVersion)
"""),
        unmask("""# OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT
\tif(ANDROID)
\t\tadd_library(@{MVMP} SHARED @{MVMPFiles})
\telseif(WIN32)
\t\tadd_executable(@{MVMP} WIN32 @{MVMPFiles})
\telseif(APPLE AND NOT BuildPortableVersion)
"""),
        "OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT")
    inject(src,
        unmask("\ttarget_link_libraries(@{MVMP} @{MVMPLibraries} @{JPEG_LIBRARIES} @{PNG_LIBRARIES} @{MINIZIP_LIBRARIES} @{ZLIB_LIBRARIES})\n"),
        unmask("""\t# OAGIN_ANDROID_NATIVE_PORT_LINK
\tif(ANDROID)
\t\ttarget_link_libraries(@{MVMP} android log EGL GLESv1_CM GLESv2 dl m)
\tendif()
"""),
        "OAGIN_ANDROID_NATIVE_PORT_LINK")
    once(src,
        unmask("\tif(BuildMVSDK)\n\t\tadd_dependencies(@{MVMP} assetsmv2)\n\tendif()\n"),
        unmask("\tif(BuildMVSDK AND NOT ANDROID)\n\t\tadd_dependencies(@{MVMP} assetsmv2)\n\tendif()\n"),
        "OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY")
    # Android modules need lib-prefixed SONAMEs for the Java loader.
    for rel, target, marker in (
        ("src/mvsdk/code/game/CMakeLists.txt", "MVGAME", "OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX"),
        ("src/mvsdk/code/cgame/CMakeLists.txt", "MVCGAME", "OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX"),
        ("src/mvsdk/code/ui/CMakeLists.txt", "MVUI", "OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX"),
    ):
        p = root / rel
        old = unmask('if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(@{' + target + '} PROPERTIES PREFIX "")\nendif()\n')
        new = unmask('# ' + marker + '\nif(NOT MSVC AND NOT ANDROID)\n\t# Desktop modules are prefix-less; Android packages lib*.so.\n\tset_target_properties(@{' + target + '} PROPERTIES PREFIX "")\nendif()\n')
        once(p, old, new, marker)

    # The standalone JK2MV client has its own SDL resolver. OpenJK's shared
    # resolver does not participate in this separately linked SDL implementation.
    once(window,
        '#include "sdl_icon.h"\n',
        '#include "sdl_icon.h"\n#if defined(__ANDROID__)\n#include <dlfcn.h>\n#include <cstdlib>\n#endif\n/* OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE */\n',
        "OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE")
    once(window,
        """void *WIN_GL_GetProcAddress( const char *proc )
{
\treturn SDL_GL_GetProcAddress( proc );
}
""",
        """// OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER
void *WIN_GL_GetProcAddress( const char *proc )
{
#if defined(__ANDROID__)
\ttypedef void *(*OaginGL4ESGetProcAddress)(const char *);
\tstatic void *gl4esHandle = NULL;
\tstatic OaginGL4ESGetProcAddress gl4esGetProcAddress = NULL;
\tif (!gl4esHandle)
\t{
\t\tconst char *nativeDir = getenv("OAGIN_OPENJK_NATIVE_LIB_DIR");
\t\tif (nativeDir && nativeDir[0])
\t\t{
\t\t\tchar gl4esPath[MAX_OSPATH];
\t\t\tCom_sprintf(gl4esPath, sizeof(gl4esPath), "%s/libGL.so", nativeDir);
\t\t\t// OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST
\t\t\tgl4esHandle = dlopen(gl4esPath, RTLD_NOW | RTLD_LOCAL);
\t\t}
\t\tif (!gl4esHandle) gl4esHandle = dlopen("libGL.so", RTLD_NOW | RTLD_LOCAL);
\t\tif (gl4esHandle)
\t\t{
\t\t\tgl4esGetProcAddress = (OaginGL4ESGetProcAddress)dlsym(
\t\t\t\t\tgl4esHandle, "gl4es_GetProcAddress");
\t\t}
\t}
\tif (gl4esHandle)
\t{
\t\t// OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS
\t\tif (gl4esGetProcAddress)
\t\t{
\t\t\tvoid *symbol = gl4esGetProcAddress(proc);
\t\t\tif (symbol) return symbol;
\t\t}
\t\tvoid *symbol = dlsym(gl4esHandle, proc);
\t\tif (symbol) return symbol;
\t}
#endif
\treturn SDL_GL_GetProcAddress( proc );
}
""",
        "OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER")

    # The pinned JK2MV renderer independently treats this optional accelerator
    # as fatal. Keep desktop behavior, but disable both pointers on Android if
    # GL4ES cannot resolve the pair; its existing draw path checks qglLockArraysEXT.
    renderer_fallback_old = r"""			Com_Printf("...using GL_EXT_compiled_vertex_array\n");
			qglLockArraysEXT = (void (APIENTRY *)(int, int)) WIN_GL_GetProcAddress("glLockArraysEXT");
			qglUnlockArraysEXT = (void (APIENTRY *)(void)) WIN_GL_GetProcAddress("glUnlockArraysEXT");
			if (!qglLockArraysEXT || !qglUnlockArraysEXT) {
				Com_Error(ERR_FATAL, "bad getprocaddress");
			}"""
    renderer_fallback_new = r"""			qglLockArraysEXT = (void (APIENTRY *)(int, int)) WIN_GL_GetProcAddress("glLockArraysEXT");
			qglUnlockArraysEXT = (void (APIENTRY *)(void)) WIN_GL_GetProcAddress("glUnlockArraysEXT");
			if (!qglLockArraysEXT || !qglUnlockArraysEXT) {
#if defined(__ANDROID__)
				// OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK
				qglLockArraysEXT = NULL;
				qglUnlockArraysEXT = NULL;
				Com_Printf("...compiled vertex arrays unavailable; using legacy vertex submission\n");
#else
				Com_Error(ERR_FATAL, "bad getprocaddress");
#endif
			} else {
				Com_Printf("...using GL_EXT_compiled_vertex_array\n");
			}"""
    once(renderer, renderer_fallback_old, renderer_fallback_new,
         "OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK")

    # Android/GL4ES can expose ARB program entry points without the full
    # rectangle-texture + four-texture capability set required by Dynamic Glow.
    # These are optional post-processing programs; compiling them unconditionally
    # can trip the upstream assert(iErrPos == -1) and abort R_InitShaders.
    inject(shader_init, '#include "tr_local.h"\n',
        '\nextern bool g_bDynamicGlowSupported;\n/* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_DECL */\n',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_DECL")
    inject(shader_init, 'static void CreateInternalShaders( void ) {\n',
        '#if defined(__ANDROID__)\n\tif (!g_bDynamicGlowSupported) {\n\t\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_GLOW_SHADER_SKIP reason=required-renderer-extensions-unavailable\\n");\n\t}\n#endif\n/* OAGIN_JK2MV_GLOW_SHADER_SKIP_LOG */\n',
        "OAGIN_JK2MV_GLOW_SHADER_SKIP_LOG")
    once(shader_init,
        '\tif ( qglGenProgramsARB )\n\t{\n\t\tqglGenProgramsARB( 1, &tr.glowVShader );',
        '\tif ( g_bDynamicGlowSupported && qglGenProgramsARB ) /* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_VERTEX */\n\t{\n\t\tqglGenProgramsARB( 1, &tr.glowVShader );',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_VERTEX")
    once(shader_init,
        '\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );\n\t\tassert( iErrPos == -1 );',
        """\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );
#if defined(__ANDROID__)
\t\tif (iErrPos != -1) {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_SHADER_FALLBACK stage=vertex-program errorPosition=%d; disabling optional dynamic glow\\n", iErrPos);
\t\t\tqglDeleteProgramsARB(1, &tr.glowVShader);
\t\t\ttr.glowVShader = 0;
\t\t\tg_bDynamicGlowSupported = false;
\t\t\tri.Cvar_Set("r_DynamicGlow", "0");
\t\t} else {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_READY\\n");
\t\t}
#else
\t\tassert( iErrPos == -1 );
#endif
\t\t/* OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE */""",
        "OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE")
    once(shader_init,
        '\tif ( qglCombinerParameteriNV )',
        '\tif ( g_bDynamicGlowSupported && qglCombinerParameteriNV ) /* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_COMBINER */',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_COMBINER")
    once(shader_init,
        '\telse if ( qglGenProgramsARB )',
        '\telse if ( g_bDynamicGlowSupported && qglGenProgramsARB ) /* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_FRAGMENT */',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_FRAGMENT")
    once(shader_init,
        '\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );\n\t\tassert( iErrPos == -1 );',
        """\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );
#if defined(__ANDROID__)
\t\tif (iErrPos != -1) {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_SHADER_FALLBACK stage=fragment-program errorPosition=%d; disabling optional dynamic glow\\n", iErrPos);
\t\t\tqglDeleteProgramsARB(1, &tr.glowPShader);
\t\t\ttr.glowPShader = 0;
\t\t\tg_bDynamicGlowSupported = false;
\t\t\tri.Cvar_Set("r_DynamicGlow", "0");
\t\t} else {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_READY\\n");
\t\t}
#else
\t\tassert( iErrPos == -1 );
#endif
\t\t/* OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE */""",
        "OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE")
    once(shader_init,
        '\tri.Printf( PRINT_ALL, "Initializing Shaders\\n" );',
        '\tri.Printf( PRINT_ALL, "Initializing Shaders\\n" );\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: begin\\n");\n#endif\n/* OAGIN_JK2MV_SHADER_INIT_PHASES */',
        "OAGIN_JK2MV_SHADER_INIT_PHASES")
    once(shader_init,
        '\tCreateInternalShaders();',
        '\tCreateInternalShaders();\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: internal-complete glowSupported=%d\\n", g_bDynamicGlowSupported ? 1 : 0);\n#endif\n/* OAGIN_JK2MV_SHADER_INTERNAL_COMPLETE */',
        "OAGIN_JK2MV_SHADER_INTERNAL_COMPLETE")
    once(shader_init,
        '\tScanAndLoadShaderFiles("shaders");',
        '\tScanAndLoadShaderFiles("shaders");\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: shader-files-complete\\n");\n#endif\n/* OAGIN_JK2MV_SHADER_FILES_COMPLETE */',
        "OAGIN_JK2MV_SHADER_FILES_COMPLETE")
    once(shader_init,
        '\tCreateExternalShaders();',
        '\tCreateExternalShaders();\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: complete\\n");\n#endif\n/* OAGIN_JK2MV_SHADER_INIT_COMPLETE */',
        "OAGIN_JK2MV_SHADER_INIT_COMPLETE")

    # Android creates an ES 2.0 EGL surface. GL4ES supplies legacy GL entry points.
    once(window,
        """\t\t\tif ( windowDesc->gl.majorVersion )
\t\t\t{
\t\t\t\tint compactVersion = windowDesc->gl.majorVersion * 100 + windowDesc->gl.minorVersion * 10;

\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MAJOR_VERSION, windowDesc->gl.majorVersion );
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MINOR_VERSION, windowDesc->gl.minorVersion );

\t\t\t\tif ( windowDesc->gl.profile == GLPROFILE_ES || compactVersion >= 320 )
\t\t\t\t{
\t\t\t\t\tint profile;
\t\t\t\t\tswitch ( windowDesc->gl.profile )
\t\t\t\t\t{
\t\t\t\t\tdefault:
\t\t\t\t\tcase GLPROFILE_COMPATIBILITY:
\t\t\t\t\t\tprofile = SDL_GL_CONTEXT_PROFILE_COMPATIBILITY;
\t\t\t\t\t\tbreak;

\t\t\t\t\tcase GLPROFILE_CORE:
\t\t\t\t\t\tprofile = SDL_GL_CONTEXT_PROFILE_CORE;
\t\t\t\t\t\tbreak;

\t\t\t\t\tcase GLPROFILE_ES:
\t\t\t\t\t\tprofile = SDL_GL_CONTEXT_PROFILE_ES;
\t\t\t\t\t\tbreak;
\t\t\t\t\t}

\t\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_PROFILE_MASK, profile );
\t\t\t\t}
\t\t\t}
""",
        """#if defined(__ANDROID__)
\t\t\t/* OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT */
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
#else
\t\t\tif ( windowDesc->gl.majorVersion )
\t\t\t{
\t\t\t\tint compactVersion = windowDesc->gl.majorVersion * 100 + windowDesc->gl.minorVersion * 10;
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MAJOR_VERSION, windowDesc->gl.majorVersion );
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MINOR_VERSION, windowDesc->gl.minorVersion );
\t\t\t\tif ( windowDesc->gl.profile == GLPROFILE_ES || compactVersion >= 320 )
\t\t\t\t{
\t\t\t\t\tint profile;
\t\t\t\t\tswitch ( windowDesc->gl.profile )
\t\t\t\t\t{
\t\t\t\t\tdefault: profile = SDL_GL_CONTEXT_PROFILE_COMPATIBILITY; break;
\t\t\t\t\tcase GLPROFILE_CORE: profile = SDL_GL_CONTEXT_PROFILE_CORE; break;
\t\t\t\t\tcase GLPROFILE_ES: profile = SDL_GL_CONTEXT_PROFILE_ES; break;
\t\t\t\t\t}
\t\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_PROFILE_MASK, profile );
\t\t\t\t}
\t\t\t}
#endif
""",
        "OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT")

    # Use bundled image/compression dependencies for Android cross compilation.
    s = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS" not in s:
        anchor = unmask('\toption(UseInternalMiniZip "Whether to use the included minizip instead of a locally installed one" @{UseInternalMiniZipDefault})\n')
        if anchor not in s: raise RuntimeError("bundled dependency option anchor missing")
        s = s.replace(anchor, anchor + """
if(ANDROID)
  set(UseInternalPNG ON CACHE BOOL "" FORCE)
  set(UseInternalJPEG ON CACHE BOOL "" FORCE)
  set(UseInternalZLIB ON CACHE BOOL "" FORCE)
  set(UseInternalMiniZip ON CACHE BOOL "" FORCE)
endif()
# OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS
""", 1)
        write(cm, s)

    checks = [
        (cm, ["OAGIN_ANDROID_NATIVE_PORT_ROOT", "OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS",
              "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT"]),
        (src, ["OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO", "OAGIN_ANDROID_NATIVE_PORT_LINK",
               "OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT"]),
        (src, ["OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY",
               "OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX"]),
        (minizip, ["OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE"]),
        (mongoose, ["OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE"]),
        (jpeg, ["OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE"]),
        (png, ["OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE"]),
        (zlib, ["OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE"]),
        (root / "src/mvsdk/code/game/CMakeLists.txt", ["OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX"]),
        (root / "src/mvsdk/code/cgame/CMakeLists.txt", ["OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX"]),
        (root / "src/mvsdk/code/ui/CMakeLists.txt", ["OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX"]),
        (sdk, ["OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM",
               "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT"]),
        (sysmain, ["OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN",
                   "OAGIN_ANDROID_NATIVE_STARTUP_LOGGING_INCLUDE",
                   "OAGIN_ANDROID_NATIVE_LOG_HELPERS",
                   "OAGIN_ANDROID_NATIVE_CONSOLE_LOG",
                   "OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE",
                   "OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON"]),
        (sysunix, ["OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER",
                   "OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED",
                   "OAGIN_JK2MV_MODULE_LOAD",
                   "OAGIN_ANDROID_NATIVE_PORT_MODULE_SONAME",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_BRIDGE_DECLARATIONS",
                   "OAGIN_ANDROID_NATIVE_LOG_INIT",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_CONTEXT_GUARD",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_TRACE_GUARD",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END"]),
        (window, ["OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT",
                  "OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE",
                  "OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER",
                  "OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST",
                  "OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS"]),
        (renderer, ["OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK"]),
        (shader_init, ["OAGIN_ANDROID_GLOW_CAPABILITY_GATE_DECL",
                       "OAGIN_JK2MV_GLOW_SHADER_SKIP_LOG",
                       "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_VERTEX",
                       "OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE",
                       "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_COMBINER",
                       "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_FRAGMENT",
                       "OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE",
                       "OAGIN_JK2MV_SHADER_INIT_PHASES",
                       "OAGIN_JK2MV_SHADER_INTERNAL_COMPLETE",
                       "OAGIN_JK2MV_SHADER_FILES_COMPLETE",
                       "OAGIN_JK2MV_SHADER_INIT_COMPLETE"]),
        (sound, ["OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO"]),
        (snd_dma, ["OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO_FALLBACK"]),
        (mp3_towave, ["OAGIN_ANDROID_NATIVE_PORT_NO_OSS"]),
    ]
    for path, markers in checks:
        text = read(path)
        for marker in markers:
            if marker not in text: raise RuntimeError(f"patch verification failed ({marker}): {path}")
    print("PASS: JK2MV Android patch applied (SDL2, GLES2, GL4ES proc lookup, capability-gated nonfatal glow shaders, OAgin native diagnostics, native modules, SDL audio, 16 KB alignment).")

if __name__ == "__main__":
    main()

    )
    if marker not in body:
        matches = list(failure.finditer(body))
        if len(matches) != 2:
            raise RuntimeError(
                f"expected two JK2MV module-load failure returns, found {len(matches)}"
            )

        def defer_return(match):
            log_indent, return_indent = match.groups()
            return (
                f'{log_indent}Com_DPrintf(" failed: %s\\n", dlerror());\n'
                "#if !defined(__ANDROID__)\n"
                f"{return_indent}return NULL; /* {marker} */\n"
                "#endif"
            )

        body = failure.sub(defer_return, body)

    guarded_return = re.compile(
        r'#if !defined\(__ANDROID__\)\n[ \t]*return NULL; '
        r'/\* OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED \*/\n#endif'
    )
    if body.count(marker) != 2 or len(guarded_return.findall(body)) != 2:
        raise RuntimeError(
            "both JK2MV module-load failure returns must be Android-deferred exactly once"
        )
    return body


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    root = parser.parse_args().source.resolve()
    cm = root / "CMakeLists.txt"
    src = root / "src/CMakeLists.txt"
    sdk = root / "src/mvsdk/CMakeLists.txt"
    sysmain = root / "src/sys/sys_main.cpp"
    sysunix = root / "src/sys/sys_unix.cpp"
    window = root / "src/sdl/sdl_window.cpp"
    renderer = root / "src/renderer/tr_init.cpp"
    shader_init = root / "src/renderer/tr_shader.cpp"
    sound = root / "src/client/snd_local.h"
    snd_dma = root / "src/client/snd_dma.cpp"
    mp3_towave = root / "libs/mp3/towave.c"
    minizip = root / "libs/minizip/CMakeLists.txt"
    mongoose = root / "libs/mongoose/CMakeLists.txt"
    jpeg = root / "libs/jpeg-9a/CMakeLists.txt"
    png = root / "libs/libpng/CMakeLists.txt"
    zlib = root / "libs/zlib/CMakeLists.txt"
    required = [
        cm, src, sdk, sysmain, sysunix, window, renderer, shader_init, sound, snd_dma, mp3_towave, minizip, mongoose, jpeg, png, zlib,
        root / "assets/CMakeLists.txt",
        root / "src/mvsdk/code/game/CMakeLists.txt",
        root / "src/mvsdk/code/cgame/CMakeLists.txt",
        root / "src/mvsdk/code/ui/CMakeLists.txt",
    ]
    missing = [str(x) for x in required if not x.is_file()]
    if missing: raise SystemExit("ERROR: incomplete JK2MV/MVSDK source: " + ", ".join(missing))

    # CMake can nest JK2MV below OpenJK; rebase the upstream source root.
    s = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_ROOT" not in s:
        s = s.replace(unmask("@{CMAKE_SOURCE_DIR}"), unmask("@{CMAKE_CURRENT_SOURCE_DIR}"))
        anchor = unmask("project(@{ProjectName})\n")
        if anchor not in s: raise RuntimeError("JK2MV project() anchor missing")
        block = unmask("""
# OAGIN_ANDROID_NATIVE_PORT_ROOT
if(ANDROID)
  set(CMAKE_POSITION_INDEPENDENT_CODE ON)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_SHARED_LINKER_FLAGS "@{CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
  set(CMAKE_MODULE_LINKER_FLAGS "@{CMAKE_MODULE_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
  set(BuildPortableVersion ON CACHE BOOL "" FORCE)
  set(BuildMVMP ON CACHE BOOL "" FORCE)
  set(BuildMVDED OFF CACHE BOOL "" FORCE)
  set(BuildMVSDK ON CACHE BOOL "" FORCE)
endif()
""")
        project_prefix = "if(ANDROID)\n  set(ProjectName \"JK2MV\")\nendif()\n"
        write(cm, s.replace(anchor, project_prefix + anchor + block, 1))

    # Re-apply output directories after JK2MV's upstream out/<config> defaults.
    cm_text = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT" not in cm_text:
        output_anchor = "# Compiler defines / settings\n"
        if output_anchor not in cm_text:
            raise RuntimeError("JK2MV output-directory anchor missing")
        output_block = unmask("""if(ANDROID)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-runtime")
  set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-archives")
endif()
# OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT
""")
        write(cm, cm_text.replace(output_anchor, output_block + output_anchor, 1))

    for p in (src, root / "assets/CMakeLists.txt"):
        s = read(p)
        if "OAGIN_ANDROID_NATIVE_PORT_PROJECT_ROOT" not in s:
            s = s.replace(unmask("@{CMAKE_SOURCE_DIR}"), unmask("@{PROJECT_SOURCE_DIR}"))
            s = s.replace(unmask("@{CMAKE_BINARY_DIR}"), unmask("@{PROJECT_BINARY_DIR}"))
            write(p, "# OAGIN_ANDROID_NATIVE_PORT_PROJECT_ROOT\n" + s)

    # MVSDK resets the library directory too; keep its ARM64 modules beside the clients.
    sdk_text = read(sdk)
    if "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT" not in sdk_text:
        output_anchor = "# Compiler defines / settings\n"
        if output_anchor not in sdk_text:
            raise RuntimeError("MVSDK output-directory anchor missing")
        output_block = unmask("""if(ANDROID)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-runtime")
  set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-jk2mv-archives")
endif()
# OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT
""")
        write(sdk, sdk_text.replace(output_anchor, output_block + output_anchor, 1))

    # InMV is ON for the upstream submodule build: disable its ARM64-hosted QVM
    # tools there, not in the standalone/not-InMV branch.
    once(sdk,
        """if(NOT InMV)
\toption(BuildQVMs "Whether to create targets for building QVM files" ON)
else()
\tset(BuildQVMs ON)
endif()
""",
        """if(NOT InMV)
\toption(BuildQVMs "Whether to create targets for building QVM files" ON)
else()
\tif(ANDROID)
\t\tset(BuildQVMs OFF)
\telse()
\t\tset(BuildQVMs ON)
\tendif()
endif()
# OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM
""",
        "OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM")

    once(sound, "#define USE_OPENAL\n",
        "#if !defined(__ANDROID__)\n#define USE_OPENAL\n#endif\n/* OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO */\n",
        "OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO")

    # S_CheckChannelStomp shares the software-mixer channel check, but its
    # OpenAL selector was outside #ifdef USE_OPENAL. Keep the selector on
    # desktop; when Android compiles with SDL audio and no OpenAL, run the
    # software-mixer check unconditionally.
    once(snd_dma,
        "\tif (!s_UseOpenAL)\n \t{\n",
        "/* OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO_FALLBACK */\n#ifdef USE_OPENAL\n\tif (!s_UseOpenAL)\n#endif\n \t{\n",
        "OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO_FALLBACK")

    # Android defines __linux__ in the NDK too, but its libc does not expose
    # the Linux desktop OSS soundcard API. The MP3 decoder does not use this
    # OSS block on Android; SDL remains the active game-audio backend.
    once(mp3_towave,
        "#ifdef __linux__\n#include <sys/ioctl.h>\n#include <sys/soundcard.h>\n",
        "#if defined(__linux__) && !defined(__ANDROID__) /* OAGIN_ANDROID_NATIVE_PORT_NO_OSS */\n#include <sys/ioctl.h>\n#include <sys/soundcard.h>\n",
        "OAGIN_ANDROID_NATIVE_PORT_NO_OSS")

    # Android Java loads these modules by System.loadLibrary(), which requires
    # the standard lib<name>.so SONAME. Upstream deliberately removes "lib".
    prefix_patches = [
    # Match the complete upstream lines, including trailing comments; once() appends a newline.
        (src, 'set_target_properties(${MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files',
         '# OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX\nif(ANDROID)\n  set_target_properties(${MVMENU} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVMENU} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX"),
        (root / "src/mvsdk/code/game/CMakeLists.txt",
         'set_target_properties(${MVGAME} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
         '# OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX\nif(ANDROID)\n  set_target_properties(${MVGAME} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVGAME} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX"),
        (root / "src/mvsdk/code/cgame/CMakeLists.txt",
         'set_target_properties(${MVCGAME} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
         '# OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX\nif(ANDROID)\n  set_target_properties(${MVCGAME} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVCGAME} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX"),
        (root / "src/mvsdk/code/ui/CMakeLists.txt",
         'set_target_properties(${MVUI} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
         '# OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX\nif(ANDROID)\n  set_target_properties(${MVUI} PROPERTIES PREFIX "lib")\nelse()\n  set_target_properties(${MVUI} PROPERTIES PREFIX "")\nendif()',
         "OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX"),
    ]
    for path, old, new, marker in prefix_patches:
        once(path, old + "\n", new + "\n", marker)

    # The MVSDK template generates mvsdk_setup.h in the top-level CMake
    # binary directory. JK2MV compiles the menu in a separate target, so add
    # that generated-header directory to the menu target explicitly.
    once(src,
        "set(MVMENUIncludeDirs ${MVGLOBALIncludeDirs})\n",
        """set(MVMENUIncludeDirs ${MVGLOBALIncludeDirs})
# OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE
if(ANDROID)
    list(APPEND MVMENUIncludeDirs "${CMAKE_BINARY_DIR}")
endif()
""",
        "OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE")

    # Upstream uses CMAKE_SOURCE_DIR for the bundled-library include exports.
    # In a nested OpenJK build that points at the parent OpenJK tree, not JK2MV.
    once(minizip,
        unmask("set(MINIZIP_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/minizip/include/minizip PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE\nset(MINIZIP_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include/minizip PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE")
    once(mongoose,
        unmask("set(MONGOOSE_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/mongoose/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE\nset(MONGOOSE_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE")

    # The same nested-project CMAKE_SOURCE_DIR problem affects the image
    # libraries; export their own include roots to the JK2MV parent target.
    once(jpeg,
        unmask("set(JPEG_INCLUDE_DIR @{CMAKE_SOURCE_DIR}/libs/jpeg-9a/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE\nset(JPEG_INCLUDE_DIR @{CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE")
    once(png,
        unmask("set(PNG_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/libpng/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE\nset(PNG_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE")
    once(zlib,
        unmask("set(ZLIB_INCLUDE_DIRS @{CMAKE_SOURCE_DIR}/libs/zlib/include/ PARENT_SCOPE)\n"),
        unmask("# OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE\nset(ZLIB_INCLUDE_DIRS @{CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)\n"),
        "OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE")

    # QVM cross-tools are disabled on Android; their optional assetsmv2 target
    # is also absent then and must not remain a dependency of the native client.
    once(src,
        """\tif(BuildMVSDK)
\t\tadd_dependencies(${MVMP} assetsmv2)
\tendif()
""",
        """# OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY
\tif(BuildMVSDK AND TARGET assetsmv2)
\t\tadd_dependencies(${MVMP} assetsmv2)
\tendif()
""",
        "OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY")
    inject(sysmain, '#ifndef DEDICATED\n#include "SDL.h"\n#endif\n',
        '#if defined(__ANDROID__)\n#include <SDL_main.h>\n#endif\n/* OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN */\n',
        "OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN")
    inject(sysmain, '#include <sys/stat.h>\n',
        '#if defined(__ANDROID__)\n#include <android/log.h>\n#include <errno.h>\n#include <fcntl.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <unistd.h>\n#endif\n/* OAGIN_ANDROID_NATIVE_STARTUP_LOGGING_INCLUDE */\n',
        "OAGIN_ANDROID_NATIVE_STARTUP_LOGGING_INCLUDE")
    inject(sysmain, 'static volatile sig_atomic_t sys_signal = 0;\n',
        """
#if defined(__ANDROID__)
/* OAGIN_ANDROID_NATIVE_STARTUP_LOGGING */
static int oaginAndroidNativeLogFd = -1;
static void Oagin_AndroidNativeLogWrite(const char *data, size_t length)
{
    if (oaginAndroidNativeLogFd < 0 || !data) return;
    while (length > 0) {
        const ssize_t written = write(oaginAndroidNativeLogFd, data, length);
        if (written > 0) { data += written; length -= (size_t)written; }
        else if (written < 0 && errno == EINTR) continue;
        else break;
    }
}
static void Oagin_AndroidNativeAppendText(char *buffer, size_t capacity, size_t *used, const char *text)
{
    if (!buffer || !used || !text) return;
    while (*text && *used < capacity) buffer[(*used)++] = *text++;
}
static void Oagin_AndroidNativeAppendUnsigned(char *buffer, size_t capacity, size_t *used,
                                              unsigned long value, unsigned int radix)
{
    char reversed[2 * sizeof(unsigned long) + 1];
    size_t digits = 0;
    if (!buffer || !used || radix < 2 || radix > 16) return;
    do {
        const unsigned int digit = (unsigned int)(value % radix);
        reversed[digits++] = (char)(digit < 10 ? ('0' + digit) : ('a' + digit - 10));
        value /= radix;
    } while (value && digits < sizeof(reversed));
    while (digits > 0 && *used < capacity) buffer[(*used)++] = reversed[--digits];
}
extern "C" void Oagin_AndroidNativeLogInit(void)
{
    const char *path = getenv("OAGIN_OPENJK_NATIVE_LOG_FILE");
    if (oaginAndroidNativeLogFd < 0 && path && path[0]) {
        oaginAndroidNativeLogFd = open(path, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC | O_NOFOLLOW, 0600);
    }
    static const char ready[] = "JK2MV_NATIVE_LOG_READY\\n";
    Oagin_AndroidNativeLogWrite(ready, sizeof(ready) - 1);
    __android_log_write(ANDROID_LOG_INFO, "OAgin.JK2MV",
        oaginAndroidNativeLogFd >= 0 ? "Native JK2MV file logging connected to OAgin/Logs/oagin.log"
                                    : "Native JK2MV file log unavailable; logcat fallback active");
}
static void Oagin_AndroidNativeLogConsole(const char *message)
{
    if (!message) return;
    char record[4096];
    const int formatted = snprintf(record, sizeof(record), "JK2MV_NATIVE %s", message);
    if (formatted <= 0) return;
    size_t length = (size_t)formatted;
    if (length >= sizeof(record)) length = sizeof(record) - 1;
    if (length == 0) return;
    if (record[length - 1] != '\\n' && length < sizeof(record)) record[length++] = '\\n';
    Oagin_AndroidNativeLogWrite(record, length);
    __android_log_write(ANDROID_LOG_INFO, "OAgin.JK2MV", message);
}
extern "C" void Oagin_AndroidNativeLogSignal(int signal, const void *faultAddress)
{
    /* Fatal-signal path: bounded local formatting and async-signal-safe write() only. */
    char record[160];
    size_t used = 0;
    Oagin_AndroidNativeAppendText(record, sizeof(record), &used, "OPENJK_NATIVE_SIGNAL signal=");
    Oagin_AndroidNativeAppendUnsigned(record, sizeof(record), &used,
            (unsigned long)(unsigned int)signal, 10);
    Oagin_AndroidNativeAppendText(record, sizeof(record), &used, " fault=0x");
    Oagin_AndroidNativeAppendUnsigned(record, sizeof(record), &used,
            (unsigned long)(uintptr_t)faultAddress, 16);
    if (used < sizeof(record)) record[used++] = '\\n';
    if (oaginAndroidNativeLogFd >= 0) (void)write(oaginAndroidNativeLogFd, record, used);
    (void)write(STDERR_FILENO, record, used);
}
#endif
/* OAGIN_ANDROID_NATIVE_LOG_HELPERS */
""",
        "OAGIN_ANDROID_NATIVE_LOG_HELPERS")
    once(sysmain, '\tConsoleLogAppend(msg);\n',
        '\tConsoleLogAppend(msg);\n#if defined(__ANDROID__)\n\tOagin_AndroidNativeLogConsole(msg);\n#endif\n/* OAGIN_ANDROID_NATIVE_CONSOLE_LOG */\n',
        "OAGIN_ANDROID_NATIVE_CONSOLE_LOG")
    once(sysmain, '\tCON_Init();\n\n\t// get the initial time base',
        '\tCON_Init();\n#if defined(__ANDROID__)\n\tCom_Printf("OAGIN_JK2MV_STARTUP: console-ready\\n");\n#endif\n/* OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE */\n\n\t// get the initial time base',
        "OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE")
    once(sysmain, '\tCom_Init(commandLine);\n\n\tif ( missingFuncs )',
        '\tCom_Init(commandLine);\n#if defined(__ANDROID__)\n\tCom_Printf("OAGIN_JK2MV_STARTUP: common-init-complete\\n");\n#endif\n/* OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON */\n\n\tif ( missingFuncs )',
        "OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON")

    inject(sysunix, '#include <signal.h>\n',
        '#if defined(__ANDROID__)\nextern "C" void Oagin_AndroidNativeLogInit(void);\nextern "C" void Oagin_AndroidNativeLogSignal(int signal, const void *faultAddress);\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_BRIDGE_DECLARATIONS */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_BRIDGE_DECLARATIONS")
    inject(sysunix, 'void Sys_PlatformInit( int argc, char *argv[] )\n{\n',
        '#if defined(__ANDROID__)\n\tOagin_AndroidNativeLogInit();\n#endif\n/* OAGIN_ANDROID_NATIVE_LOG_INIT */\n',
        "OAGIN_ANDROID_NATIVE_LOG_INIT")
    # Android app process does not start the desktop fork-based crash logger.
    once(sysunix,
        """\tint\t\tcrashfd[2];
\tpid_t\tcrashpid;

\tif (pipe(crashfd) == -1) {
\t\tperror("pipe()");
\t\tgoto skip_crash;
\t}

\tif ((crashpid = fork()) == -1) {
\t\tperror("fork()");
\t\tgoto skip_crash;
\t}

\tif (crashpid == 0) {
\t\tclose(crashfd[1]);
\t\tcrashlogfd = crashfd[0];
\t\tSys_CrashLogger(argc, argv);
\t} else {
\t\tclose(crashfd[0]);
\t\tcrashlogfd = crashfd[1];
\t}
skip_crash:
""",
        """#if !defined(__ANDROID__)
\tint\t\tcrashfd[2];
\tpid_t\tcrashpid;

\tif (pipe(crashfd) == -1) {
\t\tperror("pipe()");
\t\tgoto skip_crash;
\t}

\tif ((crashpid = fork()) == -1) {
\t\tperror("fork()");
\t\tgoto skip_crash;
\t}

\tif (crashpid == 0) {
\t\tclose(crashfd[1]);
\t\tcrashlogfd = crashfd[0];
\t\tSys_CrashLogger(argc, argv);
\t} else {
\t\tclose(crashfd[0]);
\t\tcrashlogfd = crashfd[1];
\t}
skip_crash:
#endif
/* OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER */
""",
        "OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER")

    once(sysunix, '\tucontext_t *ucontext = (ucontext_t *)context;\n',
        '#if !defined(__ANDROID__)\n\tucontext_t *ucontext = (ucontext_t *)context;\n#else\n\t(void)context;\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_CONTEXT_GUARD */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_CONTEXT_GUARD")
    once(sysunix, '\t\tbacktrace_t trace = { 0 };\n',
        '#if !defined(__ANDROID__)\n\t\tbacktrace_t trace = { 0 };\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_TRACE_GUARD */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_TRACE_GUARD")
    once(sysunix, '\t\tSys_CrashWrite(info, sizeof(*info));\n',
        '#if defined(__ANDROID__)\n/* OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN */\n\t\tOagin_AndroidNativeLogSignal(sig, info ? info->si_addr : NULL);\n#else\n\t\tSys_CrashWrite(info, sizeof(*info));\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN")
    once(sysunix, '\t\tclose(crashlogfd);\n',
        '\t\tclose(crashlogfd);\n#endif\n/* OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END */\n',
        "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END")
    # Android modules are preloaded by SDL/System.loadLibrary(). The Android
    # linker namespace may not resolve a bare SONAME with dlopen(), so try the
    # absolute extracted path from nativeLibraryDir before the SONAME fallback.
    # This is required for JK2MV's explicit mvOverride menu load as well as VMs.
    start = "void *Sys_LoadModuleLibrary("
    text = read(sysunix)
    a = text.find(start)
    b = text.find("\n}\n", a + len(start)) if a >= 0 else -1
    if a < 0 or b < 0: raise RuntimeError("Sys_LoadModuleLibrary body missing")
    body = text[a:b + 3]
    if "OAGIN_ANDROID_NATIVE_PORT_MODULE_PRIVATE_PATH" not in body:
        body = body.replace("\t\t\t\treturn NULL;",
            "#if !defined(__ANDROID__)\n\t\t\t\treturn NULL;\n#endif", 1)
        body = body.replace("\t\t\treturn NULL;",
            "#if !defined(__ANDROID__)\n\t\t\treturn NULL;\n#endif", 1)
        anchor = '\tdllEntry = (void (*)(intptr_t (*)(intptr_t,...))) dlsym(libHandle, "dllEntry");\n'
        fallback = """#if defined(__ANDROID__)
\tif (!libHandle) {
\t\tchar soname[MAX_QPATH];
\t\tCom_sprintf(soname, sizeof(soname), "lib%s", filename);
\t\tconst char *nativeDir = getenv("OAGIN_OPENJK_NATIVE_LIB_DIR");
\t\tif (nativeDir && nativeDir[0]) {
\t\t\tchar nativePath[MAX_OSPATH];
\t\t\tCom_sprintf(nativePath, sizeof(nativePath), "%s/%s", nativeDir, soname);
\t\t\tlibHandle = dlopen(nativePath, RTLD_NOW | RTLD_LOCAL);
\t\t\tif (!libHandle) {
\t\t\t\tCom_DPrintf("Loading Android native module %s failed: %s\\n", nativePath, dlerror());
\t\t\t}
\t\t}
\t\tif (!libHandle) {
\t\t\tlibHandle = dlopen(soname, RTLD_NOW | RTLD_LOCAL);
\t\t\tif (!libHandle) {
\t\t\t\tCom_DPrintf("Loading Android module SONAME %s failed: %s\\n", soname, dlerror());
\t\t\t}
\t\t}
\t}
\tif (!libHandle) return NULL;
#endif
\t/* OAGIN_ANDROID_NATIVE_PORT_MODULE_PRIVATE_PATH */
\t/* OAGIN_ANDROID_NATIVE_PORT_MODULE_SONAME */
"""
        if anchor not in body: raise RuntimeError("module loader dlsym anchor missing")
        body = body.replace(anchor, fallback + anchor, 1)
        write(sysunix, text[:a] + body + text[b + 3:])
    else:
        required_loader_fragments = (
            'getenv("OAGIN_OPENJK_NATIVE_LIB_DIR")',
            'dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)',
            'dlopen(soname, RTLD_NOW | RTLD_LOCAL)',
        )
        for fragment in required_loader_fragments:
            if fragment not in body:
                raise RuntimeError("Android module loader patch is incomplete: " + fragment)
        if body.index("dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)") > body.index("dlopen(soname, RTLD_NOW | RTLD_LOCAL)"):
            raise RuntimeError("Android module loader must try nativeLibraryDir before the SONAME fallback")

    # The desktop OpenGL/OpenAL/SDL dependency region stays intact for desktop.
    s = read(src)
    if "OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO" not in s:
        start, end = "\t# OpenGL\n", "\t# EAX\n"
        a = s.find(start)
        b = s.find(end, a + len(start)) if a >= 0 else -1
        if a < 0 or b < 0: raise RuntimeError("JK2MV graphics/audio CMake region missing")
        desktop = s[a:b]
        android = unmask("""\t# OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO
\tif(ANDROID)
\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} @{OAGIN_GL4ES_SOURCE_DIR}/include @{OAGIN_SDL2_SOURCE_DIR}/include)
\t\tset(MVMPLibraries @{MVMPLibraries} GL SDL2)
\telse()
""") + desktop + "\tendif()\n"
        write(src, s[:a] + android + s[b:])

    once(src,
        unmask("""\tif(WIN32)
\t\tadd_executable(@{MVMP} WIN32 @{MVMPFiles})
\telseif(APPLE AND NOT BuildPortableVersion)
"""),
        unmask("""# OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT
\tif(ANDROID)
\t\tadd_library(@{MVMP} SHARED @{MVMPFiles})
\telseif(WIN32)
\t\tadd_executable(@{MVMP} WIN32 @{MVMPFiles})
\telseif(APPLE AND NOT BuildPortableVersion)
"""),
        "OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT")
    inject(src,
        unmask("\ttarget_link_libraries(@{MVMP} @{MVMPLibraries} @{JPEG_LIBRARIES} @{PNG_LIBRARIES} @{MINIZIP_LIBRARIES} @{ZLIB_LIBRARIES})\n"),
        unmask("""\t# OAGIN_ANDROID_NATIVE_PORT_LINK
\tif(ANDROID)
\t\ttarget_link_libraries(@{MVMP} android log EGL GLESv1_CM GLESv2 dl m)
\tendif()
"""),
        "OAGIN_ANDROID_NATIVE_PORT_LINK")
    once(src,
        unmask("\tif(BuildMVSDK)\n\t\tadd_dependencies(@{MVMP} assetsmv2)\n\tendif()\n"),
        unmask("\tif(BuildMVSDK AND NOT ANDROID)\n\t\tadd_dependencies(@{MVMP} assetsmv2)\n\tendif()\n"),
        "OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY")
    # Android modules need lib-prefixed SONAMEs for the Java loader.
    for rel, target, marker in (
        ("src/mvsdk/code/game/CMakeLists.txt", "MVGAME", "OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX"),
        ("src/mvsdk/code/cgame/CMakeLists.txt", "MVCGAME", "OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX"),
        ("src/mvsdk/code/ui/CMakeLists.txt", "MVUI", "OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX"),
    ):
        p = root / rel
        old = unmask('if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(@{' + target + '} PROPERTIES PREFIX "")\nendif()\n')
        new = unmask('# ' + marker + '\nif(NOT MSVC AND NOT ANDROID)\n\t# Desktop modules are prefix-less; Android packages lib*.so.\n\tset_target_properties(@{' + target + '} PROPERTIES PREFIX "")\nendif()\n')
        once(p, old, new, marker)

    # The standalone JK2MV client has its own SDL resolver. OpenJK's shared
    # resolver does not participate in this separately linked SDL implementation.
    once(window,
        '#include "sdl_icon.h"\n',
        '#include "sdl_icon.h"\n#if defined(__ANDROID__)\n#include <dlfcn.h>\n#include <cstdlib>\n#endif\n/* OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE */\n',
        "OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE")
    once(window,
        """void *WIN_GL_GetProcAddress( const char *proc )
{
\treturn SDL_GL_GetProcAddress( proc );
}
""",
        """// OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER
void *WIN_GL_GetProcAddress( const char *proc )
{
#if defined(__ANDROID__)
\ttypedef void *(*OaginGL4ESGetProcAddress)(const char *);
\tstatic void *gl4esHandle = NULL;
\tstatic OaginGL4ESGetProcAddress gl4esGetProcAddress = NULL;
\tif (!gl4esHandle)
\t{
\t\tconst char *nativeDir = getenv("OAGIN_OPENJK_NATIVE_LIB_DIR");
\t\tif (nativeDir && nativeDir[0])
\t\t{
\t\t\tchar gl4esPath[MAX_OSPATH];
\t\t\tCom_sprintf(gl4esPath, sizeof(gl4esPath), "%s/libGL.so", nativeDir);
\t\t\t// OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST
\t\t\tgl4esHandle = dlopen(gl4esPath, RTLD_NOW | RTLD_LOCAL);
\t\t}
\t\tif (!gl4esHandle) gl4esHandle = dlopen("libGL.so", RTLD_NOW | RTLD_LOCAL);
\t\tif (gl4esHandle)
\t\t{
\t\t\tgl4esGetProcAddress = (OaginGL4ESGetProcAddress)dlsym(
\t\t\t\t\tgl4esHandle, "gl4es_GetProcAddress");
\t\t}
\t}
\tif (gl4esHandle)
\t{
\t\t// OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS
\t\tif (gl4esGetProcAddress)
\t\t{
\t\t\tvoid *symbol = gl4esGetProcAddress(proc);
\t\t\tif (symbol) return symbol;
\t\t}
\t\tvoid *symbol = dlsym(gl4esHandle, proc);
\t\tif (symbol) return symbol;
\t}
#endif
\treturn SDL_GL_GetProcAddress( proc );
}
""",
        "OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER")

    # The pinned JK2MV renderer independently treats this optional accelerator
    # as fatal. Keep desktop behavior, but disable both pointers on Android if
    # GL4ES cannot resolve the pair; its existing draw path checks qglLockArraysEXT.
    renderer_fallback_old = r"""			Com_Printf("...using GL_EXT_compiled_vertex_array\n");
			qglLockArraysEXT = (void (APIENTRY *)(int, int)) WIN_GL_GetProcAddress("glLockArraysEXT");
			qglUnlockArraysEXT = (void (APIENTRY *)(void)) WIN_GL_GetProcAddress("glUnlockArraysEXT");
			if (!qglLockArraysEXT || !qglUnlockArraysEXT) {
				Com_Error(ERR_FATAL, "bad getprocaddress");
			}"""
    renderer_fallback_new = r"""			qglLockArraysEXT = (void (APIENTRY *)(int, int)) WIN_GL_GetProcAddress("glLockArraysEXT");
			qglUnlockArraysEXT = (void (APIENTRY *)(void)) WIN_GL_GetProcAddress("glUnlockArraysEXT");
			if (!qglLockArraysEXT || !qglUnlockArraysEXT) {
#if defined(__ANDROID__)
				// OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK
				qglLockArraysEXT = NULL;
				qglUnlockArraysEXT = NULL;
				Com_Printf("...compiled vertex arrays unavailable; using legacy vertex submission\n");
#else
				Com_Error(ERR_FATAL, "bad getprocaddress");
#endif
			} else {
				Com_Printf("...using GL_EXT_compiled_vertex_array\n");
			}"""
    once(renderer, renderer_fallback_old, renderer_fallback_new,
         "OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK")

    # Android/GL4ES can expose ARB program entry points without the full
    # rectangle-texture + four-texture capability set required by Dynamic Glow.
    # These are optional post-processing programs; compiling them unconditionally
    # can trip the upstream assert(iErrPos == -1) and abort R_InitShaders.
    inject(shader_init, '#include "tr_local.h"\n',
        '\nextern bool g_bDynamicGlowSupported;\n/* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_DECL */\n',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_DECL")
    inject(shader_init, 'static void CreateInternalShaders( void ) {\n',
        '#if defined(__ANDROID__)\n\tif (!g_bDynamicGlowSupported) {\n\t\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_GLOW_SHADER_SKIP reason=required-renderer-extensions-unavailable\\n");\n\t}\n#endif\n/* OAGIN_JK2MV_GLOW_SHADER_SKIP_LOG */\n',
        "OAGIN_JK2MV_GLOW_SHADER_SKIP_LOG")
    once(shader_init,
        '\tif ( qglGenProgramsARB )\n\t{\n\t\tqglGenProgramsARB( 1, &tr.glowVShader );',
        '\tif ( g_bDynamicGlowSupported && qglGenProgramsARB ) /* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_VERTEX */\n\t{\n\t\tqglGenProgramsARB( 1, &tr.glowVShader );',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_VERTEX")
    once(shader_init,
        '\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );\n\t\tassert( iErrPos == -1 );',
        """\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );
#if defined(__ANDROID__)
\t\tif (iErrPos != -1) {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_SHADER_FALLBACK stage=vertex-program errorPosition=%d; disabling optional dynamic glow\\n", iErrPos);
\t\t\tqglDeleteProgramsARB(1, &tr.glowVShader);
\t\t\ttr.glowVShader = 0;
\t\t\tg_bDynamicGlowSupported = false;
\t\t\tri.Cvar_Set("r_DynamicGlow", "0");
\t\t} else {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_READY\\n");
\t\t}
#else
\t\tassert( iErrPos == -1 );
#endif
\t\t/* OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE */""",
        "OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE")
    once(shader_init,
        '\tif ( qglCombinerParameteriNV )',
        '\tif ( g_bDynamicGlowSupported && qglCombinerParameteriNV ) /* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_COMBINER */',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_COMBINER")
    once(shader_init,
        '\telse if ( qglGenProgramsARB )',
        '\telse if ( g_bDynamicGlowSupported && qglGenProgramsARB ) /* OAGIN_ANDROID_GLOW_CAPABILITY_GATE_FRAGMENT */',
        "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_FRAGMENT")
    once(shader_init,
        '\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );\n\t\tassert( iErrPos == -1 );',
        """\t\tqglGetIntegerv( GL_PROGRAM_ERROR_POSITION_ARB, &iErrPos );
#if defined(__ANDROID__)
\t\tif (iErrPos != -1) {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_SHADER_FALLBACK stage=fragment-program errorPosition=%d; disabling optional dynamic glow\\n", iErrPos);
\t\t\tqglDeleteProgramsARB(1, &tr.glowPShader);
\t\t\ttr.glowPShader = 0;
\t\t\tg_bDynamicGlowSupported = false;
\t\t\tri.Cvar_Set("r_DynamicGlow", "0");
\t\t} else {
\t\t\tCom_Printf("OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_READY\\n");
\t\t}
#else
\t\tassert( iErrPos == -1 );
#endif
\t\t/* OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE */""",
        "OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE")
    once(shader_init,
        '\tri.Printf( PRINT_ALL, "Initializing Shaders\\n" );',
        '\tri.Printf( PRINT_ALL, "Initializing Shaders\\n" );\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: begin\\n");\n#endif\n/* OAGIN_JK2MV_SHADER_INIT_PHASES */',
        "OAGIN_JK2MV_SHADER_INIT_PHASES")
    once(shader_init,
        '\tCreateInternalShaders();',
        '\tCreateInternalShaders();\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: internal-complete glowSupported=%d\\n", g_bDynamicGlowSupported ? 1 : 0);\n#endif\n/* OAGIN_JK2MV_SHADER_INTERNAL_COMPLETE */',
        "OAGIN_JK2MV_SHADER_INTERNAL_COMPLETE")
    once(shader_init,
        '\tScanAndLoadShaderFiles("shaders");',
        '\tScanAndLoadShaderFiles("shaders");\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: shader-files-complete\\n");\n#endif\n/* OAGIN_JK2MV_SHADER_FILES_COMPLETE */',
        "OAGIN_JK2MV_SHADER_FILES_COMPLETE")
    once(shader_init,
        '\tCreateExternalShaders();',
        '\tCreateExternalShaders();\n#if defined(__ANDROID__)\n\tri.Printf(PRINT_ALL, "OAGIN_JK2MV_SHADER_INIT: complete\\n");\n#endif\n/* OAGIN_JK2MV_SHADER_INIT_COMPLETE */',
        "OAGIN_JK2MV_SHADER_INIT_COMPLETE")

    # Android creates an ES 2.0 EGL surface. GL4ES supplies legacy GL entry points.
    once(window,
        """\t\t\tif ( windowDesc->gl.majorVersion )
\t\t\t{
\t\t\t\tint compactVersion = windowDesc->gl.majorVersion * 100 + windowDesc->gl.minorVersion * 10;

\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MAJOR_VERSION, windowDesc->gl.majorVersion );
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MINOR_VERSION, windowDesc->gl.minorVersion );

\t\t\t\tif ( windowDesc->gl.profile == GLPROFILE_ES || compactVersion >= 320 )
\t\t\t\t{
\t\t\t\t\tint profile;
\t\t\t\t\tswitch ( windowDesc->gl.profile )
\t\t\t\t\t{
\t\t\t\t\tdefault:
\t\t\t\t\tcase GLPROFILE_COMPATIBILITY:
\t\t\t\t\t\tprofile = SDL_GL_CONTEXT_PROFILE_COMPATIBILITY;
\t\t\t\t\t\tbreak;

\t\t\t\t\tcase GLPROFILE_CORE:
\t\t\t\t\t\tprofile = SDL_GL_CONTEXT_PROFILE_CORE;
\t\t\t\t\t\tbreak;

\t\t\t\t\tcase GLPROFILE_ES:
\t\t\t\t\t\tprofile = SDL_GL_CONTEXT_PROFILE_ES;
\t\t\t\t\t\tbreak;
\t\t\t\t\t}

\t\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_PROFILE_MASK, profile );
\t\t\t\t}
\t\t\t}
""",
        """#if defined(__ANDROID__)
\t\t\t/* OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT */
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
#else
\t\t\tif ( windowDesc->gl.majorVersion )
\t\t\t{
\t\t\t\tint compactVersion = windowDesc->gl.majorVersion * 100 + windowDesc->gl.minorVersion * 10;
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MAJOR_VERSION, windowDesc->gl.majorVersion );
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MINOR_VERSION, windowDesc->gl.minorVersion );
\t\t\t\tif ( windowDesc->gl.profile == GLPROFILE_ES || compactVersion >= 320 )
\t\t\t\t{
\t\t\t\t\tint profile;
\t\t\t\t\tswitch ( windowDesc->gl.profile )
\t\t\t\t\t{
\t\t\t\t\tdefault: profile = SDL_GL_CONTEXT_PROFILE_COMPATIBILITY; break;
\t\t\t\t\tcase GLPROFILE_CORE: profile = SDL_GL_CONTEXT_PROFILE_CORE; break;
\t\t\t\t\tcase GLPROFILE_ES: profile = SDL_GL_CONTEXT_PROFILE_ES; break;
\t\t\t\t\t}
\t\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_PROFILE_MASK, profile );
\t\t\t\t}
\t\t\t}
#endif
""",
        "OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT")

    # Use bundled image/compression dependencies for Android cross compilation.
    s = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS" not in s:
        anchor = unmask('\toption(UseInternalMiniZip "Whether to use the included minizip instead of a locally installed one" @{UseInternalMiniZipDefault})\n')
        if anchor not in s: raise RuntimeError("bundled dependency option anchor missing")
        s = s.replace(anchor, anchor + """
if(ANDROID)
  set(UseInternalPNG ON CACHE BOOL "" FORCE)
  set(UseInternalJPEG ON CACHE BOOL "" FORCE)
  set(UseInternalZLIB ON CACHE BOOL "" FORCE)
  set(UseInternalMiniZip ON CACHE BOOL "" FORCE)
endif()
# OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS
""", 1)
        write(cm, s)

    checks = [
        (cm, ["OAGIN_ANDROID_NATIVE_PORT_ROOT", "OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS",
              "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT"]),
        (src, ["OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO", "OAGIN_ANDROID_NATIVE_PORT_LINK",
               "OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT"]),
        (src, ["OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY",
               "OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX"]),
        (minizip, ["OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE"]),
        (mongoose, ["OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE"]),
        (jpeg, ["OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE"]),
        (png, ["OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE"]),
        (zlib, ["OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE"]),
        (root / "src/mvsdk/code/game/CMakeLists.txt", ["OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX"]),
        (root / "src/mvsdk/code/cgame/CMakeLists.txt", ["OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX"]),
        (root / "src/mvsdk/code/ui/CMakeLists.txt", ["OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX"]),
        (sdk, ["OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM",
               "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT"]),
        (sysmain, ["OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN",
                   "OAGIN_ANDROID_NATIVE_STARTUP_LOGGING_INCLUDE",
                   "OAGIN_ANDROID_NATIVE_LOG_HELPERS",
                   "OAGIN_ANDROID_NATIVE_CONSOLE_LOG",
                   "OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE",
                   "OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON"]),
        (sysunix, ["OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER",
                   "OAGIN_ANDROID_NATIVE_PORT_MODULE_SONAME",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_BRIDGE_DECLARATIONS",
                   "OAGIN_ANDROID_NATIVE_LOG_INIT",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_CONTEXT_GUARD",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_TRACE_GUARD",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN",
                   "OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END"]),
        (window, ["OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT",
                  "OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE",
                  "OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER",
                  "OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST",
                  "OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS"]),
        (renderer, ["OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK"]),
        (shader_init, ["OAGIN_ANDROID_GLOW_CAPABILITY_GATE_DECL",
                       "OAGIN_JK2MV_GLOW_SHADER_SKIP_LOG",
                       "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_VERTEX",
                       "OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE",
                       "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_COMBINER",
                       "OAGIN_ANDROID_GLOW_CAPABILITY_GATE_FRAGMENT",
                       "OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE",
                       "OAGIN_JK2MV_SHADER_INIT_PHASES",
                       "OAGIN_JK2MV_SHADER_INTERNAL_COMPLETE",
                       "OAGIN_JK2MV_SHADER_FILES_COMPLETE",
                       "OAGIN_JK2MV_SHADER_INIT_COMPLETE"]),
        (sound, ["OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO"]),
        (snd_dma, ["OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO_FALLBACK"]),
        (mp3_towave, ["OAGIN_ANDROID_NATIVE_PORT_NO_OSS"]),
    ]
    for path, markers in checks:
        text = read(path)
        for marker in markers:
            if marker not in text: raise RuntimeError(f"patch verification failed ({marker}): {path}")
    print("PASS: JK2MV Android patch applied (SDL2, GLES2, GL4ES proc lookup, capability-gated nonfatal glow shaders, OAgin native diagnostics, native modules, SDL audio, 16 KB alignment).")

if __name__ == "__main__":
    main()
