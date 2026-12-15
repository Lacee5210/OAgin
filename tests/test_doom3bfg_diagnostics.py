from __future__ import annotations

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Doom3BfgProcessDiagnosticsTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_isolated_process_writes_startup_and_failure_events_to_oagin_log(self):
        diagnostics = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgDiagnostics.java"
        )
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        for event in (
            "BFG_DIAGNOSTICS_INITIALIZED",
            "BFG_UNCAUGHT_EXCEPTION",
            "BFG_ACTIVITY_CREATED",
            "BFG_JNI_CALLBACK_REGISTER_START",
            "BFG_JNI_CALLBACK_REGISTER_COMPLETE",
            "BFG_GAME_DATA_READY",
            "BFG_SURFACE_CREATED",
            "BFG_SURFACE_CHANGED",
            "BFG_NATIVE_START_REQUESTED",
            "BFG_NATIVE_LIBRARY_CHECK",
            "BFG_NATIVE_INITIALIZATION_STARTED",
            "BFG_NATIVE_INITIALIZATION_RESULT",
            "BFG_NATIVE_THREAD_START_REQUESTED",
            "BFG_NATIVE_THREAD_STARTED",
            "BFG_NATIVE_START_FAILED",
            "BFG_LAUNCH_FAILURE",
        ):
            self.assertIn(event, diagnostics + activity)
        self.assertIn('"OAgin"', diagnostics)
        self.assertIn('"Logs"', diagnostics)
        self.assertIn('"oagin.log"', diagnostics)
        self.assertIn("context.getFilesDir()", diagnostics)
        self.assertIn("Environment.isExternalStorageManager()", diagnostics)
        self.assertIn("Files.isSymbolicLink", diagnostics)
        self.assertIn("Process.myPid()", diagnostics)

    def test_native_thread_creation_must_return_a_nonzero_handle(self):
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        self.assertIn("long nativeThread = Q3EJNI.StartThread();", activity)
        self.assertIn("if (nativeThread == 0L)", activity)
        self.assertIn("nativeThreadStarted = true;", activity)
        self.assertLess(
            activity.index("if (nativeThread == 0L)"),
            activity.index("nativeThreadStarted = true;"),
        )

    def test_native_init_diagnostics_resolves_base_from_activity_game_root(self):
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        start = activity.index("private void startNativeEngine")
        end = activity.index("private String commandLine", start)
        native_start = activity[start:end]
        self.assertIn('new File(gameRoot, "base").getAbsolutePath()', native_start)
        self.assertNotIn("base.getAbsolutePath()", native_start)

    def test_package_gate_hashes_diagnostics_and_requires_its_dex_class(self):
        host = self.read("scripts/verify_doom3bfg_android_host.py")
        apk = self.read("scripts/verify_oagin_arm64_apk.py")
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        self.assertIn("Doom3BfgDiagnostics.java", host)
        self.assertIn("androidHostJavaSha256", host)
        self.assertIn("Lcom/oagin/doom3bfg/Doom3BfgDiagnostics;", apk)
        self.assertIn("python3 scripts/verify_doom3bfg_android_host.py", workflow)
        self.assertNotIn("scripts/build_doom3bfg_android_arm64.sh", workflow)


if __name__ == "__main__":
    unittest.main()
