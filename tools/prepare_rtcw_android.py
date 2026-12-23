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


def _strip_legacy_android_external_storage_block(text: str, sys_main: Path) -> str:
    """Remove 3DRTCW 0002's external-storage bootstrap block from Android sys_main.c.

    OAgin owns the staged game profile and save/config directory. RtcwLaunchPlan
    supplies canonical fs_basepath/fs_homepath and renderer/input defaults as
    argv entries; iortcw must not create or select an Android external-storage
    directory before those validated arguments reach Com_Init.
    """
    token = "SDL_AndroidGetExternalStoragePath"
    occurrences = text.count(token)
    if occurrences == 0:
        return text
    if occurrences != 1:
        raise SystemExit(
            f"RTCW has an unexpected number of SDL external-storage calls in {sys_main}: {occurrences}"
        )

    lines = text.splitlines(keepends=True)
    api_line = next(index for index, line in enumerate(lines) if token in line)
    directive_stack: list[tuple[int, str, str]] = []
    target_open: int | None = None
    target_close: int | None = None

    for index, line in enumerate(lines):
        if index == api_line:
            android_guards = [
                entry for entry in directive_stack
                if entry[1] == "ifdef" and entry[2] == "__ANDROID__"
            ]
            if not android_guards:
                raise SystemExit(
                    f"RTCW SDL external-storage call is not enclosed by the expected __ANDROID__ guard: {sys_main}"
                )
            target_open = android_guards[-1][0]

        directive = re.match(r"^\s*#\s*(if|ifdef|ifndef|endif)\b(.*)$", line)
        if not directive:
            continue
        kind = directive.group(1)
        if kind == "endif":
            if not directive_stack:
                raise SystemExit(f"RTCW preprocessor guard structure is malformed in {sys_main}")
            opener = directive_stack.pop()
            if target_open is not None and opener[0] == target_open:
                target_close = index
                break
        else:
            directive_stack.append((index, kind, directive.group(2).strip()))

    if target_open is None or target_close is None:
        raise SystemExit(
            f"Could not isolate the complete RTCW Android external-storage guard in {sys_main}"
        )

    legacy_block = "".join(lines[target_open:target_close + 1])
    required_legacy_markers = (
        "Game files live in Android/data/",
        "SDL_AndroidGetExternalStoragePath",
        "+set fs_basepath",
        "+set fs_homepath",
    )
    missing = [marker for marker in required_legacy_markers if marker not in legacy_block]
    if missing:
        raise SystemExit(
            "RTCW external-storage code does not match the reviewed 3DRTCW 0002 hunk: "
            + ", ".join(missing)
        )

    # The entire old block is deliberately removed. OAgin passes all required
    # filesystem and display/input defaults in validated argv; retaining any
    # part of the old block would reintroduce a second, externally-owned path.
    return "".join(lines[:target_open] + lines[target_close + 1:])


def patch_android_paths(source_root: Path) -> None:
    """Require the validated OAgin private base/home paths before iortcw initializes."""
    sys_main = source_root / "engine/iortcw/SP/code/sys/sys_main.c"
    text = _strip_legacy_android_external_storage_block(
        sys_main.read_text(encoding="utf-8"), sys_main
    )
    marker = "OAGIN_RTCW_PRIVATE_PATHS"
    if marker not in text:
        anchor = "\tCON_Init( );\n\tCom_Init( commandLine );"
        if text.count(anchor) != 1:
            raise SystemExit(
                f"RTCW command-line initialization anchor is not unique in {sys_main}."
            )
        replacement = (
            "#ifdef __ANDROID__\n"
            "\t/* OAGIN_RTCW_PRIVATE_PATHS: RtcwLaunchPlan passes canonical private fs paths in argv. */\n"
            "\tif ( !strstr( commandLine, \"+set fs_basepath \" ) ||\n"
            "\t\t !strstr( commandLine, \"+set fs_homepath \" ) )\n"
            "\t{\n"
            "\t\tfprintf( stderr, \"RTCW requires OAgin private fs_basepath and fs_homepath arguments.\\n\" );\n"
            "\t\treturn 1;\n"
            "\t}\n"
            "#endif\n" + anchor
        )
        text = text.replace(anchor, replacement, 1)

    sys_main.write_text(text, encoding="utf-8")
    updated = sys_main.read_text(encoding="utf-8")
    required = (
        marker,
        'strstr( commandLine, "+set fs_basepath " )',
        'strstr( commandLine, "+set fs_homepath " )',
        "return 1;",
    )
    missing = [value for value in required if value not in updated]
    if missing:
        raise SystemExit(
            "RTCW private-path launch guard is incomplete: " + ", ".join(missing)
        )
    if "SDL_AndroidGetExternalStoragePath" in updated:
        raise SystemExit("RTCW private-path launch guard left an SDL external-storage dependency in sys_main.c.")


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

    # A previous bootstrap may have applied the exact OAgin hunks before these
    # stable comments were introduced. Adopt those known code blocks by adding
    # the markers in-place instead of replaying or duplicating the modifications.
    selection_marker = "OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION"
    selection_line = "\tjoyIndex = in_joystickNo->integer;"
    if selection_marker not in text:
        selection_contract = (
            "SDL_IsGameController(joyIndex)",
            "SDL_GameControllerOpen(joyIndex)",
            'Com_Printf( "Joystick %d opened\\n", joyIndex );',
            "joyIndex = in_joystickNo->integer;",
        )
        if text.count(selection_line) != 1 or not all(item in text for item in selection_contract):
            raise SystemExit(
                f"RTCW pre-applied gamepad selection is ambiguous in {input_file}."
            )
        text = text.replace(
            selection_line,
            "\t/* OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION */\n" + selection_line,
            1,
        )

    text_input_marker = "OAGIN_RTCW_ANDROID_GAMEPAD_TEXT_INPUT"
    if text_input_marker not in text:
        frame_signature = "void IN_Frame( void )"
        frame_start = text.find(frame_signature)
        frame_end = text.find("\n}", frame_start)
        if frame_start < 0 or frame_end < 0:
            raise SystemExit(f"RTCW IN_Frame boundaries changed in {input_file}.")
        frame_block = text[frame_start:frame_end]
        android_anchor = "#ifdef __ANDROID__\n"
        want_text_line = (
            "qboolean wantText = ( Key_GetCatcher( ) & "
            "( KEYCATCH_CONSOLE | KEYCATCH_MESSAGE ) ) != 0;"
        )
        if frame_block.count(want_text_line) != 1 or not all(
            item in frame_block for item in
            ("SDL_IsTextInputActive( )", "SDL_StartTextInput( );", "SDL_StopTextInput( );")
        ):
            raise SystemExit(
                f"RTCW pre-applied console/chat text-input block is ambiguous in {input_file}."
            )
        want_text_at = frame_block.index(want_text_line)
        android_ifdef_at = frame_block.rfind(android_anchor, 0, want_text_at)
        if android_ifdef_at < 0:
            raise SystemExit(
                f"RTCW pre-applied console/chat text-input wrapper is missing in {input_file}."
            )
        marker_at = android_ifdef_at + len(android_anchor)
        frame_block = (
            frame_block[:marker_at]
            + "\t/* OAGIN_RTCW_ANDROID_GAMEPAD_TEXT_INPUT */\n"
            + frame_block[marker_at:]
        )
        text = text[:frame_start] + frame_block + text[frame_end:]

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
            function_match = re.search(
                r"(?m)^\s*(?:vm_t|void)\s*\*?\s*VM_Create\s*\(",
                text,
            )
            if function_match is None:
                raise SystemExit(f"VM_Create function definition was not found in {vm}.")
            body_start = text.find("{", function_match.end())
            body_end = text.find("\n}", body_start)
            if body_start < 0 or body_end < 0:
                raise SystemExit(f"Could not isolate the VM_Create function body in {vm}.")
            loop_match = re.search(r"\n[ \t]*do\b", text[body_start:body_end])
            if loop_match is None:
                raise SystemExit(f"Could not locate the native/QVM load loop in VM_Create: {vm}.")
            # VM_Create copies vm->name a second time after a failed QVM load.
            # Only the first assignment, before the loader loop, is the Android Core insertion point.
            loop_start = body_start + loop_match.start()
            before_load_loop = text[body_start:loop_start]
            matches_for_anchor = list(anchor_pattern.finditer(before_load_loop))
            if len(matches_for_anchor) != 1:
                raise SystemExit(
                    f"Expected one initial VM_Create module-name anchor before the load loop in {vm}, "
                    f"found {len(matches_for_anchor)}."
                )
            match = matches_for_anchor[0]
            insertion = body_start + match.end()
            text = text[:insertion] + "\n\n" + replacement + text[insertion:]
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
    # The 0002 logging/signal compatibility pass verifies the OAgin private-path marker.
    # Establish the fail-closed private argv guard first on the pristine pinned iortcw source.
    patch_android_paths(source_root)
    patch_android_runtime_hunks(source_root)
    patch_android_gamepad_input(source_root)
    patch_android_touch_input(source_root)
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
    # Keep RTCW's generated SDL2 Java host aligned with the shared menu/cursor state.
    run("python3", str(ROOT / "tools/patch_sdl_android_activity.py"),
        "--activity", str(args.generated_java / "com/oagin/rtcw/sdl/SDLActivity.java"))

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