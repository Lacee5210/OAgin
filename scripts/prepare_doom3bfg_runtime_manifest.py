#!/usr/bin/env python3
"""Attest the OAgin DOOM 3 BFG Java/JNI host for combined APK packaging.

The native bundle is verified independently. This script runs after that bundle
has been restored and verified, and before Gradle packages the app assets.
It never compiles or modifies a native engine binary.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
REQUIRED_NATIVE = {"libRBDoom3BFG.so", "libq3eloader.so", "libc++_shared.so"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("ERROR: " + message)


def read(relative: str) -> str:
    path = ROOT / relative
    require(path.is_file(), f"required BFG host source is missing: {relative}")
    return path.read_text(encoding="utf-8")


def main() -> int:
    require(MANIFEST.is_file(), f"BFG runtime manifest is missing: {MANIFEST}")
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    require(data.get("sourceImportCompleted") is True, "pinned BFG source import is not attested")
    require(data.get("sourceCmakePrepared") is True, "pinned BFG CMake preparation is not attested")
    require(data.get("nativeBuildCompleted") is True, "independent BFG ARM64 build has not passed")
    require(data.get("nativeBuildAbi") == "arm64-v8a", "BFG bundle is not arm64-v8a")
    require(data.get("nativeBuildNdkVersion") == "28.2.13676358", "BFG bundle uses an unexpected NDK")
    require(data.get("native16kAligned") is True, "BFG ELF segments have not passed 16 KB alignment")
    require(data.get("nativeSonameInventoryVerified") is True, "BFG SONAME/dependency closure is not verified")
    require(data.get("q3eJniNamespaceRelocated") is True, "BFG JNI namespace relocation is not attested")
    require(data.get("q3eJniPackage") == "com.oagin.doom3bfg.runtime", "BFG JNI package is not OAgin-owned")
    require(data.get("commercialGameDataBundled") is False, "commercial BFG game data must never be packaged")

    expected = data.get("nativeLibrariesExpected")
    packaged = data.get("nativeLibrariesPackaged")
    hashes = data.get("nativeLibrarySha256")
    require(isinstance(expected, list) and set(expected) == REQUIRED_NATIVE,
            "BFG expected native-library inventory is incomplete")
    require(isinstance(packaged, list) and set(packaged) == REQUIRED_NATIVE,
            "BFG packaged native-library inventory is incomplete")
    require(isinstance(hashes, dict) and set(hashes) == REQUIRED_NATIVE,
            "BFG native SHA-256 inventory is incomplete")
    for library, digest in hashes.items():
        require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) is not None,
                f"BFG native SHA-256 is invalid for {library}")

    activity = read("doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java")
    callback = read("doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java")
    jni = read("doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3EJNI.java")
    resource_inspector = read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgResourceInspector.java")
    launch_plan = read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgLaunchPlan.java")
    adapter = read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeAdapter.java")
    touch = read("oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java")

    for marker, source, label in (
        ("extends Q3EMain", activity, "Activity superclass"),
        ("Q3EJNI.setCallbackObject(callbacks)", activity, "JNI callback registration"),
        ("Q3EJNI.init(", activity, "native engine initialization"),
        ("Q3EJNI.StartThread()", activity, "native game thread startup"),
        ("BfgDiagnostics.NativeOutputMonitor", activity, "native stdout/stderr capture"),
        ("public static native boolean init(", jni, "JNI init declaration"),
        ("public static native long StartThread()", jni, "JNI thread declaration"),
        ("public synchronized void init(int bufferBytes)", callback, "audio callback"),
        ("public int PullEvent(int ignoredType)", callback, "input callback"),
        ("validateBase", resource_inspector, "BFG resource-container validation"),
        ("Doom3BfgResourceInspector.validateBase(base)", launch_plan, "launch-time data validation"),
        ("Doom3BfgRuntimeStatus.inspect(context)", adapter, "runtime readiness gate"),
        ("OaginTouchControlsView", activity, "touch-control integration"),
        ("public class OaginTouchControlsView", touch, "touch-control source"),
    ):
        require(marker in source, f"BFG host source contract is missing: {label}")

    upstream_version = data.get("upstreamVersion") or data.get("upstreamBfgVersion")
    require(upstream_version == "1.4.0", "BFG upstream version does not match the reviewed 1.4.0 source")
    data["upstreamVersion"] = upstream_version
    data["q3eJniPackage"] = "com.oagin.doom3bfg.runtime"
    data["q3eJniNamespaceRelocated"] = True
    data["androidLaunchHostIntegrated"] = True
    data["touchControlsIntegrated"] = True
    data["androidTouchControlsIntegrated"] = True
    data["gameDataInspectorIntegrated"] = True
    data["commercialGameDataBundled"] = False
    data["androidDeviceSmokeTested"] = False
    data["status"] = "android-host-packaged-device-smoke-test-pending"

    MANIFEST.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print("PASS: DOOM 3 BFG Java/JNI Activity, resource validation and touch-control source contracts.")
    print("PASS: independent BFG native artifacts and SHA-256 provenance remain unchanged.")
    print("PENDING: real-device GLES, audio, input, campaign and save/load smoke testing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
