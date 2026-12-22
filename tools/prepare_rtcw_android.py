#!/usr/bin/env python3
"""Prepare the pinned 3DRTCW/iortcw Android single-player source for OAgin."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RTCW_COMMIT = "a96888bbd3c1ac42e7300d2526c4f71194371ed2"
IORTCW_COMMIT = "438e7d413b5f7277187c35b032eb0ef9093ae778"
SDL_COMMIT = "0aef2c3612294b8ed4fb9626b8426f4c9c835c6d"
GL4ES_COMMIT = "a025615bc79ac43ec911dced8fe5b8eb45a0b72d"
MARKER = "OAGIN_RTCW_TARGET_NAMES"


def run(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(args, cwd=cwd, check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return result.stdout.strip()


def replace_once(path: Path, old: str, new: str, marker: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        return
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one {marker} anchor in {path}, found {count}.")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def patch_cmake(source_root: Path) -> None:
    cmake = source_root / "app/app/jni/CMakeLists.txt"
    text = cmake.read_text(encoding="utf-8")
    if MARKER not in text:
        old = 'add_subdirectory(${ROOT}/engine/gl4es ${CMAKE_BINARY_DIR}/gl4es)\n\n'
        new = (
            'add_subdirectory(${ROOT}/engine/gl4es ${CMAKE_BINARY_DIR}/gl4es)\n'
            '# OAGIN_RTCW_TARGET_NAMES\n'
            'set(APK_LIBDIR "${CMAKE_LIBRARY_OUTPUT_DIRECTORY}")\n'
            'if(NOT APK_LIBDIR)\n'
            '  set(APK_LIBDIR "${CMAKE_BINARY_DIR}/oagin-native-libs")\n'
            '  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${APK_LIBDIR}")\n'
            'endif()\n'
            'set_target_properties(SDL2 PROPERTIES OUTPUT_NAME RTCWSL PREFIX "lib" SUFFIX ".so" LIBRARY_OUTPUT_DIRECTORY "${APK_LIBDIR}")\n'
            'set_target_properties(GL PROPERTIES OUTPUT_NAME RTCWGL PREFIX "lib" SUFFIX ".so" VERSION "" SOVERSION "" LIBRARY_OUTPUT_DIRECTORY "${APK_LIBDIR}")\n\n'
        )
        if text.count(old) != 1:
            raise SystemExit(f"RTCW CMake GL4ES anchor changed: {cmake}")
        text = text.replace(old, new, 1)

        old = 'target_compile_definitions(main PRIVATE\n'
        new = (
            'set_target_properties(main PROPERTIES OUTPUT_NAME RTCWMain PREFIX "lib" SUFFIX ".so" LIBRARY_OUTPUT_DIRECTORY "${APK_LIBDIR}")\n'
            'target_compile_definitions(main PRIVATE\n'
        )
        if text.count(old) != 1:
            raise SystemExit(f"RTCW main target anchor changed: {cmake}")
        text = text.replace(old, new, 1)

        old = '    add_library(${name} SHARED ${SRC} ${RT}/qcommon/q_math.c ${RT}/qcommon/q_shared.c)\n'
        new = (
            old +
            '    if("${name}" STREQUAL "cgame")\n'
            '        set(_oagin_module_name RTCWCG)\n'
            '    elseif("${name}" STREQUAL "qagame")\n'
            '        set(_oagin_module_name RTCWQG)\n'
            '    elseif("${name}" STREQUAL "ui")\n'
            '        set(_oagin_module_name RTCWUI)\n'
            '    else()\n'
            '        message(FATAL_ERROR "Unexpected RTCW native game module: ${name}")\n'
            '    endif()\n'
            '    set_target_properties(${name} PROPERTIES OUTPUT_NAME "${_oagin_module_name}" PREFIX "lib" SUFFIX ".so" LIBRARY_OUTPUT_DIRECTORY "${APK_LIBDIR}")\n'
        )
        if text.count(old) != 1:
            raise SystemExit(f"RTCW game-module target anchor changed: {cmake}")
        text = text.replace(old, new, 1)
        cmake.write_text(text, encoding="utf-8")

    check = cmake.read_text(encoding="utf-8")
    required = ("OUTPUT_NAME RTCWSL", "OUTPUT_NAME RTCWGL", "OUTPUT_NAME RTCWMain",
                "RTCWCG", "RTCWQG", "RTCWUI", "LIBRARY_OUTPUT_DIRECTORY")
    missing = [value for value in required if value not in check]
    if missing:
        raise SystemExit("RTCW CMake namespace preflight failed: " + ", ".join(missing))


def patch_android_paths(source_root: Path) -> None:
    sys_main = source_root / "engine/iortcw/SP/code/sys/sys_main.c"
    text = sys_main.read_text(encoding="utf-8")
    marker = "OAGIN_RTCW_PRIVATE_PATHS"
    if marker not in text:
        anchor = "// Game files live in Android/data/"
        pos = text.find(anchor)
        if pos < 0:
            raise SystemExit(f"RTCW Android external-path block was not found: {sys_main}")
        start = text.rfind("#ifdef __ANDROID__", 0, pos)
        end = text.find("#endif", pos)
        if start < 0 or end < 0:
            raise SystemExit("Could not isolate the RTCW Android external-path block safely.")
        end += len("#endif")
        replacement = (
            "#ifdef __ANDROID__\n"
            "\t/* OAGIN_RTCW_PRIVATE_PATHS: fs_basepath/fs_homepath arrive as validated argv. */\n"
            "\tQ_strcat( commandLine, sizeof( commandLine ),\n"
            "\t\t\"+set r_fullscreen 1 +set r_mode -2 +set s_useOpenAL 0 +set in_joystick 1 \" );\n"
            "#endif"
        )
        text = text[:start] + replacement + text[end:]
        sys_main.write_text(text, encoding="utf-8")
    updated = sys_main.read_text(encoding="utf-8")
    if "SDL_AndroidGetExternalStoragePath" in updated or marker not in updated:
        raise SystemExit("RTCW private-path patch left an external-storage dependency in sys_main.c.")



def patch_android_runtime_hunks(source_root: Path) -> None:
    """Apply the non-conflicting 0002 Android log/signal hunks around OAgin's private-path override."""
    sys_main = source_root / "engine/iortcw/SP/code/sys/sys_main.c"
    text = sys_main.read_text(encoding="utf-8")

    if "#\tinclude <android/log.h>" not in text:
        anchor = '#include "sys_local.h"\n'
        if text.count(anchor) != 1:
            raise SystemExit(f"RTCW Android system include anchor changed: {sys_main}")
        text = text.replace(
            anchor,
            anchor + "#ifdef __ANDROID__\n#\tinclude <android/log.h>\n#\tinclude <unistd.h>\n#endif\n",
            1,
        )
    elif "#\tinclude <unistd.h>" not in text:
        anchor = "#\tinclude <android/log.h>\n"
        if text.count(anchor) != 1:
            raise SystemExit(f"RTCW Android POSIX include anchor changed: {sys_main}")
        text = text.replace(anchor, anchor + "#\tinclude <unistd.h>\n", 1)

    if "__android_log_write( ANDROID_LOG_INFO, \"rtcw\", msg );" not in text:
        anchor = "\tCON_LogWrite( msg );"
        if text.count(anchor) != 1:
            raise SystemExit(f"RTCW Sys_Print Android log anchor changed: {sys_main}")
        text = text.replace(
            anchor,
            "#ifdef __ANDROID__\n"
            "\t__android_log_write( ANDROID_LOG_INFO, \"rtcw\", msg );\n"
            "#endif\n" + anchor,
            1,
        )

    signal_block = (
        "\tsignal( SIGILL, Sys_SigHandler );\n"
        "\tsignal( SIGFPE, Sys_SigHandler );\n"
        "\tsignal( SIGSEGV, Sys_SigHandler );"
    )
    guarded_signal_block = (
        "#ifndef __ANDROID__\n"
        "\t// on Android keep the default handlers so crashes produce a tombstone with a backtrace\n"
        + signal_block + "\n"
        "#endif"
    )
    if guarded_signal_block not in text:
        count = text.count(signal_block)
        if count == 1:
            text = text.replace(signal_block, guarded_signal_block, 1)
        elif count != 0:
            raise SystemExit(f"RTCW signal-handler block is ambiguous: {sys_main}")

    sys_main.write_text(text, encoding="utf-8")
    updated = sys_main.read_text(encoding="utf-8")
    required = (
        "#\tinclude <android/log.h>",
        "#\tinclude <unistd.h>",
        "__android_log_write( ANDROID_LOG_INFO, \"rtcw\", msg );",
        "#ifndef __ANDROID__",
        "OAGIN_RTCW_PRIVATE_PATHS",
    )
    missing = [value for value in required if value not in updated]
    if missing:
        raise SystemExit("RTCW Android host compatibility patches are incomplete: " + ", ".join(missing))


def patch_core_native_module_directory(source_root: Path) -> None:
    """Load the Android VM game modules only from the verified app-private Core directory."""
    sys_main = source_root / "engine/iortcw/SP/code/sys/sys_main.c"
    text = sys_main.read_text(encoding="utf-8")
    marker = "OAGIN_RTCW_CORE_DIRECTORY"
    if marker not in text:
        start = text.find("void *Sys_LoadGameDll(")
        end = text.find("\n}", start)
        if start < 0 or end < 0:
            raise SystemExit(f"RTCW native module loader function was not found: {sys_main}")
        block = text[start:end]
        old = "\tlibHandle = Sys_LoadLibrary(name);"
        replacement = (
            "#ifdef __ANDROID__\n"
            "\t/* OAGIN_RTCW_CORE_DIRECTORY: load VM modules from the installed, verified Core. */\n"
            "\t{\n"
            "\t\tconst char *coreDirectory = Cvar_VariableString(\"oagin_core_dir\");\n"
            "\t\tchar coreLibrary[MAX_OSPATH];\n"
            "\t\tint pathLength;\n"
            "\t\tif(!coreDirectory || !coreDirectory[0]\n"
            "\t\t\t\t|| (Q_stricmp(name, \"libRTCWCG.so\")\n"
            "\t\t\t\t\t&& Q_stricmp(name, \"libRTCWQG.so\")\n"
            "\t\t\t\t\t&& Q_stricmp(name, \"libRTCWUI.so\")))\n"
            "\t\t{\n"
            "\t\t\tCom_Printf(\"Refusing to load an unknown RTCW Core module: %s\\n\", name);\n"
            "\t\t\treturn NULL;\n"
            "\t\t}\n"
            "\t\tpathLength = Com_sprintf(coreLibrary, sizeof(coreLibrary), \"%s/%s\", coreDirectory, name);\n"
            "\t\tif(pathLength <= 0 || pathLength >= (int)sizeof(coreLibrary))\n"
            "\t\t{\n"
            "\t\t\tCom_Printf(\"RTCW Core module path is invalid or too long.\\n\");\n"
            "\t\t\treturn NULL;\n"
            "\t\t}\n"
            "\t\tlibHandle = Sys_LoadLibrary(coreLibrary);\n"
            "\t}\n"
            "#else\n"
            "\tlibHandle = Sys_LoadLibrary(name);\n"
            "#endif"
        )
        if block.count(old) != 1:
            raise SystemExit(f"Expected one Sys_LoadLibrary(name) call in Sys_LoadGameDll: {sys_main}")
        block = block.replace(old, replacement, 1)
        text = text[:start] + block + text[end:]
        sys_main.write_text(text, encoding="utf-8")
    updated = sys_main.read_text(encoding="utf-8")
    for required in (marker, "oagin_core_dir", "libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so"):
        if required not in updated:
            raise SystemExit(f"RTCW Core native module directory patch is incomplete: {required}")



def patch_android_gamepad_input(source_root: Path) -> None:
    """Apply the Android game-controller selection and text-input hunks independently."""
    input_file = source_root / "engine/iortcw/SP/code/sdl/sdl_input.c"
    text = input_file.read_text(encoding="utf-8")

    def replace_hunk(old: str, new: str, description: str, already_applied: str = "") -> None:
        nonlocal text
        if new in text or (already_applied and already_applied in text):
            return
        count = text.count(old)
        if count != 1:
            raise SystemExit(
                f"RTCW Android input hunk {description!r} is neither original nor fully applied "
                f"in {input_file} (matches={count})."
            )
        text = text.replace(old, new, 1)

    replace_hunk(
        r"""	int total = 0;
	char buf[16384] = "";""",
        r"""	int total = 0;
	int joyIndex;
	char buf[16384] = "";""",
        "game-controller index",
    )
    replace_hunk(
        r"""		Q_strcat(buf, sizeof(buf), SDL_JoystickNameForIndex(i));
		Q_strcat(buf, sizeof(buf), "\n");""",
        r"""		Q_strcat(buf, sizeof(buf), SDL_JoystickNameForIndex(i));
		Q_strcat(buf, sizeof(buf), "\n");
		Com_Printf("Joystick %d: %s%s\n", i, SDL_JoystickNameForIndex(i), SDL_IsGameController(i) ? " (game controller)" : "");""",
        "joystick inventory logging",
    )
    old_open = r"""	stick = SDL_JoystickOpen( in_joystickNo->integer );

	if (stick == NULL) {
		Com_DPrintf( "No joystick opened: %s\n", SDL_GetError() );
		return;
	}

	if (SDL_IsGameController(in_joystickNo->integer))
		gamepad = SDL_GameControllerOpen(in_joystickNo->integer);

	Com_DPrintf( "Joystick %d opened\n", in_joystickNo->integer );
	Com_DPrintf( "Name:       %s\n", SDL_JoystickNameForIndex(in_joystickNo->integer) );
	Com_DPrintf( "Axes:       %d\n", SDL_JoystickNumAxes(stick) );
	Com_DPrintf( "Hats:       %d\n", SDL_JoystickNumHats(stick) );
	Com_DPrintf( "Buttons:    %d\n", SDL_JoystickNumButtons(stick) );
	Com_DPrintf( "Balls:      %d\n", SDL_JoystickNumBalls(stick) );
	Com_DPrintf( "Use Analog: %s\n", in_joystickUseAnalog->integer ? "Yes" : "No" );
	Com_DPrintf( "Is gamepad: %s\n", gamepad ? "Yes" : "No" );"""
    new_open = r"""	/* OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION */
	// Android lists virtual devices (vendor uinput, accelerometer) before real pads: unless the selected
	// device is a game controller, use the first one that is
	joyIndex = in_joystickNo->integer;
	if (!SDL_IsGameController(joyIndex))
	{
		for (i = 0; i < total; i++)
		{
			if (SDL_IsGameController(i))
			{
				joyIndex = i;
				break;
			}
		}
	}

	stick = SDL_JoystickOpen( joyIndex );

	if (stick == NULL) {
		Com_DPrintf( "No joystick opened: %s\n", SDL_GetError() );
		return;
	}

	if (SDL_IsGameController(joyIndex))
		gamepad = SDL_GameControllerOpen(joyIndex);

	Com_Printf( "Joystick %d opened\n", joyIndex );
	Com_Printf( "Name:       %s\n", SDL_JoystickNameForIndex(joyIndex) );
	Com_Printf( "Axes:       %d\n", SDL_JoystickNumAxes(stick) );
	Com_Printf( "Hats:       %d\n", SDL_JoystickNumHats(stick) );
	Com_Printf( "Buttons:    %d\n", SDL_JoystickNumButtons(stick) );
	Com_Printf( "Balls:      %d\n", SDL_JoystickNumBalls(stick) );
	Com_Printf( "Use Analog: %s\n", in_joystickUseAnalog->integer ? "Yes" : "No" );
	Com_Printf( "Is gamepad: %s\n", gamepad ? "Yes" : "No" );"""
    replace_hunk(
        old_open, new_open, "virtual-joystick-safe gamepad selection",
        "joyIndex = in_joystickNo->integer;",
    )

    replace_hunk(
        r"""	IN_ProcessEvents( );""",
        r"""#ifdef __ANDROID__
	/* OAGIN_RTCW_ANDROID_GAMEPAD_TEXT_INPUT */
	{
		qboolean wantText = ( Key_GetCatcher( ) & ( KEYCATCH_CONSOLE | KEYCATCH_MESSAGE ) ) != 0;
		if( wantText != ( SDL_IsTextInputActive( ) != SDL_FALSE ) )
		{
			if( wantText )
				SDL_StartTextInput( );
			else
				SDL_StopTextInput( );
		}
	}
#endif

	IN_ProcessEvents( );""",
        "console/chat-only soft keyboard",
        "SDL_IsTextInputActive( )",
    )
    # The IN_Frame console/chat block above also contains SDL_StartTextInput().
    # Restrict this final hunk to IN_Init() so it cannot match the runtime call.
    init_signature = "void IN_Init( void *windowData )"
    init_start = text.find(init_signature)
    init_end = text.find("\n}", init_start)
    if init_start < 0 or init_end < 0:
        raise SystemExit(f"RTCW IN_Init function boundaries changed in {input_file}.")
    init_block = text[init_start:init_end]
    old_init = r"""	SDL_StartTextInput( );"""
    new_init = r"""#ifndef __ANDROID__
	SDL_StartTextInput( );
#else
	// on Android the soft keyboard is only wanted for the console / chat (see IN_Frame)
#endif"""
    # The touch patcher deliberately expands this block after the soft-keyboard patch.
    # Its stable marker also proves that the original IN_Init() wrapper is already present.
    if new_init not in init_block and "OAGIN_RTCW_ANDROID_TOUCH_INPUT" not in init_block:
        count = init_block.count(old_init)
        if count != 1:
            raise SystemExit(
                f"RTCW Android soft-keyboard initialization hunk is neither original nor applied "
                f"inside IN_Init() in {input_file} (matches={count})."
            )
        init_block = init_block.replace(old_init, new_init, 1)
        text = text[:init_start] + init_block + text[init_end:]

    input_file.write_text(text, encoding="utf-8")
    updated = input_file.read_text(encoding="utf-8")
    required = (
        "OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION",
        "OAGIN_RTCW_ANDROID_GAMEPAD_TEXT_INPUT",
        "SDL_IsGameController(joyIndex)",
        "SDL_GameControllerOpen(joyIndex)",
        "SDL_IsTextInputActive( )",
        "KEYCATCH_CONSOLE | KEYCATCH_MESSAGE",
    )
    missing = [value for value in required if value not in updated]
    if missing:
        raise SystemExit("RTCW Android input compatibility patch is incomplete: " + ", ".join(missing))


def patch_android_gamepad_menu(source_root: Path) -> None:
    """Apply 3DRTCW 0007 gamepad-to-menu mapping and configurable analog curve."""
    input_file = source_root / "engine/iortcw/SP/code/sdl/sdl_input.c"
    text = input_file.read_text(encoding="utf-8")
    marker = "OAGIN_RTCW_ANDROID_GAMEPAD_MENU"

    def replace_once(old: str, new: str, description: str, already_applied: str = "") -> None:
        nonlocal text
        if new in text or (already_applied and already_applied in text):
            return
        count = text.count(old)
        if count != 1:
            raise SystemExit(
                f"RTCW gamepad-menu hunk {description!r} is neither original nor fully applied "
                f"in {input_file} (matches={count})."
            )
        text = text.replace(old, new, 1)

    helper_anchor = "static qboolean KeyToAxisAndSign(int keynum, int *outAxis, int *outSign)\\n{"
    helper = r"""// OAGIN_RTCW_ANDROID_GAMEPAD_MENU: route physical pad keys to the active UI.
 // While a menu is open the UI receives keyboard keys; key-up uses the key sent on key-down.
static cvar_t *in_joystickCurve;

static qboolean IN_PadInMenu( void )
{
    return ( Key_GetCatcher( ) & KEYCATCH_UI ) && !( Key_GetCatcher( ) & KEYCATCH_CONSOLE );
}

static int IN_PadMenuKey( int key )
{
    switch( key )
    {
        case K_PAD0_A:                return K_ENTER;
        case K_PAD0_B:
        case K_PAD0_START:            return K_ESCAPE;
        case K_PAD0_DPAD_UP:
        case K_PAD0_LEFTSTICK_UP:     return K_UPARROW;
        case K_PAD0_DPAD_DOWN:
        case K_PAD0_LEFTSTICK_DOWN:   return K_DOWNARROW;
        case K_PAD0_DPAD_LEFT:
        case K_PAD0_LEFTSTICK_LEFT:   return K_LEFTARROW;
        case K_PAD0_DPAD_RIGHT:
        case K_PAD0_LEFTSTICK_RIGHT:  return K_RIGHTARROW;
        case K_PAD0_LEFTSHOULDER:     return K_PGUP;
        case K_PAD0_RIGHTSHOULDER:    return K_PGDN;
    }
    return 0;
}

static void IN_PadKey( int key, qboolean down )
{
    static int sent[64];
    int idx = key - K_PAD0_A;
    int out = key;

    if( idx >= 0 && idx < 64 )
    {
        if( down )
        {
            int m = IN_PadInMenu( ) ? IN_PadMenuKey( key ) : 0;
            sent[idx] = m ? m : key;
        }
        out = sent[idx] ? sent[idx] : key;
        if( !down )
            sent[idx] = 0;
    }

    Com_QueueEvent( in_eventTime, SE_KEY, out, down, 0, NULL );
}

"""
    if marker not in text:
        if text.count(helper_anchor) != 1:
            raise SystemExit(
                f"RTCW gamepad-menu helper anchor is not unique in {input_file}."
            )
        text = text.replace(helper_anchor, helper + helper_anchor, 1)

    replace_once(
        "\tif (!keynum)\\n\t\treturn qfalse;",
        "\tif (!keynum || IN_PadInMenu( ))\\n\t\treturn qfalse;",
        "disable analog binding translation while menus are open",
        "if (!keynum || IN_PadInMenu( ))",
    )

    button_hunks = (
        (
            "Com_QueueEvent(in_eventTime, SE_KEY, K_PAD0_MISC1 + i - SDL_CONTROLLER_BUTTON_MISC1, pressed, 0, NULL);",
            "IN_PadKey(K_PAD0_MISC1 + i - SDL_CONTROLLER_BUTTON_MISC1, pressed);",
            "extended controller buttons",
        ),
        (
            "Com_QueueEvent(in_eventTime, SE_KEY, K_PAD0_A + i, pressed, 0, NULL);",
            "IN_PadKey(K_PAD0_A + i, pressed);",
            "standard controller buttons",
        ),
    )
    for old, new, description in button_hunks:
        replace_once(old, new, description, new)

    replace_once(
        "\t\tif (f < 0.0f)\\n\t\t\tf = 0.0f;",
        "\t\tif (f < 0.0f)\\n\t\t\tf = 0.0f;\\n\t\telse if (in_joystickCurve->value != 1.0f)\\n\t\t\tf = powf(f, in_joystickCurve->value);",
        "configurable gamepad analog response curve",
        "powf(f, in_joystickCurve->value)",
    )

    axis_hunks = (
        ("Com_QueueEvent(in_eventTime, SE_KEY, posKey, qfalse, 0, NULL);",
         "IN_PadKey(posKey, qfalse);", "positive axis key release"),
        ("Com_QueueEvent(in_eventTime, SE_KEY, negKey, qfalse, 0, NULL);",
         "IN_PadKey(negKey, qfalse);", "negative axis key release"),
        ("Com_QueueEvent(in_eventTime, SE_KEY, posKey, qtrue, 0, NULL);",
         "IN_PadKey(posKey, qtrue);", "positive axis key press"),
        ("Com_QueueEvent(in_eventTime, SE_KEY, negKey, qtrue, 0, NULL);",
         "IN_PadKey(negKey, qtrue);", "negative axis key press"),
    )
    for old, new, description in axis_hunks:
        replace_once(old, new, description, new)

    curve_cvar = 'in_joystickCurve = Cvar_Get( "joy_curve", "1.5", CVAR_ARCHIVE );'
    replace_once(
        'in_joystickThreshold = Cvar_Get( "joy_threshold", "0.15", CVAR_ARCHIVE );',
        'in_joystickThreshold = Cvar_Get( "joy_threshold", "0.15", CVAR_ARCHIVE );\\n'
        + '\t' + curve_cvar,
        "joy_curve cvar registration",
        curve_cvar,
    )

    if "#include <math.h>" not in text:
        replace_once(
            "#include <stdlib.h>",
            "#include <stdlib.h>\\n#include <math.h>",
            "explicit declaration for powf",
        )

    input_file.write_text(text, encoding="utf-8")
    updated = input_file.read_text(encoding="utf-8")
    required = (
        marker,
        "static cvar_t *in_joystickCurve;",
        "IN_PadInMenu( )",
        "IN_PadMenuKey( key )",
        "IN_PadKey(K_PAD0_A + i, pressed);",
        "powf(f, in_joystickCurve->value)",
        curve_cvar,
        "return K_ENTER;",
        "return K_ESCAPE;",
        "return K_UPARROW;",
        "return K_DOWNARROW;",
        "return K_LEFTARROW;",
        "return K_RIGHTARROW;",
        "return K_PGUP;",
        "return K_PGDN;",
    )
    missing = [value for value in required if value not in updated]
    if missing:
        raise SystemExit("RTCW Android gamepad-menu patch is incomplete: " + ", ".join(missing))
    forbidden = (
        "Com_QueueEvent(in_eventTime, SE_KEY, K_PAD0_A + i, pressed, 0, NULL);",
        "Com_QueueEvent(in_eventTime, SE_KEY, posKey, qfalse, 0, NULL);",
        "Com_QueueEvent(in_eventTime, SE_KEY, negKey, qfalse, 0, NULL);",
    )
    remaining = [value for value in forbidden if value in updated]
    if remaining:
        raise SystemExit("RTCW direct gamepad key event bypass remains: " + ", ".join(remaining))


def patch_android_touch_input(source_root: Path) -> None:
    """Apply the 3DRTCW touch-event, touch lifecycle and SDL no-mouse-emulation hunks."""
    input_file = source_root / "engine/iortcw/SP/code/sdl/sdl_input.c"
    text = input_file.read_text(encoding="utf-8")

    def replace_once(old: str, new: str, description: str, already_applied: str = "") -> None:
        nonlocal text
        if new in text or (already_applied and already_applied in text):
            return
        count = text.count(old)
        if count != 1:
            raise SystemExit(
                f"RTCW touch hunk {description!r} is neither original nor fully applied "
                f"in {input_file} (matches={count})."
            )
        text = text.replace(old, new, 1)

    finger_cases = r"""			case SDL_FINGERDOWN:
			case SDL_FINGERMOTION:
			case SDL_FINGERUP:
				CL_TouchEvent( e.type == SDL_FINGERDOWN ? 0 : e.type == SDL_FINGERMOTION ? 1 : 2,
					(long long)e.tfinger.fingerId, e.tfinger.x, e.tfinger.y );
				break;

			case SDL_MOUSEBUTTONDOWN:"""
    replace_once(
        "			case SDL_MOUSEBUTTONDOWN:",
        finger_cases,
        "SDL finger down/motion/up events",
        "CL_TouchEvent( e.type == SDL_FINGERDOWN",
    )

    frame_signature = "void IN_Frame( void )"
    frame_start = text.find(frame_signature)
    frame_end = text.find("\n}", frame_start)
    if frame_start < 0 or frame_end < 0:
        raise SystemExit(f"RTCW IN_Frame function boundaries changed in {input_file}.")
    frame_block = text[frame_start:frame_end]
    old_frame = "	IN_ProcessEvents( );"
    new_frame = (
        "	IN_ProcessEvents( );\n"
        "	cl_gamepadPresent = ( gamepad != NULL );\n"
        "	CL_TouchFrame( );"
    )
    if new_frame not in frame_block and "CL_TouchFrame( );" not in frame_block:
        count = frame_block.count(old_frame)
        if count != 1:
            raise SystemExit(
                f"RTCW touch frame lifecycle hunk is neither original nor fully applied "
                f"inside IN_Frame() in {input_file} (matches={count})."
            )
        frame_block = frame_block.replace(old_frame, new_frame, 1)
        text = text[:frame_start] + frame_block + text[frame_end:]

    init_signature = "void IN_Init( void *windowData )"
    init_start = text.find(init_signature)
    init_end = text.find("\n}", init_start)
    if init_start < 0 or init_end < 0:
        raise SystemExit(f"RTCW IN_Init function boundaries changed in {input_file}.")
    init_block = text[init_start:init_end]
    old_init = r"""#ifndef __ANDROID__
	SDL_StartTextInput( );
#else
	// on Android the soft keyboard is only wanted for the console / chat (see IN_Frame)
#endif"""
    new_init = r"""#ifndef __ANDROID__
	SDL_StartTextInput( );
#else
	// on Android the soft keyboard is only wanted for the console / chat (see IN_Frame);
	// touches are handled as fingers (cl_touch.c), not as an emulated mouse
	/* OAGIN_RTCW_ANDROID_TOUCH_INPUT */
	SDL_SetHint( SDL_HINT_TOUCH_MOUSE_EVENTS, "0" );
#endif"""
    if new_init not in init_block:
        count = init_block.count(old_init)
        if count != 1:
            raise SystemExit(
                f"RTCW Android touch hint hunk is neither original nor fully applied "
                f"inside IN_Init() in {input_file} (matches={count})."
            )
        init_block = init_block.replace(old_init, new_init, 1)
        text = text[:init_start] + init_block + text[init_end:]

    input_file.write_text(text, encoding="utf-8")
    updated = input_file.read_text(encoding="utf-8")
    required = (
        "SDL_FINGERDOWN",
        "SDL_FINGERMOTION",
        "SDL_FINGERUP",
        "CL_TouchEvent(",
        "cl_gamepadPresent = ( gamepad != NULL );",
        "CL_TouchFrame( );",
        "OAGIN_RTCW_ANDROID_TOUCH_INPUT",
        'SDL_SetHint( SDL_HINT_TOUCH_MOUSE_EVENTS, "0" );',
    )
    missing = [value for value in required if value not in updated]
    if missing:
        raise SystemExit("RTCW Android touch compatibility patch is incomplete: " + ", ".join(missing))


def patch_native_module_names(source_root: Path) -> None:
    vm = source_root / "engine/iortcw/SP/code/qcommon/vm.c"
    text = vm.read_text(encoding="utf-8")
    marker = "OAGIN_RTCW_NATIVE_MODULE_NAMES"
    if marker not in text:
        pattern = re.compile(r"#ifdef __ANDROID__\s*// Game code is native only.*?#endif", re.DOTALL)
        matches = list(pattern.finditer(text))
        replacement = (
            '#ifdef __ANDROID__\n'
            '\t/* OAGIN_RTCW_NATIVE_MODULE_NAMES: no generic libcgame/libqagame/libui SONAMEs. */\n'
            '\tif( interpret == VMI_NATIVE )\n'
            '\t{\n'
            '\t\tif( !Q_stricmp( module, "cgame" ) )\n'
            '\t\t\tQ_strncpyz( filename, "libRTCWCG.so", sizeof( filename ) );\n'
            '\t\telse if( !Q_stricmp( module, "qagame" ) )\n'
            '\t\t\tQ_strncpyz( filename, "libRTCWQG.so", sizeof( filename ) );\n'
            '\t\telse if( !Q_stricmp( module, "ui" ) )\n'
            '\t\t\tQ_strncpyz( filename, "libRTCWUI.so", sizeof( filename ) );\n'
            '\t\telse\n'
            '\t\t\tCom_Error( ERR_FATAL, "VM_Create: unknown Android module %s", module );\n'
            '\t\tvm->dllHandle = Sys_LoadGameDll( filename, &vm->entryPoint, VM_DllSyscall );\n'
            '\t\tif( !vm->dllHandle )\n'
            '\t\t\tCom_Error( ERR_FATAL, "VM_Create: cannot load %s", filename );\n'
            '\t\tvm->systemCall = systemCalls;\n'
            '\t\treturn vm;\n'
            '\t}\n'
            '#endif'
        )
        if len(matches) == 1:
            text = text[:matches[0].start()] + replacement + text[matches[0].end():]
        elif len(matches) == 0:
            # The upstream 0003 hunk is intentionally skipped because its generic
            # lib<module>.so rule is replaced by this strict Core SONAME mapping.
            anchor_pattern = re.compile(
                r"^[ \t]*Q_strncpyz\s*\(\s*vm->name\s*,\s*module\s*,"
                r"\s*sizeof\(\s*vm->name\s*\)\s*\)\s*;\s*$",
                re.MULTILINE,
            )
            matches_for_anchor = list(anchor_pattern.finditer(text))
            if len(matches_for_anchor) != 1:
                raise SystemExit(f"Expected one original VM_Create module-name anchor in {vm}, found {len(matches_for_anchor)}.")
            match = matches_for_anchor[0]
            text = text[:match.end()] + "\n\n" + replacement + text[match.end():]
        else:
            raise SystemExit(f"Expected at most one native VM loader block in {vm}, found {len(matches)}.")
        vm.write_text(text, encoding="utf-8")
    updated = vm.read_text(encoding="utf-8")
    for required in ("libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so", marker):
        if required not in updated:
            raise SystemExit(f"RTCW VM SONAME mapping is incomplete: {required}")
    for forbidden in ('"lib%s.so"', '"libcgame.so"', '"libqagame.so"', '"libui.so"'):
        if forbidden in updated:
            raise SystemExit(f"Generic RTCW Android VM module name remains: {forbidden}")


def copy_tree(source: Path, destination: Path) -> None:
    if not source.is_dir():
        raise SystemExit(f"Required RTCW Android source tree is missing: {source}")
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT / ".cache/rtcw/3drtcw")
    parser.add_argument("--generated-java", type=Path, default=ROOT / "rtcw-runtime/build/generated/rtcw-sdl-java")
    parser.add_argument("--generated-res", type=Path, default=ROOT / "rtcw-runtime/build/generated/rtcw-sdl-res")
    parser.add_argument(
        "--apply-gamepad-input-only",
        action="store_true",
        help="Apply only the OAgin Android gamepad/text-input hunk before upstream gamepad-menu patches.",
    )
    args = parser.parse_args()
    source_root = args.source_root.resolve()
    if run("git", "-C", str(source_root), "rev-parse", "HEAD") != RTCW_COMMIT:
        raise SystemExit("3DRTCW checkout does not match the reviewed pinned commit.")
    engine = source_root / "engine/iortcw"
    sdl = source_root / "engine/SDL"
    gl4es = source_root / "engine/gl4es"
    expected = ((engine, IORTCW_COMMIT), (sdl, SDL_COMMIT), (gl4es, GL4ES_COMMIT))
    for path, commit in expected:
        if run("git", "-C", str(path), "rev-parse", "HEAD") != commit:
            raise SystemExit(f"Pinned RTCW dependency revision mismatch: {path.name}")

    if args.apply_gamepad_input_only:
        patch_android_gamepad_input(source_root)
        print("PASS: OAgin Android gamepad selection and console/chat input prepared before upstream gamepad-menu patch.")
        return 0

    patch_cmake(source_root)
    patch_android_runtime_hunks(source_root)
    patch_android_paths(source_root)
    patch_android_gamepad_input(source_root)
    patch_android_touch_input(source_root)
    patch_android_gamepad_menu(source_root)
    patch_core_native_module_directory(source_root)
    patch_native_module_names(source_root)

    copy_tree(source_root / "app/app/src/main/java", args.generated_java)
    (args.generated_java / "org/libsdl/app/PakCheckActivity.java").unlink(missing_ok=True)
    copy_tree(source_root / "app/app/src/main/res", args.generated_res)
    run("python3", str(ROOT / "tools/relocate_sdl_java_package.py"),
        "--java-root", str(args.generated_java),
        "--native-root", str(sdl / "src"),
        "--from-package", "org.libsdl.app",
        "--to-package", "com.oagin.rtcw.sdl")

    java_files = list((args.generated_java / "com/oagin/rtcw/sdl").rglob("*.java"))
    if not java_files or not (args.generated_java / "com/oagin/rtcw/sdl/SDLActivity.java").is_file():
        raise SystemExit("RTCW SDL Java relocation did not produce the isolated SDLActivity class.")
    for path in [*args.generated_java.rglob("*.java"), *sdl.rglob("*.c"), *sdl.rglob("*.h")]:
        try:
            data = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if "org.libsdl.app" in data or "org/libsdl/app" in data or "Java_org_libsdl_app" in data or "org_libsdl_app" in data:
            raise SystemExit(f"RTCW SDL old Java/JNI namespace remains in {path}")

    licenses = ROOT / "rtcw-runtime/src/main/assets/rtcw/licenses"
    licenses.mkdir(parents=True, exist_ok=True)
    sources = {
        "3DRTCW-GPL-3.0.txt": source_root / "LICENSE",
        "3DRTCW-NOTICE.txt": source_root / "NOTICE",
        "iortcw-COPYING.txt": engine / "SP/COPYING.txt",
        "SDL-LICENSE.txt": sdl / "LICENSE.txt",
        "GL4ES-LICENSE.txt": gl4es / "LICENSE",
    }
    for name, path in sources.items():
        if path.is_file():
            shutil.copy2(path, licenses / name)
    provenance = {
        "referenceCommit": RTCW_COMMIT,
        "iortcwCommit": IORTCW_COMMIT,
        "sdlCommit": SDL_COMMIT,
        "gl4esCommit": GL4ES_COMMIT,
        "javaPackage": "com.oagin.rtcw.sdl",
        "sdlSoname": "libRTCWSL.so",
        "nativeGameModules": {"cgame": "libRTCWCG.so", "qagame": "libRTCWQG.so", "ui": "libRTCWUI.so"},
        "commercialGameDataBundled": False,
    }
    report = ROOT / ".cache/rtcw/preparation.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print("PASS: pinned RTCW/iortcw/SDL2/GL4ES source prepared, private fs paths enforced, and SDL JNI namespace relocated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())