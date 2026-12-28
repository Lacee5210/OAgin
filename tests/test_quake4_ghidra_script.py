from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/ghidra/Quake4CrashAddressAnalysis.java"


class Quake4GhidraScriptTests(unittest.TestCase):
    def test_decompiled_caller_is_split_on_real_java_newlines(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn(r'.split("\\r?\\n")', source)
        self.assertNotIn(r'.split("\\\\r?\\\\n")', source)

    def test_direct_caller_is_decompiled_and_call_arguments_are_reported(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("printCallerExpression(caller, function, decompiler);", source)
        self.assertIn("--- Decompiled caller expression for ", source)
        self.assertIn("Call expressions matched: ", source)

    def test_crash_region_control_flow_and_static_address_xrefs_are_reported(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("printControlFlowIntoCrashRegion(function, target);", source)
        self.assertIn("printDataAddressDetails(0x38350bf3L", source)
        self.assertIn("printDataAddressDetails(0x38350bf0L", source)


if __name__ == "__main__":
    unittest.main()
