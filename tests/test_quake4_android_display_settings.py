from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCHER_PATH = ROOT / "tools/patch_quake4_android_display_settings.py"
SPEC = importlib.util.spec_from_file_location("oagin_quake4_android_display_settings", PATCHER_PATH)
assert SPEC is not None and SPEC.loader is not None
PATCHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCHER)


SESSION_FIXTURE = """static bool Session_AndroidSetupAvailable() {
#if defined( __ANDROID__ ) && !defined( OPENQ4_SIGMATOUCH )
\treturn true;
#else
\treturn false;
#endif
}

static bool Session_RetainedSystemEnabled( void ) {
\treturn ui_retainedSystem.GetBool() || ( Session_RetainedScreensEnabled() &&
\t\tRETAINED_SYSTEM_MISSING_SETTINGS[0] == NULL && RETAINED_SYSTEM_INCOMPLETE_SETTINGS[0] == NULL );
}

static void SetMainMenuAudioGuiVars( idUserInterface *gui ) {
\tif ( gui == NULL ) {
\t\treturn;
\t}

\tidStr choiceNames;
}

static void SetMainMenuVideoGuiVars( idUserInterface *gui ) {
\tif ( gui == NULL ) {
\t\treturn;
\t}

\tidStr choiceNames;
}

static void RefreshMainMenuDisplayChoices( idUserInterface *gui ) {
\tif ( gui != NULL ) {
\t\tSetMainMenuVideoGuiVars( gui );
\t}
}

static void ApplyMainMenuDisplayModeChoice( idUserInterface *gui ) {
\tif ( gui == NULL ) {
\t\treturn;
\t}

\tidList<mainMenuDisplayModeOption_t> displayModeOptions;
}

static void ApplyMainMenuCustomDisplaySize( idUserInterface *gui ) {
\tcvarSystem->SetCVarInteger( "r_mode", -1 );
}
"""


def gui_fixture() -> str:
    blocks = []
    for name in PATCHER.HIDDEN_CONTROLS:
        blocks.append(f"windowDef {name}\n{{\n\tvisible 1\n}}")
    blocks.append(
        'choiceDef set_sys_supersample_val\n'
        '{\n\tvisible 1\n'
        '\tchoices\t"' + PATCHER.UPSTREAM_SCALE_CHOICES + '"\n'
        '\tvalues\t"' + PATCHER.UPSTREAM_SCALE_VALUES + '"\n'
        '\tcvar\t"r_screenFraction"\n}'
    )
    return "\n".join(blocks) + "\n"


class Quake4AndroidDisplaySettingsTests(unittest.TestCase):
    def test_session_patch_is_idempotent_and_blocks_physical_display_changes(self):
        patched = PATCHER.patch_session(SESSION_FIXTURE)
        self.assertIn("Session_AndroidDisplayManaged()", patched)
        self.assertIn("OAGIN_ANDROID_DISPLAY_SETTINGS_RETAINED_SYSTEM_V1", patched)
        self.assertIn("static bool Session_RetainedSystemEnabled( void )", patched)
        decoy_start = patched.index("static void SetMainMenuAudioGuiVars")
        decoy_end = patched.index("static void SetMainMenuVideoGuiVars", decoy_start)
        self.assertNotIn("androidDisplayManaged", patched[decoy_start:decoy_end])
        self.assertEqual(patched.count('gui->SetStateBool( "androidDisplayManaged", Session_AndroidDisplayManaged() );'), 1)
        self.assertIn('gui->SetStateBool( "androidDisplayManaged", Session_AndroidDisplayManaged() );', patched)
        self.assertIn("if ( Session_AndroidDisplayManaged() ) {", patched)
        self.assertIn('SetCVarInteger( "r_mode", -1 );', patched)
        self.assertIn('cvarSystem->GetCVarInteger( "r_screenFraction" ) > 100', patched)
        self.assertIn('cvarSystem->SetCVarInteger( "r_screenFraction", 100 );', patched)
        self.assertEqual(PATCHER.patch_session(patched), patched)

    def test_gui_patch_keeps_full_desktop_scale_and_uses_android_gles_scale(self):
        patched = PATCHER.patch_gui(gui_fixture())
        pc_start, pc_end = PATCHER.find_window_block(patched, "set_sys_supersample_val")
        android_start, android_end = PATCHER.find_window_block(patched, PATCHER.ANDROID_SCALE_WIDGET)
        pc_block = patched[pc_start:pc_end]
        android_block = patched[android_start:android_end]

        self.assertIn(PATCHER.GUI_MARKER, patched)
        self.assertIn('visible ( "gui::androidDisplayManaged" == 0 )', pc_block)
        self.assertIn('visible ( "gui::androidDisplayManaged" == 1 )', android_block)
        self.assertIn(f'choices\t"{PATCHER.UPSTREAM_SCALE_CHOICES}"', pc_block)
        self.assertIn(f'values\t"{PATCHER.UPSTREAM_SCALE_VALUES}"', pc_block)
        self.assertIn(f'choices\t"{PATCHER.ANDROID_SCALE_CHOICES}"', android_block)
        self.assertIn(f'values\t"{PATCHER.ANDROID_SCALE_VALUES}"', android_block)
        self.assertIn('cvar\t"r_screenFraction"', pc_block)
        self.assertIn('cvar\t"r_screenFraction"', android_block)
        self.assertEqual(PATCHER.patch_gui(patched), patched)

    def test_gui_patcher_migrates_v2_android_clipping_and_preserves_pc_supersampling(self):
        source = gui_fixture().replace(
            PATCHER.UPSTREAM_SCALE_CHOICES, PATCHER.ANDROID_SCALE_CHOICES
        ).replace(
            PATCHER.UPSTREAM_SCALE_VALUES, PATCHER.ANDROID_SCALE_VALUES
        )
        patched = PATCHER.patch_gui(source)
        pc_start, pc_end = PATCHER.find_window_block(patched, "set_sys_supersample_val")
        android_start, android_end = PATCHER.find_window_block(patched, PATCHER.ANDROID_SCALE_WIDGET)
        self.assertIn(PATCHER.UPSTREAM_SCALE_CHOICES, patched[pc_start:pc_end])
        self.assertIn(PATCHER.ANDROID_SCALE_CHOICES, patched[android_start:android_end])
        self.assertEqual(PATCHER.patch_gui(patched), patched)

    def test_android_scale_patcher_fails_closed_for_unknown_upstream_choices(self):
        source = gui_fixture().replace(
            PATCHER.UPSTREAM_SCALE_CHOICES, "10%;25%;50%;100%;175%"
        )
        with self.assertRaises(ValueError):
            PATCHER.patch_gui(source)

    def test_gui_patch_fails_closed_when_a_pc_display_control_is_missing(self):
        source = gui_fixture().replace("windowDef set_sys_b31\n{\n\tvisible 1\n}\n", "")
        with self.assertRaises(ValueError):
            PATCHER.patch_gui(source)

    def test_localization_value_update_requires_one_exact_key(self):
        path = Path("english_openq4.lang")
        source = '\t"#str_43150"\t"Old label"\n'
        updated = PATCHER.replace_localization_value(source, PATCHER.NATIVE_LABEL,
                                                     "New label", path)
        self.assertEqual(updated, '\t"#str_43150"\t"New label"\n')
        with self.assertRaisesRegex(ValueError, "Expected exactly one"):
            PATCHER.replace_localization_value(source + source, PATCHER.NATIVE_LABEL,
                                               "New label", path)

    def test_all_twelve_locales_receive_both_android_display_strings_once(self):
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-android-locale-") as temporary:
            directory = Path(temporary)
            for name in PATCHER.TRANSLATIONS:
                (directory / name).write_text('\t"#str_229973"\t"Native"\n', encoding="utf-8")
            PATCHER.patch_strings(directory)
            PATCHER.patch_strings(directory)
            for name, (label, hint) in PATCHER.TRANSLATIONS.items():
                text = (directory / name).read_text(encoding="utf-8")
                self.assertEqual(text.count(PATCHER.NATIVE_LABEL), 1)
                self.assertEqual(text.count(PATCHER.NATIVE_HINT), 1)
                self.assertIn(label, text)
                self.assertIn(hint, text)
            english = directory / "english_openq4.lang"
            stale = english.read_text(encoding="utf-8").replace(
                PATCHER.TRANSLATIONS["english_openq4.lang"][1],
                "Use Resolution Scale to adjust 3D quality.",
            )
            english.write_text(stale, encoding="utf-8")
            PATCHER.patch_strings(directory)
            self.assertIn(PATCHER.TRANSLATIONS["english_openq4.lang"][1],
                          english.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
