#!/usr/bin/env python3
"""Make the Android-owned display mode explicit in openQ4's legacy System menu.

Android's Activity owns the physical drawable, orientation and immersive mode.
The game may still change its internal 3D scene scale and supported quality
settings. This patch is isolated to the pinned Quake 4 worktree.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

PATCH_ID = "android-activity-managed-display-settings-v3"
SESSION_MARKER = "// OAGIN_ANDROID_DISPLAY_SETTINGS_V1"
GUI_MARKER = "// OAGIN_ANDROID_DISPLAY_SETTINGS_V1"
NATIVE_LABEL = "#str_43150"
NATIVE_HINT = "#str_43151"

TRANSLATIONS = {
    "brazilian_openq4.lang": ("O Android gerencia a resolução da tela.",
                               "Escala 3D: 10–100%; desligue o MSAA. Acima de 100% indisponível."),
    "czech_openq4.lang": ("Rozlišení obrazovky spravuje Android.",
                          "Měřítko 3D: 10–100 %; vypněte MSAA. Nad 100 % není dostupné."),
    "english_openq4.lang": ("Android manages the display resolution.",
                            "Scene scale 10–100%; MSAA Off required. Above 100% is unavailable."),
    "french_openq4.lang": ("Android gère la résolution de l’écran.",
                           "Échelle 3D 10–100 %; désactivez MSAA. Au-delà de 100 % indisponible."),
    "german_openq4.lang": ("Android verwaltet die Bildschirmauflösung.",
                           "3D-Skalierung 10–100 %; MSAA ausschalten. Über 100 % nicht verfügbar."),
    "hungarian_openq4.lang": ("A kijelző felbontását az Android kezeli.",
                              "3D skála: 10–100%; a skálázáshoz MSAA ki. 100% felett nincs támogatás."),
    "italian_openq4.lang": ("Android gestisce la risoluzione dello schermo.",
                            "Scala 3D 10–100%; disattiva MSAA. Oltre 100% non disponibile."),
    "polish_openq4.lang": ("Android zarządza rozdzielczością ekranu.",
                           "Skala 3D 10–100%; wyłącz MSAA. Powyżej 100% niedostępne."),
    "russian_openq4.lang": ("Разрешением экрана управляет Android.",
                            "Масштаб 3D: 10–100%; отключите MSAA. Выше 100% недоступно."),
    "spanish_openq4.lang": ("Android gestiona la resolución de pantalla.",
                            "Escala 3D 10–100%; desactiva MSAA. Más del 100% no disponible."),
    "turkish_openq4.lang": ("Ekran çözünürlüğünü Android yönetir.",
                            "3D ölçeği %10–100; MSAA'yı kapatın. %100 üstü desteklenmez."),
    "ukrainian_openq4.lang": ("Роздільністю екрана керує Android.",
                              "Масштаб 3D: 10–100%; вимкніть MSAA. Понад 100% недоступно."),
}

ANDROID_SCALE_CHOICES = "10%;25%;50%;75%;85%;100%"
ANDROID_SCALE_VALUES = "10;25;50;75;85;100"
ANDROID_SCALE_WIDGET = "set_sys_supersample_android_scale_val"
UPSTREAM_SCALE_CHOICES = "10%;25%;50%;75%;85%;100%;125%;150%;200%"
UPSTREAM_SCALE_VALUES = "10;25;50;75;85;100;125;150;200"


# Each value/background belonging to a PC display-mode control is hidden as
# one named widget. The 3D Resolution Scale, MSAA, Post AA, VSync and UI-aspect
# controls are intentionally not in this list.
HIDDEN_CONTROLS = (
    "set_sys_screensize",
    "set_sys_screensize_val_0",
    "set_sys_b2",
    "set_sys_fullscreen",
    "set_sys_fullscreen_val",
    "set_sys_b4",
    "set_sys_fullscreen_policy",
    "set_sys_fullscreen_policy_val",
    "set_sys_b5",
    "set_sys_borderless",
    "set_sys_borderless_val",
    "set_sys_b6",
    "set_sys_display_device",
    "set_sys_display_device_val",
    "set_sys_b18",
    "set_sys_multiscreen",
    "set_sys_multiscreen_val",
    "set_sys_b19",
    "set_sys_refresh",
    "set_sys_refresh_val",
    "set_sys_b26",
    "set_sys_window_width",
    "set_sys_window_width_val",
    "set_sys_b27",
    "set_sys_window_height",
    "set_sys_window_height_val",
    "set_sys_b28",
    "set_sys_custom_width",
    "set_sys_custom_width_val",
    "set_sys_b29",
    "set_sys_custom_height",
    "set_sys_custom_height_val",
    "set_sys_b30",
    "set_sys_b31",
)

ANDROID_NOTICE = """
\t\t\t\twindowDef set_sys_android_display_notice
\t\t\t\t{
\t\t\t\t\trect\t259,166,370,18
\t\t\t\t\tvisible ( "gui::androidDisplayManaged" == 1 )
\t\t\t\t\tforecolor\t1,1,1,0.85
\t\t\t\t\ttext\t"#str_43150"
\t\t\t\t\ttextscale\t0.20
\t\t\t\t\tfont\t"fonts/lowpixel"
\t\t\t\t}
\t\t\t\twindowDef set_sys_android_display_hint
\t\t\t\t{
\t\t\t\t\trect\t259,185,370,18
\t\t\t\t\tvisible ( "gui::androidDisplayManaged" == 1 )
\t\t\t\t\tforecolor\t1,0.745,0.137,0.9
\t\t\t\t\ttext\t"#str_43151"
\t\t\t\t\ttextscale\t0.18
\t\t\t\t\tfont\t"fonts/lowpixel"
\t\t\t\t}
"""

SESSION_SETUP_ANCHOR = """static bool Session_AndroidSetupAvailable() {
#if defined( __ANDROID__ ) && !defined( OPENQ4_SIGMATOUCH )
\treturn true;
#else
\treturn false;
#endif
}"""

SESSION_HELPER = """

// OAGIN_ANDROID_DISPLAY_SETTINGS_V1
static bool Session_AndroidDisplayManaged() {
#if defined( __ANDROID__ )
\treturn true;
#else
\treturn false;
#endif
}
"""

VIDEO_GUI_ANCHOR = """\tif ( gui == NULL ) {
\t\treturn;
\t}

\tidStr choiceNames;"""

VIDEO_GUI_INSERTION = """\tif ( gui == NULL ) {
\t\treturn;
\t}

\tgui->SetStateBool( "androidDisplayManaged", Session_AndroidDisplayManaged() );
\tif ( Session_AndroidDisplayManaged()
\t\t\t&& cvarSystem->GetCVarInteger( "r_screenFraction" ) > 100 ) {
\t\tcvarSystem->SetCVarInteger( "r_screenFraction", 100 );
\t}

\tidStr choiceNames;"""
VIDEO_GUI_SIGNATURE = "static void SetMainMenuVideoGuiVars( idUserInterface *gui ) {"

APPLY_DISPLAY_ANCHOR = """static void ApplyMainMenuDisplayModeChoice( idUserInterface *gui ) {
\tif ( gui == NULL ) {
\t\treturn;
\t}

\tidList<mainMenuDisplayModeOption_t> displayModeOptions;"""

APPLY_DISPLAY_INSERTION = """static void ApplyMainMenuDisplayModeChoice( idUserInterface *gui ) {
\tif ( gui == NULL ) {
\t\treturn;
\t}
\tif ( Session_AndroidDisplayManaged() ) {
\t\tRefreshMainMenuDisplayChoices( gui );
\t\treturn;
\t}

\tidList<mainMenuDisplayModeOption_t> displayModeOptions;"""

APPLY_CUSTOM_ANCHOR = """static void ApplyMainMenuCustomDisplaySize( idUserInterface *gui ) {
\tcvarSystem->SetCVarInteger( "r_mode", -1 );"""

APPLY_CUSTOM_INSERTION = """static void ApplyMainMenuCustomDisplaySize( idUserInterface *gui ) {
\tif ( Session_AndroidDisplayManaged() ) {
\t\tRefreshMainMenuDisplayChoices( gui );
\t\treturn;
\t}
\tcvarSystem->SetCVarInteger( "r_mode", -1 );"""


RETAINED_SYSTEM_ANCHOR = """static bool Session_RetainedSystemEnabled( void ) {
\treturn ui_retainedSystem.GetBool() || ( Session_RetainedScreensEnabled() &&
\t\tRETAINED_SYSTEM_MISSING_SETTINGS[0] == NULL && RETAINED_SYSTEM_INCOMPLETE_SETTINGS[0] == NULL );
}"""

RETAINED_SYSTEM_INSERTION = """static bool Session_RetainedSystemEnabled( void ) {
#if defined( __ANDROID__ )
\t// OAGIN_ANDROID_DISPLAY_SETTINGS_RETAINED_SYSTEM_V1
\t// The retained page has desktop-only display-mode controls. Android uses
\t// the patched stock System page, where Resolution Scale stays available.
\treturn false;
#else
\treturn ui_retainedSystem.GetBool() || ( Session_RetainedScreensEnabled() &&
\t\tRETAINED_SYSTEM_MISSING_SETTINGS[0] == NULL && RETAINED_SYSTEM_INCOMPLETE_SETTINGS[0] == NULL );
#endif
}"""


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ValueError(f"Expected exactly one {label}; found {count}.")
    return source.replace(old, new, 1)


def replace_once_if_needed(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        if source.count(new) != 1:
            raise ValueError(f"Duplicate patched {label}.")
        return source
    return replace_once(source, old, new, label)




def cpp_function_span(source: str, signature: str) -> tuple[int, int]:
    starts = [match.start() for match in re.finditer(re.escape(signature), source)]
    if len(starts) != 1:
        raise ValueError(f"Expected exactly one C++ function signature {signature!r}; found {len(starts)}.")
    start = starts[0]
    opening = source.find("{", start)
    if opening < 0:
        raise ValueError(f"Function body is missing: {signature}")

    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    index = opening
    while index < len(source):
        char = source[index]
        next_char = source[index + 1] if index + 1 < len(source) else ""

        if line_comment:
            if char == "\n":
                line_comment = False
            index += 1
            continue
        if block_comment:
            if char == "*" and next_char == "/":
                block_comment = False
                index += 2
            else:
                index += 1
            continue
        if quote is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            continue
        if char == "/" and next_char == "/":
            line_comment = True
            index += 2
            continue
        if char == "/" and next_char == "*":
            block_comment = True
            index += 2
            continue
        if char in ("'", '"'):
            quote = char
            index += 1
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return start, index + 1
        index += 1

    raise ValueError(f"Unclosed C++ function body: {signature}")


def replace_in_function_if_needed(
    source: str, signature: str, old: str, new: str, label: str
) -> str:
    start, end = cpp_function_span(source, signature)
    function = source[start:end]
    updated = replace_once_if_needed(function, old, new, label)
    return source[:start] + updated + source[end:]


def patch_session(source: str) -> str:
    if SESSION_MARKER not in source:
        source = replace_once(
            source,
            SESSION_SETUP_ANCHOR,
            SESSION_SETUP_ANCHOR + SESSION_HELPER,
            "Android setup capability function",
        )
    source = replace_in_function_if_needed(
        source, VIDEO_GUI_SIGNATURE, VIDEO_GUI_ANCHOR, VIDEO_GUI_INSERTION,
        "main-menu video GUI state",
    )
    source = replace_once_if_needed(source, APPLY_DISPLAY_ANCHOR, APPLY_DISPLAY_INSERTION,
                                    "display-mode apply guard")
    source = replace_once_if_needed(source, APPLY_CUSTOM_ANCHOR, APPLY_CUSTOM_INSERTION,
                                    "custom display-size apply guard")
    source = replace_once_if_needed(source, RETAINED_SYSTEM_ANCHOR, RETAINED_SYSTEM_INSERTION,
                                    "retained System Android fallback")
    validate_session(source)
    return source


def validate_session(source: str) -> None:
    required = (
        SESSION_MARKER,
        "static bool Session_AndroidDisplayManaged()",
        'gui->SetStateBool( "androidDisplayManaged", Session_AndroidDisplayManaged() );',
        'cvarSystem->GetCVarInteger( "r_screenFraction" ) > 100',
        'cvarSystem->SetCVarInteger( "r_screenFraction", 100 );',
        "if ( Session_AndroidDisplayManaged() ) {",
        "RefreshMainMenuDisplayChoices( gui );",
        "OAGIN_ANDROID_DISPLAY_SETTINGS_RETAINED_SYSTEM_V1",
    )
    missing = [item for item in required if item not in source]
    if missing:
        raise ValueError(f"Android display settings source patch is incomplete: {missing}")
    if source.count("static bool Session_AndroidDisplayManaged()") != 1:
        raise ValueError("Android display capability helper is duplicated.")
    if source.count('gui->SetStateBool( "androidDisplayManaged", Session_AndroidDisplayManaged() );') != 1:
        raise ValueError("Android display-managed GUI state must be published exactly once.")
    if source.count(APPLY_DISPLAY_INSERTION) != 1 or source.count(APPLY_CUSTOM_INSERTION) != 1:
        raise ValueError("Android display-mode apply guards must occur exactly once.")
    if source.count(RETAINED_SYSTEM_INSERTION) != 1:
        raise ValueError("Android retained System fallback must occur exactly once.")


def find_window_block(source: str, name: str) -> tuple[int, int]:
    pattern = re.compile(
        rf"(?m)^[ \t]*(?:windowDef|choiceDef|editDef)\s+{re.escape(name)}\s*\r?\n[ \t]*\{{"
    )
    matches = list(pattern.finditer(source))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one System GUI control {name}; found {len(matches)}.")
    match = matches[0]
    opening = source.find("{", match.start(), match.end())
    depth = 0
    in_string = False
    escaped = False
    for index in range(opening, len(source)):
        char = source[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return match.start(), index + 1
    raise ValueError(f"Unclosed System GUI control block: {name}")


def hide_gui_control(source: str, name: str) -> str:
    start, end = find_window_block(source, name)
    block = source[start:end]
    expression = 'visible ( "gui::androidDisplayManaged" == 0 )'
    if expression in block:
        return source
    pattern = re.compile(r"(?m)^([ \t]*)visible\s+1\s*$")
    updated, count = pattern.subn(lambda match: match.group(1) + expression, block, count=1)
    if count != 1:
        raise ValueError(f"Expected one visible 1 property in {name}; found {count}.")
    return source[:start] + updated + source[end:]


def insert_android_notice(source: str) -> str:
    if "windowDef set_sys_android_display_notice" in source:
        if source.count("windowDef set_sys_android_display_notice") != 1:
            raise ValueError("Android display notice is duplicated.")
        if source.count("windowDef set_sys_android_display_hint") != 1:
            raise ValueError("Android display hint is missing or duplicated.")
        return source
    _, end = find_window_block(source, "set_sys_screensize_val_0")
    return source[:end] + "\n" + ANDROID_NOTICE + source[end:]


def read_gui_string_property(block: str, name: str) -> str:
    pattern = re.compile(rf'(?m)^[ \t]*{re.escape(name)}[ \t]+"([^"]*)"')
    matches = list(pattern.finditer(block))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name} property in Resolution Scale control; found {len(matches)}.")
    return matches[0].group(1)


def replace_gui_string_property(block: str, name: str, expected: str, replacement: str) -> str:
    pattern = re.compile(rf'(?m)^([ \t]*{re.escape(name)}[ \t]+)"([^"]*)"')
    matches = list(pattern.finditer(block))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name} property in Resolution Scale control; found {len(matches)}.")
    match = matches[0]
    current = match.group(2)
    if current == replacement:
        return block
    if current != expected:
        raise ValueError(f"Unexpected Resolution Scale {name} choices: {current!r}")
    return block[:match.start(2)] + replacement + block[match.end(2):]


def find_optional_window_block(source: str, name: str) -> tuple[int, int] | None:
    pattern = re.compile(
        rf"(?m)^[ \t]*(?:windowDef|choiceDef|editDef)\s+{re.escape(name)}\s*\r?\n[ \t]*\{{"
    )
    count = len(list(pattern.finditer(source)))
    if count == 0:
        return None
    if count != 1:
        raise ValueError(f"Expected at most one System GUI control {name}; found {count}.")
    return find_window_block(source, name)


def patch_resolution_scale_controls(source: str) -> str:
    # system.gui is shared by desktop and Android. Preserve the upstream PC
    # widget and add a separate Android-gated GLES widget at the same rect.
    pc_start, pc_end = find_window_block(source, "set_sys_supersample_val")
    pc_block = source[pc_start:pc_end]
    pc_block = replace_gui_string_property(
        pc_block, "choices", ANDROID_SCALE_CHOICES, UPSTREAM_SCALE_CHOICES
    )
    pc_block = replace_gui_string_property(
        pc_block, "values", ANDROID_SCALE_VALUES, UPSTREAM_SCALE_VALUES
    )
    source = source[:pc_start] + pc_block + source[pc_end:]
    source = hide_gui_control(source, "set_sys_supersample_val")

    pc_start, pc_end = find_window_block(source, "set_sys_supersample_val")
    pc_block = source[pc_start:pc_end]
    android_span = find_optional_window_block(source, ANDROID_SCALE_WIDGET)
    if android_span is None:
        android_block = replace_once(
            pc_block,
            "choiceDef set_sys_supersample_val",
            f"choiceDef {ANDROID_SCALE_WIDGET}",
            "create Android-only Resolution Scale control",
        )
        android_block = replace_once(
            android_block,
            'visible ( "gui::androidDisplayManaged" == 0 )',
            'visible ( "gui::androidDisplayManaged" == 1 )',
            "show Android Resolution Scale control only on Android",
        )
        android_block = replace_gui_string_property(
            android_block, "choices", UPSTREAM_SCALE_CHOICES, ANDROID_SCALE_CHOICES
        )
        android_block = replace_gui_string_property(
            android_block, "values", UPSTREAM_SCALE_VALUES, ANDROID_SCALE_VALUES
        )
        source = source[:pc_end] + "\n" + android_block + source[pc_end:]
    return source


def patch_gui(source: str) -> str:
    if GUI_MARKER not in source:
        for name in HIDDEN_CONTROLS:
            source = hide_gui_control(source, name)
        source = insert_android_notice(source)
        source = replace_once(
            source,
            "windowDef set_sys_android_display_notice",
            GUI_MARKER + "\n\t\t\t\twindowDef set_sys_android_display_notice",
            "Android display notice marker",
        )
    source = patch_resolution_scale_controls(source)
    validate_gui(source)
    return source


def validate_gui(source: str) -> None:
    if source.count(GUI_MARKER) != 1:
        raise ValueError("Android display GUI marker must occur exactly once.")
    for name in HIDDEN_CONTROLS:
        start, end = find_window_block(source, name)
        if 'visible ( "gui::androidDisplayManaged" == 0 )' not in source[start:end]:
            raise ValueError(f"Android PC-only display control remains visible: {name}")
    for name in ("set_sys_android_display_notice", "set_sys_android_display_hint"):
        start, end = find_window_block(source, name)
        if 'visible ( "gui::androidDisplayManaged" == 1 )' not in source[start:end]:
            raise ValueError(f"Android display explanation is not visible on Android: {name}")

    pc_start, pc_end = find_window_block(source, "set_sys_supersample_val")
    pc_block = source[pc_start:pc_end]
    if 'visible ( "gui::androidDisplayManaged" == 0 )' not in pc_block:
        raise ValueError("The original PC Resolution Scale control is not restricted to desktop.")
    if read_gui_string_property(pc_block, "choices") != UPSTREAM_SCALE_CHOICES:
        raise ValueError("The desktop Resolution Scale menu no longer exposes the upstream 10–200% presets.")
    if read_gui_string_property(pc_block, "values") != UPSTREAM_SCALE_VALUES:
        raise ValueError("The desktop Resolution Scale values were changed.")

    android_start, android_end = find_window_block(source, ANDROID_SCALE_WIDGET)
    android_block = source[android_start:android_end]
    if 'visible ( "gui::androidDisplayManaged" == 1 )' not in android_block:
        raise ValueError("The Android Resolution Scale control is not platform-gated.")
    if not re.search(r'(?m)^[ \t]*cvar[ \t]+"r_screenFraction"', android_block):
        raise ValueError("Android Resolution Scale is not connected to r_screenFraction.")
    if read_gui_string_property(android_block, "choices") != ANDROID_SCALE_CHOICES:
        raise ValueError("Android Resolution Scale exposes unsupported supersampling choices.")
    if read_gui_string_property(android_block, "values") != ANDROID_SCALE_VALUES:
        raise ValueError("Android Resolution Scale values do not match supported GLES choices.")



def replace_localization_value(source: str, key: str, value: str, path: Path) -> str:
    """Replace one existing openQ4 language value without changing its key or layout."""
    pattern = re.compile(rf'(?m)^([ \\t]*"{re.escape(key)}"[ \\t]+")([^"]*)(".*)    if path.name not in TRANSLATIONS:
        raise ValueError(f"Unexpected OpenQ4 language file: {path.name}")
    source = path.read_text(encoding="utf-8")
    label, hint = TRANSLATIONS[path.name]
    label_count = source.count(NATIVE_LABEL)
    hint_count = source.count(NATIVE_HINT)
    if label_count == 1 and hint_count == 1:
        source = replace_localization_value(source, NATIVE_LABEL, label, path)
        source = replace_localization_value(source, NATIVE_HINT, hint, path)
        return source
    if label_count or hint_count:
        raise ValueError(f"Partial Android display translation in {path.name}.")
    anchor = '\t"#str_229973"'
    if source.count(anchor) != 1:
        raise ValueError(f"Expected one localization insertion point in {path.name}.")
    insertion = (
        f'\t"{NATIVE_LABEL}"\t"{label}"\n'
        f'\t"{NATIVE_HINT}"\t"{hint}"\n'
    )
    return source.replace(anchor, insertion + anchor, 1)




def patch_strings(directory: Path) -> None:
    files = sorted(directory.glob("*_openq4.lang"))
    expected = set(TRANSLATIONS)
    actual = {path.name for path in files}
    if actual != expected:
        raise ValueError(
            f"OpenQ4 locale inventory changed: missing={sorted(expected-actual)}, "
            f"extra={sorted(actual-expected)}"
        )
    updated = {path: translated_text(path) for path in files}
    for path, content in updated.items():
        if path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    parser.add_argument("--gui", required=True, type=Path)
    parser.add_argument("--strings-dir", required=True, type=Path)
    args = parser.parse_args()
    session = args.session.resolve()
    gui = args.gui.resolve()
    strings_dir = args.strings_dir.resolve()
    if not session.is_file() or not gui.is_file() or not strings_dir.is_dir():
        raise SystemExit("Pinned openQ4 Android display-settings inputs are incomplete.")
    session_source = session.read_text(encoding="utf-8")
    gui_source = gui.read_text(encoding="utf-8")
    session_new = patch_session(session_source)
    gui_new = patch_gui(gui_source)
    files = sorted(strings_dir.glob("*_openq4.lang"))
    expected = set(TRANSLATIONS)
    if {path.name for path in files} != expected:
        raise SystemExit("Pinned openQ4 language inventory changed; refusing partial patch.")
    translated = {path: translated_text(path) for path in files}
    if session_new != session_source:
        session.write_text(session_new, encoding="utf-8")
    if gui_new != gui_source:
        gui.write_text(gui_new, encoding="utf-8")
    for path, content in translated.items():
        if path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
    print("PASS: android-activity-managed-display-settings-v2; Android exposes GLES-supported 10–100% scene scale only.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f"Android display-settings patch failed: {error}", file=sys.stderr)
        raise SystemExit(2)
)
    matches = list(pattern.finditer(source))
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one {key} localization value in {path.name}; found {len(matches)}."
        )
    match = matches[0]
    return source[:match.start(2)] + value + source[match.end(2):]


def translated_text(path: Path) -> str:
    if path.name not in TRANSLATIONS:
        raise ValueError(f"Unexpected OpenQ4 language file: {path.name}")
    source = path.read_text(encoding="utf-8")
    label, hint = TRANSLATIONS[path.name]
    label_count = source.count(NATIVE_LABEL)
    hint_count = source.count(NATIVE_HINT)
    if label_count == 1 and hint_count == 1:
        source = replace_localization_value(source, NATIVE_LABEL, label, path)
        source = replace_localization_value(source, NATIVE_HINT, hint, path)
        return source
    if label_count or hint_count:
        raise ValueError(f"Partial Android display translation in {path.name}.")
    anchor = '\t"#str_229973"'
    if source.count(anchor) != 1:
        raise ValueError(f"Expected one localization insertion point in {path.name}.")
    insertion = (
        f'\t"{NATIVE_LABEL}"\t"{label}"\n'
        f'\t"{NATIVE_HINT}"\t"{hint}"\n'
    )
    return source.replace(anchor, insertion + anchor, 1)




def patch_strings(directory: Path) -> None:
    files = sorted(directory.glob("*_openq4.lang"))
    expected = set(TRANSLATIONS)
    actual = {path.name for path in files}
    if actual != expected:
        raise ValueError(
            f"OpenQ4 locale inventory changed: missing={sorted(expected-actual)}, "
            f"extra={sorted(actual-expected)}"
        )
    updated = {path: translated_text(path) for path in files}
    for path, content in updated.items():
        if path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    parser.add_argument("--gui", required=True, type=Path)
    parser.add_argument("--strings-dir", required=True, type=Path)
    args = parser.parse_args()
    session = args.session.resolve()
    gui = args.gui.resolve()
    strings_dir = args.strings_dir.resolve()
    if not session.is_file() or not gui.is_file() or not strings_dir.is_dir():
        raise SystemExit("Pinned openQ4 Android display-settings inputs are incomplete.")
    session_source = session.read_text(encoding="utf-8")
    gui_source = gui.read_text(encoding="utf-8")
    session_new = patch_session(session_source)
    gui_new = patch_gui(gui_source)
    files = sorted(strings_dir.glob("*_openq4.lang"))
    expected = set(TRANSLATIONS)
    if {path.name for path in files} != expected:
        raise SystemExit("Pinned openQ4 language inventory changed; refusing partial patch.")
    translated = {path: translated_text(path) for path in files}
    if session_new != session_source:
        session.write_text(session_new, encoding="utf-8")
    if gui_new != gui_source:
        gui.write_text(gui_new, encoding="utf-8")
    for path, content in translated.items():
        if path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
    print("PASS: android-activity-managed-display-settings-v2; Android exposes GLES-supported 10–100% scene scale only.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f"Android display-settings patch failed: {error}", file=sys.stderr)
        raise SystemExit(2)
