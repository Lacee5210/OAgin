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

    def test_direct_caller_is_decompiled_and_decompiler_is_passed_explicitly(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("private void printReferences(Function function, DecompInterface decompiler)", source)
        self.assertIn("printReferences(function, decompiler);", source)
        self.assertIn("printCallerExpression(caller, function, decompiler);", source)
        self.assertIn("--- Decompiled caller expression for ", source)
        self.assertIn("Call expressions matched: ", source)

    def test_crash_region_control_flow_and_static_address_xrefs_are_reported(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("printControlFlowIntoCrashRegion(function, target);", source)
        self.assertIn("printDataAddressDetails(0x38350bf3L", source)
        self.assertIn("printDataAddressDetails(0x38350bf0L", source)
        self.assertIn("printDataAddressDetails(0x435c798L", source)

    def test_analysis_covers_both_renderer_object_producers_and_shared_consumer(self):
        workflow = (ROOT / ".github/workflows/quake4-renderer-crash-symbolication.yml").read_text(
            encoding="utf-8"
        )
        for address in ("0x3d4d84", "0x3d4dbc", "0x3d5034", "0x3d54e8", "0x3d2b98"):
            self.assertIn(address, workflow)


    def test_workflow_grep_error_gate_uses_single_shell_line_continuations(self):
        workflow = (ROOT / ".github/workflows/quake4-renderer-crash-symbolication.yml").read_text(
            encoding="utf-8"
        )
        lines = [
            line.rstrip()
            for line in workflow.splitlines()
            if "grep -Fq" in line and "GHIDRA_LOG" in line and "ERROR" in line
        ]
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertTrue(line.endswith("\\"), line)
            self.assertFalse(line.endswith("\\\\"), line)

    def test_cfg_scan_covers_both_sides_of_fault_and_post_script_failure_is_fatal(self):
        source = SCRIPT.read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/quake4-renderer-crash-symbolication.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("target.subtract(0x1000)", source)
        self.assertIn("target.add(0x1000)", source)
        self.assertIn("instruction.getFallThrough()", source)
        self.assertIn("ERROR REPORT SCRIPT ERROR", workflow)
        self.assertIn("Q4 crash address symbolication complete.", workflow)
        self.assertIn("--- x20 final add target ---", workflow)


if __name__ == "__main__":
    unittest.main()
