from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class GzdoomImportTests(unittest.TestCase):
    def test_pinned_moga_sdk_jar_is_copied_from_upstream_repository_libs(self):
        importer = (ROOT / 'scripts/import_gzdoom_runtime.sh').read_text(encoding='utf-8')
        gradle = (ROOT / 'gzdoom-touchcontrols/build.gradle').read_text(encoding='utf-8')

        self.assertIn('MOGA_CONTROLLER_JAR="$SOURCE/libs/com.bda.controller.jar"', importer)
        self.assertIn('if [[ ! -s "$MOGA_CONTROLLER_JAR" ]]', importer)
        self.assertIn('find "$SOURCE/libs"', importer)
        self.assertIn('"$ROOT/gzdoom-touchcontrols/libs/"', importer)
        self.assertIn('test -s "$ROOT/gzdoom-touchcontrols/libs/com.bda.controller.jar"', importer)
        self.assertIn("fileTree(dir: 'libs', include: ['*.jar'])", gradle)


if __name__ == '__main__':
    unittest.main()
