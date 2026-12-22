#!/usr/bin/env python3
"""Verify the RTCW AAR and attest the isolated SDL Java/JNI host."""
from __future__ import annotations
import argparse, hashlib, json, re, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

LIBS = (
    "libRTCWSL.so", "libRTCWGL.so", "libRTCWMain.so",
    "libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so", "libc++_shared.so",
)
CLASSES = (
    "com/oagin/rtcw/sdl/SDLActivity.class",
    "com/oagin/rtcw/RtcwLaunchActivity.class",
    "com/oagin/rtcw/RtcwSdlActivity.class",
    "com/oagin/rtcw/RtcwGameDataValidator.class",
)
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"

def read_aar(path: Path) -> tuple[dict, str]:
    if not path.is_file() or path.stat().st_size <= 0:
        raise SystemExit(f"RTCW AAR is missing or empty: {path}")
    try:
        with zipfile.ZipFile(path) as aar:
            names = set(aar.namelist())
            for lib in LIBS:
                if f"jni/arm64-v8a/{lib}" not in names:
                    raise SystemExit(f"RTCW AAR is missing jni/arm64-v8a/{lib}")
            for required in ("classes.jar", "AndroidManifest.xml", "assets/rtcw/oagin-rtcw-runtime.json"):
                if required not in names: raise SystemExit(f"RTCW AAR is missing {required}")
            manifest = json.loads(aar.read("assets/rtcw/oagin-rtcw-runtime.json").decode("utf-8"))
            xml = ET.fromstring(aar.read("AndroidManifest.xml"))
            classes_data = aar.read("classes.jar")
    except (OSError, zipfile.BadZipFile, KeyError, ValueError, ET.ParseError) as exc:
        raise SystemExit(f"Could not inspect RTCW AAR: {exc}") from exc
    import io
    try:
        with zipfile.ZipFile(io.BytesIO(classes_data)) as jar:
            class_names = set(jar.namelist())
    except zipfile.BadZipFile as exc:
        raise SystemExit("RTCW classes.jar is invalid.") from exc
    missing = sorted(set(CLASSES) - class_names)
    if missing: raise SystemExit("RTCW AAR misses host classes: " + ", ".join(missing))
    app = xml.find("application")
    if app is None: raise SystemExit("RTCW AAR manifest has no application element.")
    activities = {a.get(ANDROID_NS + "name"): a for a in app.findall("activity")}
    for cls in ("com.oagin.rtcw.RtcwLaunchActivity", "com.oagin.rtcw.RtcwSdlActivity"):
        activity = activities.get(cls)
        if activity is None: raise SystemExit(f"RTCW AAR manifest does not declare {cls}.")
        if activity.get(ANDROID_NS + "exported") != "false": raise SystemExit(f"RTCW Activity must be non-exported: {cls}")
        if activity.get(ANDROID_NS + "process") != ":rtcw": raise SystemExit(f"RTCW Activity must use :rtcw: {cls}")
    if activities["com.oagin.rtcw.RtcwSdlActivity"].get(ANDROID_NS + "screenOrientation") != "sensorLandscape":
        raise SystemExit("RTCW SDL Activity is not sensor-landscape.")
    if manifest.get("engineId") != "rtcw" or manifest.get("schemaVersion") != 1:
        raise SystemExit("RTCW AAR manifest identity/schema is invalid.")
    if manifest.get("nativeBuildCompleted") is not True or manifest.get("native16kAligned") is not True:
        raise SystemExit("RTCW AAR cannot attest host before the native build passes.")
    if manifest.get("nativeBuildAbi") != "arm64-v8a" or manifest.get("commercialGameDataBundled") is not False:
        raise SystemExit("RTCW AAR manifest ABI or commercial-data policy is invalid.")
    if sorted(manifest.get("nativeLibrariesExpected", [])) != sorted(LIBS):
        raise SystemExit("RTCW expected native library inventory is incomplete.")
    if sorted(manifest.get("nativeLibrariesPackaged", [])) != sorted(LIBS):
        raise SystemExit("RTCW packaged native library inventory is incomplete.")
    hashes = manifest.get("nativeLibrarySha256", {})
    for lib in LIBS:
        if not re.fullmatch(r"[0-9a-f]{64}", str(hashes.get(lib, ""))):
            raise SystemExit(f"RTCW manifest has no valid SHA-256 for {lib}.")
    if manifest.get("androidSdlJavaSourceCount", 0) <= 0 or manifest.get("androidSdlNativeSourceCount", 0) <= 0:
        raise SystemExit("RTCW manifest has no relocated SDL Java/JNI source evidence.")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return manifest, digest

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--aar", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args()
    manifest, digest = read_aar(args.aar.resolve())
    mf = args.manifest.resolve()
    if not mf.is_file(): raise SystemExit(f"RTCW source manifest is missing: {mf}")
    source = json.loads(mf.read_text(encoding="utf-8"))
    if args.verify_only:
        if manifest.get("androidActivityImported") is not True or manifest.get("androidSdlHostVerified") is not True:
            raise SystemExit("RTCW final AAR has not been host-attested.")
        if manifest.get("androidSdlJavaPackageVerified") != "com.oagin.rtcw.sdl":
            raise SystemExit("RTCW final AAR SDL Java/JNI namespace attestation is missing.")
        if source != manifest: raise SystemExit("RTCW final AAR manifest differs from the attested source manifest.")
        print(f"PASS: final RTCW AAR host/classes/manifest/native inventory verified ({digest}).")
        return 0
    if source.get("nativeLibrarySha256") != manifest.get("nativeLibrarySha256"):
        raise SystemExit("RTCW AAR library hashes differ from the current source manifest.")
    manifest.update({
        "androidActivityImported": True,
        "androidSdlHostVerified": True,
        "androidSdlJavaPackageVerified": "com.oagin.rtcw.sdl",
        "androidAarHostSha256": digest,
    })
    mf.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("PASS: RTCW AAR contains the isolated SDL host, private Activities and seven native libraries.")
    print("Updated source manifest; rebuild the AAR once to embed the final host attestation.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())