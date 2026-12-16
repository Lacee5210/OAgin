import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class GzdoomDeviceValidationTests(unittest.TestCase):
    def test_0560_gzdoom_device_result_is_recorded_against_immutable_native_release(self):
        manifest = json.loads(
            (ROOT / "gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json").read_text(encoding="utf-8")
        )
        result = manifest["deviceSmokeTest"]
        self.assertTrue(manifest["androidDeviceSmokeTested"])
        self.assertEqual(result["result"], "user-confirmed-working")
        self.assertEqual(result["appRelease"], "0.5.60")
        self.assertEqual(result["appVersionCode"], 68)
        self.assertEqual(result["device"], "HONOR CRT-NX1")
        self.assertEqual(result["androidApi"], 35)
        self.assertEqual(result["nativeEngineRunId"], 49753493713)
        self.assertEqual(
            result["nativeEngineRelease"],
            "oagin-engine-gzdoom-49753493713",
        )
        self.assertIn("GZDOOM_ACTIVITY_PREFLIGHT", result["evidence"])
        self.assertIn("ENGINE_ACTIVITY_HANDOFF", result["evidence"])


if __name__ == "__main__":
    unittest.main()
