#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APK="${1:-$ROOT/app/build/outputs/apk/debug/app-debug.apk}"
[[ -s "$APK" ]] || { echo "ERROR: APK missing: $APK" >&2; exit 2; }

python3 - "$APK" <<'PYVERIFY'
import hashlib, json, pathlib, re, sys, zipfile
apk = pathlib.Path(sys.argv[1])
manifest_name = "assets/openjk/jk2mv/oagin-jk2mv-runtime.json"
with zipfile.ZipFile(apk) as zf:
    names = set(zf.namelist())
    if manifest_name not in names:
        raise SystemExit("ERROR: JK2MV runtime provenance manifest is missing from APK.")
    data = json.loads(zf.read(manifest_name))
    required = {
        "runtime": "JK2MV Jedi Outcast Multiplayer Android native runtime",
        "nativeBuildCompleted": True,
        "native16kAligned": True,
        "nativeBuildAbi": "arm64-v8a",
        "androidSdlHostVerified": False,
        "commercialGameDataBundled": False,
        "sdlSoname": "libOJK2.so",
        "sdlLoadLibraryNames": ["OJK2", "GL", "jk2mvmenu", "jk2mvmp"],
    }
    for key, expected in required.items():
        if data.get(key) != expected:
            raise SystemExit(f"ERROR: JK2MV manifest {key} mismatch: {data.get(key)!r}")
    expected_libs = {"libOJK2.so", "libGL.so", "libjk2mvmp.so", "libjk2mvmenu.so", "libc++_shared.so"}
    if set(data.get("nativeLibrariesExpected", [])) != expected_libs:
        raise SystemExit("ERROR: JK2MV manifest library inventory is incomplete.")
    if set(data.get("nativeLibrariesPackaged", [])) != expected_libs:
        raise SystemExit("ERROR: JK2MV packaged library inventory is incomplete.")
    hashes = data.get("nativeLibrarySha256", {})
    if set(hashes) != expected_libs:
        raise SystemExit("ERROR: JK2MV native SHA-256 inventory is incomplete.")
    for name in sorted(expected_libs):
        entry = "lib/arm64-v8a/" + name
        if entry not in names:
            raise SystemExit(f"ERROR: APK is missing {entry}.")
        if hashlib.sha256(zf.read(entry)).hexdigest() != hashes[name]:
            raise SystemExit(f"ERROR: JK2MV native library hash mismatch: {name}")

    expected_assets = {"assetsmv.pk3", "assetsmv2.pk3"}
    if set(data.get("runtimeAssetsExpected", [])) != expected_assets:
        raise SystemExit("ERROR: JK2MV runtime support asset inventory is incomplete.")
    asset_hashes = data.get("runtimeAssetSha256", {})
    if set(asset_hashes) != expected_assets:
        raise SystemExit("ERROR: JK2MV runtime support asset hashes are incomplete.")
    for name in sorted(expected_assets):
        entry = "assets/openjk/jk2mv/base/" + name
        if entry not in names:
            raise SystemExit(f"ERROR: APK is missing JK2MV support asset {entry}.")
        if hashlib.sha256(zf.read(entry)).hexdigest() != asset_hashes[name]:
            raise SystemExit(f"ERROR: JK2MV support asset hash mismatch: {name}")

    if "lib/arm64-v8a/libc++_shared.so" not in names:
        raise SystemExit("ERROR: shared NDK libc++ runtime is missing.")
    if any(n.startswith("lib/") and n.endswith(".so") and not n.startswith("lib/arm64-v8a/")
           for n in names):
        raise SystemExit("ERROR: APK contains an unexpected non-ARM64 native library.")
    if any(re.search(r"(^|/)base/assets[0-9]+\.pk3$", n, re.IGNORECASE) for n in names):
        raise SystemExit("ERROR: commercial Jedi game data has been bundled in the APK.")

    dex_names = [n for n in names if re.fullmatch(r"classes(?:[0-9]+)?\.dex", n)]
    dex = b"".join(zf.read(n) for n in dex_names)
    for symbol in (b"jk2mvmp", b"jk2mvmenu", b"jko-mp"):
        if symbol not in dex:
            raise SystemExit("ERROR: APK Java launcher is missing JK2MV routing symbol " + symbol.decode())

print("PASS: APK contains verified JK2MV client/menu libraries, SDL load order and runtime assets.")
print("PASS: hashes match the manifest; no commercial Jedi data is bundled.")
print("PENDING: install and smoke-test Jedi Outcast 1.02/1.03/1.04 multiplayer, touch, audio and lifecycle on device.")
PYVERIFY

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
if [[ -n "$SDK_ROOT" ]]; then
  ZIPALIGN="$SDK_ROOT/build-tools/36.0.0/zipalign"
  [[ -x "$ZIPALIGN" ]] || ZIPALIGN="$ZIPALIGN.exe"
else
  ZIPALIGN="$(command -v zipalign || true)"
fi
[[ -n "$ZIPALIGN" && -x "$ZIPALIGN" ]] || { echo "ERROR: zipalign is required." >&2; exit 4; }
"$ZIPALIGN" -c -P 16 4 "$APK"
echo "PASS: JK2MV APK packaging uses 16 KB ZIP alignment."
