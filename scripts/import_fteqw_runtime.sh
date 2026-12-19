#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ARCHIVE="${OAGIN_FTEQW_ARCHIVE:-$ROOT/third_party/sources/fteqw-master.zip}"
SOURCE_DIR="${OAGIN_FTEQW_SOURCE_DIR:-}"
MODULE="$ROOT/fteqw-runtime"
ASSET_ROOT="$MODULE/src/main/assets/fte"
JAVA_TARGET="$MODULE/src/main/java/com/fteqw/FTENativeActivity.java"

if [[ ! -f "$ARCHIVE" ]]; then
  echo "FTEQW source archive not found: $ARCHIVE" >&2
  exit 2
fi
if [[ -z "$SOURCE_DIR" ]]; then
  SOURCE_DIR="$ROOT/third_party/fteqw-master"
  rm -rf "$SOURCE_DIR"
  mkdir -p "$SOURCE_DIR"
  python3 - "$ARCHIVE" "$SOURCE_DIR" <<'PY'
import pathlib, sys, zipfile
archive, target = map(pathlib.Path, sys.argv[1:])
target.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(archive) as z:
    bad = z.testzip()
    if bad:
        raise SystemExit(f"Corrupt ZIP member: {bad}")
    names = [pathlib.PurePosixPath(name) for name in z.namelist()]
    if not names or not names[0].parts:
        raise SystemExit("FTEQW archive has no root directory.")
    root = names[0].parts[0]
    for info, member in zip(z.infolist(), names):
        if member.is_absolute() or ".." in member.parts or not member.parts or member.parts[0] != root:
            raise SystemExit(f"Unsafe or unexpected FTEQW archive path: {info.filename}")
        relative_parts = member.parts[1:]
        if not relative_parts:
            continue
        destination = target.joinpath(*relative_parts).resolve()
        if target.resolve() not in destination.parents and destination != target.resolve():
            raise SystemExit(f"FTEQW archive entry escapes extraction root: {info.filename}")
        if info.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(z.read(info))
PY
fi

for required in \
  "$SOURCE_DIR/CMakeLists.txt" \
  "$SOURCE_DIR/LICENSE" \
  "$SOURCE_DIR/engine/droid/src/com/fteqw/FTENativeActivity.java" \
  "$SOURCE_DIR/engine/droid/fte.cfg" \
  "$SOURCE_DIR/engine/droid/configs/touch.cfg"; do
  [[ -f "$required" ]] || { echo "Required FTEQW source file is missing: $required" >&2; exit 3; }
done

python3 - "$ARCHIVE" "$SOURCE_DIR" <<'PY'
import hashlib, os, pathlib, sys, zipfile
archive, source = map(pathlib.Path, sys.argv[1:])
source = source.resolve()
expected = set()
with zipfile.ZipFile(archive) as z:
    names = [pathlib.PurePosixPath(name) for name in z.namelist()]
    if not names or not names[0].parts:
        raise SystemExit("FTEQW source archive has no root folder.")
    checked = 0
    root_name = names[0].parts[0]
    for info, member in zip(z.infolist(), names):
        if member.is_absolute() or ".." in member.parts or not member.parts or member.parts[0] != root_name:
            raise SystemExit(f"Unsafe or unexpected FTEQW archive path: {info.filename}")
        if info.is_dir():
            continue
        relative = pathlib.Path(*member.parts[1:])
        if relative in expected:
            raise SystemExit(f"Duplicate source archive path: {relative}")
        expected.add(relative)
        path = (source / relative).resolve()
        if source not in path.parents or not path.is_file():
            raise SystemExit(f"Source tree does not match retained archive; missing/unsafe file: {relative}")
        if hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(z.read(info)).digest():
            raise SystemExit(f"Source tree differs from retained archive at: {relative}")
        checked += 1
if checked == 0:
    raise SystemExit("FTEQW source archive contains no source files.")
# Explicit source overrides may contain a .git checkout, but no extra files or symlinks
# are accepted because they could alter the native build outside the retained archive.
actual = set()
for current, dirs, files in os.walk(source, followlinks=False):
    here = pathlib.Path(current)
    dirs[:] = [name for name in dirs if name != ".git"]
    for name in list(dirs):
        item = here / name
        if item.is_symlink():
            raise SystemExit(f"Unexpected symlink in FTEQW source tree: {item.relative_to(source)}")
    for name in files:
        item = here / name
        if item.is_symlink():
            raise SystemExit(f"Unexpected symlink in FTEQW source tree: {item.relative_to(source)}")
        actual.add(item.relative_to(source))
extra = sorted(str(path) for path in actual - expected)
missing = sorted(str(path) for path in expected - actual)
if extra or missing:
    details = []
    if extra: details.append("unexpected=" + ", ".join(extra[:12]))
    if missing: details.append("missing=" + ", ".join(missing[:12]))
    raise SystemExit("FTEQW source tree inventory differs from retained archive: " + "; ".join(details))
print(f"Verified {checked} source files and exact file inventory against retained FTEQW archive.")
PY

# Invalidate old success state before changing any runtime source/resource files.
python3 - "$ASSET_ROOT/oagin-fteqw-runtime.json" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
if p.is_file():
    data = json.loads(p.read_text())
    data.update(nativeBuildCompleted=False, nativeBuildAbi="", nativeBuildMethod="", native16kAligned=False,
                nativeLibrariesPackaged=[], androidApi29Verified=False)
    p.write_text(json.dumps(data, indent=2) + "\n")
PY
rm -f "$MODULE/src/main/jniLibs/arm64-v8a/libftedroid.so"

mkdir -p "$(dirname "$JAVA_TARGET")" "$ASSET_ROOT/configs" "$ASSET_ROOT/res/drawable" \
  "$ROOT/third_party/licenses/fteqw" "$MODULE/src/main/jniLibs/arm64-v8a"
cp "$SOURCE_DIR/engine/droid/src/com/fteqw/FTENativeActivity.java" "$JAVA_TARGET"
python3 - "$JAVA_TARGET" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
anchor = 'startup(getAbsolutePath(getExternalFilesDir(null)), getNativeLibraryDirectory());'
replacement = '''android.content.Intent launchIntent = getIntent();
		String runtimeDirectory = launchIntent == null ? null
				: launchIntent.getStringExtra("oagin.fteqw.runtime_directory");
		if (runtimeDirectory == null || runtimeDirectory.length() == 0)
			runtimeDirectory = getAbsolutePath(getExternalFilesDir(null));
		startup(runtimeDirectory, getNativeLibraryDirectory());
		handleIntent(launchIntent);'''
if anchor in s:
    s = s.replace(anchor + "\n\t\thandleIntent(getIntent());", replacement, 1)
elif 'oagin.fteqw.runtime_directory' not in s:
    raise SystemExit("Could not safely locate the FTEQW startup call to patch.")
old = '''	private void handleIntent(android.content.Intent intent)
	{
		String s = intent.getScheme();
		if (s=="content")
		{
			android.database.Cursor cursor = this.getContentResolver().query(intent.getData(), null, null, null, null);
			cursor.moveToFirst();   
			String myloc = cursor.getString(0);
			cursor.close();
		}
		else
			openfile(intent.getDataString());
	}'''
new = '''	private void handleIntent(android.content.Intent intent)
	{
		// OAgin stages external SAF documents before launch; a normal launch has no VIEW URI.
		// Avoid passing a null jstring to JNI and avoid Java String identity comparisons.
		if (intent == null || intent.getDataString() == null)
			return;
		openfile(intent.getDataString());
	}'''
if old in s:
    s = s.replace(old, new, 1)
elif 'Avoid passing a null jstring to JNI' not in s:
    raise SystemExit("Could not safely locate the FTEQW intent handler to patch.")
if 'OAgin integration patch' not in s:
    s = '// OAgin integration patch (2026-11-20): runtime path hand-off and null-safe launch intent. Not submitted upstream.\n' + s
p.write_text(s, encoding="utf-8")
PY
python3 "$ROOT/tools/harden_fteqw_activity.py" "$JAVA_TARGET"

cp "$SOURCE_DIR/engine/droid/fte.cfg" "$ASSET_ROOT/fte.cfg"

# OAgin Android orientation policy: preserve the landscape game/EGL coordinate system
# even when the retained upstream archive is imported again. The asset manifest is
# generated below, after this deterministic app-owned override has been applied.
python3 - "$ASSET_ROOT/fte.cfg" <<'PY'
from pathlib import Path
import re, sys

path = Path(sys.argv[1])
lines = path.read_bytes().splitlines(keepends=True)
lines = [line for line in lines if not re.match(rb"^\\s*sys_orientation(?:\\s|$)", line)]
prefix = b'sys_orientation "landscape" // OAgin Android game and EGL surface stay landscape\\n'
path.write_bytes(prefix + b"".join(lines))
PY

cp "$SOURCE_DIR/engine/droid/configs/touch.cfg" "$ASSET_ROOT/configs/touch.cfg"
rm -f "$ASSET_ROOT/res/drawable"/touch_*.tga
for image in touch_attack.tga touch_jump.tga touch_moveback.tga touch_moveforward.tga \
             touch_moveleft.tga touch_moveright.tga touch_turnleft.tga touch_turnright.tga; do
  [[ -s "$SOURCE_DIR/engine/droid/res/drawable/$image" ]] || { echo "Required FTEQW touch asset missing: $image" >&2; exit 4; }
  cp "$SOURCE_DIR/engine/droid/res/drawable/$image" "$ASSET_ROOT/res/drawable/$image"
done
cp "$SOURCE_DIR/LICENSE" "$ROOT/third_party/licenses/fteqw/LICENSE"

ARCHIVE_SHA256="$(sha256sum "$ARCHIVE" | awk '{print $1}')"
python3 - "$ASSET_ROOT" "$ARCHIVE_SHA256" <<'PY'
from pathlib import Path
import hashlib, json, sys
assets = Path(sys.argv[1])
archive_hash = sys.argv[2]
required = [
    "fte.cfg", "configs/touch.cfg",
    "res/drawable/touch_attack.tga", "res/drawable/touch_jump.tga",
    "res/drawable/touch_moveback.tga", "res/drawable/touch_moveforward.tga",
    "res/drawable/touch_moveleft.tga", "res/drawable/touch_moveright.tga",
    "res/drawable/touch_turnleft.tga", "res/drawable/touch_turnright.tga",
]
hashes = {}
for relative in required:
    path = assets / relative
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"Missing or empty FTEQW Android asset: {path}")
    hashes[f"fte/{relative}"] = hashlib.sha256(path.read_bytes()).hexdigest()
manifest = {
    "schemaVersion": 1,
    "runtime": "FTEQW Android native runtime",
    "upstreamRepository": "https://github.com/fte-team/fteqw",
    "sourceArchive": "third_party/sources/fteqw-master.zip",
    "sourceArchiveSha256": archive_hash,
    "sourceRevisionLabel": "supplied upstream source archive; content matched exactly by import script",
    "oaginModuleMinSdk": 29,
    "nativeLibrariesExpected": ["libftedroid.so"],
    "nativeLibrariesPackaged": [],
    "engineAssets": list(hashes),
    "engineAssetSha256": hashes,
    "commercialGameDataBundled": False,
    "nativeBuildCompleted": False,
    "nativeBuildAbi": "",
    "nativeBuildMethod": "",
    "native16kAligned": False,
    "androidApi29Verified": False,
    "localUpstreamActivityPatches": [
        "Allow OAgin to pass its private runtime data directory to FTENativeActivity.",
        "Ignore missing VIEW/data URIs and avoid passing a null Java string to JNI."
    ]
}
(assets / "oagin-fteqw-runtime.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
PY

# A new source import invalidates any previously verified binary and removes stale native output.
rm -f "$MODULE/src/main/jniLibs/arm64-v8a/libftedroid.so"
echo "Imported FTEQW Android glue and assets. Source SHA-256: $ARCHIVE_SHA256"
echo "Native build remains disabled until scripts/build_fteqw_native.sh and its verifier succeed."
