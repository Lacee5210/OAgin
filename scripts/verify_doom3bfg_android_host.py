#!/usr/bin/env python3
"""Verify the OAgin BFG Android host before marking its package launch-ready.

This is a package-stage source/provenance gate. It does not claim that a real
commercial installation launches or that gameplay has passed on a device.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "doom3bfg-runtime"
APP = ROOT / "app"
MANIFEST = MODULE / "src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
NATIVE = MODULE / "src/main/jniLibs/arm64-v8a"
EXPECTED_LIBRARIES = {
    "libRBDoom3BFG.so",
    "libq3eloader.so",
    "libc++_shared.so",
}

HOST_FILES = (
    "src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java",
    "src/main/java/com/oagin/doom3bfg/Doom3BfgDiagnostics.java",
    "src/main/java/com/oagin/doom3bfg/runtime/Q3E.java",
    "src/main/java/com/oagin/doom3bfg/runtime/Q3EJNI.java",
    "src/main/java/com/oagin/doom3bfg/runtime/Q3EMain.java",
    "src/main/java/com/oagin/doom3bfg/runtime/Q3EView.java",
    "src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java",
    "src/main/java/com/oagin/doom3bfg/runtime/KeyCodesD3BFG.java",
    "src/main/java/com/oagin/doom3bfg/runtime/sdl/SDL.java",
    "src/main/java/com/oagin/doom3bfg/runtime/sdl/SDLActivity.java",
    "src/main/java/com/oagin/doom3bfg/runtime/sdl/SDLControllerManager.java",
    "src/main/java/com/oagin/doom3bfg/runtime/sdl/Q3ESDL.java",
)


def fail(message: str) -> None:
    raise SystemExit("FAIL: " + message)


def read(path: Path) -> str:
    if not path.is_file():
        fail(f"required BFG Android host source is missing: {path.relative_to(ROOT)}")
    return path.read_text(encoding="utf-8")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require(text: str, fragment: str, label: str) -> None:
    if fragment not in text:
        fail(f"{label}: missing required source contract {fragment!r}")


def main() -> int:
    if not MANIFEST.is_file():
        fail("BFG provenance manifest is missing")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("schemaVersion") != 1:
        fail("unsupported BFG provenance schema")
    if manifest.get("upstreamBfgVersion") != "1.4.0":
        fail("pinned RBDoom3BFG source version is not 1.4.0")
    if manifest.get("nativeBuildCompleted") is not True:
        fail("BFG ARM64 native build is not attested")
    if manifest.get("native16kAligned") is not True:
        fail("BFG 16 KB ELF alignment has not passed")
    if manifest.get("nativeSonameInventoryVerified") is not True:
        fail("BFG SONAME/dependency inventory is not attested")
    if manifest.get("nativeBuildAbi") != "arm64-v8a":
        fail("BFG native ABI is not arm64-v8a")
    if manifest.get("nativeBuildNdkVersion") != "28.2.13676358":
        fail("BFG native build is not pinned to NDK r28c")
    if manifest.get("q3eJniNamespaceRelocated") is not True:
        fail("BFG Q3E JNI namespace relocation is not attested")
    if manifest.get("q3eJniPackage") != "com.oagin.doom3bfg.runtime":
        fail("BFG JNI package is not OAgin-owned")
    if manifest.get("commercialGameDataBundled") is not False:
        fail("commercial BFG game data must not be bundled")

    expected = manifest.get("nativeLibrariesExpected")
    packaged = manifest.get("nativeLibrariesPackaged")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(expected, list) or set(expected) != EXPECTED_LIBRARIES:
        fail("BFG expected native inventory differs from the verified three-library bundle")
    if not isinstance(packaged, list) or set(packaged) != EXPECTED_LIBRARIES:
        fail("BFG packaged native inventory differs from the verified three-library bundle")
    if not isinstance(hashes, dict) or set(hashes) != EXPECTED_LIBRARIES:
        fail("BFG native SHA-256 inventory is incomplete")
    for name in sorted(EXPECTED_LIBRARIES):
        path = NATIVE / name
        if not path.is_file() or path.is_symlink():
            fail(f"BFG library is not a regular extracted file: {name}")
        if sha256(path) != hashes[name]:
            fail(f"BFG library SHA-256 mismatch: {name}")

    java_files = {name: read(MODULE / name) for name in HOST_FILES}
    activity = java_files["src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"]
    diagnostics = java_files["src/main/java/com/oagin/doom3bfg/Doom3BfgDiagnostics.java"]
    jni = java_files["src/main/java/com/oagin/doom3bfg/runtime/Q3EJNI.java"]
    callbacks = java_files["src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java"]
    manifest_xml = read(MODULE / "src/main/AndroidManifest.xml")

    require(activity, "public final class Doom3BfgActivity extends Q3EMain implements SurfaceHolder.Callback",
            "BFG Activity")
    for fragment in ("Q3EJNI.setCallbackObject(callbacks)", "Q3EJNI.PreInit(", "Q3EJNI.init(",
                     "Q3EJNI.StartThread()", "Q3EJNI.OnPause()", "Q3EJNI.OnResume()",
                     "Q3EJNI.NotifyExit()", "Q3EJNI.StopThread()", "Q3EJNI.shutdown()"):
        require(activity, fragment, "BFG Activity lifecycle")
    require(activity, "OaginTouchControlsView", "BFG touch-control bridge")
    require(activity, "new EngineInputSink()", "BFG touch-control input sink")
    touch_source = read(ROOT / "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java")
    require(touch_source, "public class OaginTouchControlsView", "shared OAgin touch-control implementation")
    require(touch_source, "interface InputSink", "shared OAgin touch input contract")
    require(activity, "nativeLibraryDir", "BFG extracted native-library lookup")
    require(activity, "getWindowManager().getDefaultDisplay()", "BFG API 29 display refresh-rate lookup")
    require(activity, "Doom3BfgDiagnostics.initialize(this)", "BFG isolated-process diagnostics initialization")
    for event in ("BFG_ACTIVITY_CREATED", "BFG_SURFACE_CHANGED", "BFG_NATIVE_INITIALIZATION_STARTED",
                  "BFG_NATIVE_INITIALIZATION_RESULT", "BFG_NATIVE_THREAD_STARTED", "BFG_LAUNCH_FAILURE"):
        require(activity, event, "BFG lifecycle diagnostics")
    for fragment in ("BFG_UNCAUGHT_EXCEPTION", "Environment.isExternalStorageManager()",
                     "context.getFilesDir()", "oagin.log", "isSymbolicLink"):
        require(diagnostics, fragment, "BFG isolated-process log writer")

    require(jni, "System.loadLibrary(\"q3eloader\")", "BFG JNI loader")
    for method in ("setCallbackObject", "init", "PreInit", "StartThread", "SetSurface",
                   "PushKeyEvent", "PushAnalogEvent", "PushMouseEvent", "NotifyExit", "StopThread"):
        declaration = (
            r"(?m)^\s*public\s+static\s+native\s+"
            r"[\w<>\[\].?]+\s+" + re.escape(method) + r"\s*\("
        )
        if not re.search(declaration, jni):
            fail(f"BFG Q3EJNI native declaration is missing: {method}")

    callback_methods = (
        "init", "writeAudio", "writeAudio_array", "setState", "PullEvent", "GrabMouse",
        "SetupSmoothJoystick", "CopyToClipboard", "GetClipboardText", "ShowToast",
        "OpenVKB", "CloseVKB", "OpenURL", "OpenDialog", "Finish", "Backtrace",
        "ShowCursor", "CopyDLLToCache", "RequestPermission",
    )
    for method in callback_methods:
        if not re.search(r"\bpublic\s+(?:(?:synchronized|final)\s+)*(?:[\w<>\[\].?]+)\s+"
                         + re.escape(method) + r"\s*\(", callbacks):
            fail(f"BFG JNI callback surface is missing: {method}")

    require(manifest_xml, 'android:name="com.oagin.doom3bfg.Doom3BfgActivity"',
            "BFG manifest Activity")
    require(manifest_xml, 'android:process=":doom3bfg"', "BFG isolated Android process")
    require(manifest_xml, 'android:exported="false"', "BFG non-exported Activity")

    app_main = read(APP / "src/main/java/com/oagin/app/MainActivity.java")
    registry = read(APP / "src/main/java/com/oagin/app/engine/EngineRegistry.java")
    adapter = read(APP / "src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeAdapter.java")
    launch_plan = read(APP / "src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgLaunchPlan.java")
    inspector = read(APP / "src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgResourceInspector.java")
    stager = read(APP / "src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgGameDataStager.java")
    require(registry, "new Doom3BfgRuntimeAdapter()", "BFG registry adapter")
    require(app_main, "Doom3BfgRuntimeAdapter.initialize(getApplicationContext())", "BFG adapter initialization")
    require(app_main, "launchDoom3BfgProfile", "BFG profile launch route")
    require(app_main, "Doom3BfgGameDataStager.importBase", "BFG profile data importer")
    require(launch_plan, "Doom3BfgResourceInspector.validateBase(base)", "BFG launch-plan data validation")
    require(inspector, "RESOURCE_FILE_MAGIC = 0xD000000D", "BFG resource format inspector")
    require(stager, "game-incoming-next", "BFG transactional import path")
    require(stager, "game-incoming-previous", "BFG previous-import rollback")
    require(stager, "Doom3BfgResourceInspector.validateBase(base)", "BFG import validation")
    require(app_main, '"game-incoming-next/" + suffix', "BFG full base-tree mapping")

    # Record the exact Java host source set that this package is about to compile.
    digest = hashlib.sha256()
    source_names = []
    for name in sorted(HOST_FILES):
        path = MODULE / name
        source_names.append(name)
        digest.update(name.encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    manifest["androidHostJavaFiles"] = source_names
    manifest["androidHostJavaSha256"] = digest.hexdigest()
    manifest["androidLaunchHostIntegrated"] = True
    manifest["androidTouchControlsIntegrated"] = True
    manifest["gameDataInspectorIntegrated"] = True
    manifest["status"] = "runtime-package-verified-device-smoke-pending"
    # A real installation and gameplay smoke test is an independent device gate.
    manifest["androidDeviceSmokeTested"] = False
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print("PASS: BFG native files are extracted ARM64 binaries with matching attested hashes.")
    print("PASS: OAgin BFG Activity, JNI declarations/callbacks, isolated process and touch bridge are present.")
    print("PASS: BFG full-base importer, transactional rollback and .resources validation are wired into the launcher.")
    print("PASS: BFG host integration attested for APK packaging; physical-device launch/gameplay remains pending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
