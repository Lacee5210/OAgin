#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIBDIR="$ROOT/gzdoom-runtime/src/main/jniLibs/arm64-v8a"
ASSETDIR="$ROOT/gzdoom-runtime/src/main/assets"
MANIFEST="$ASSETDIR/oagin-gzdoom-runtime.json"
REQUIRED=(libhidapi.so libsaffal.so libopenal.so libzmusic_uz.so libtouchcontrols.so libGZDM.so libuzdoom.so libc++_shared.so)
READELF="$(command -v llvm-readelf || command -v readelf || true)"

# Any failed verification must invalidate a previous successful marker. Otherwise a failed
# rebuild could leave an old nativeBuildCompleted/native16kAligned state beside new libraries.
if [[ -s "$MANIFEST" ]]; then
  python3 - "$MANIFEST" <<'PYINVALIDATE'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text())
data["nativeBuildCompleted"] = False
data["native16kAligned"] = False
data["nativeBuildAbi"] = ""
data["nativeLibrariesPackaged"] = []
data["nativeLibrarySha256"] = {}
path.write_text(json.dumps(data, indent=2) + "\n")
PYINVALIDATE
fi

if [[ -z "$READELF" ]]; then echo "ERROR: llvm-readelf or readelf is required." >&2; exit 2; fi
for lib in "${REQUIRED[@]}"; do
  file="$LIBDIR/$lib"
  if [[ ! -s "$file" ]]; then echo "ERROR: missing native dependency: $file" >&2; exit 3; fi
done

mapfile -t ALL_LIBS < <(find "$LIBDIR" -maxdepth 1 -type f -name '*.so' -print | sort)
if [[ "${#ALL_LIBS[@]}" -eq 0 ]]; then echo "ERROR: no native shared libraries were produced." >&2; exit 3; fi

# JNI_OnLoad in SDL2 registers org.libsdl.app2012 classes by string name. The
# final ELF must agree with the relocated Java package, not merely with DEX.
python3 - "$LIBDIR" <<'PYSDLNAMESPACE'
import pathlib, sys
libdir = pathlib.Path(sys.argv[1])
sdl = libdir / "libGZDM.so"
if not sdl.is_file():
    raise SystemExit(f"ERROR: GZDoom SDL ELF is missing: {sdl}")
payload = sdl.read_bytes()
legacy = (
    b"org/libsdl/app2012/SDLActivity",
    b"org.libsdl.app2012.SDLActivity",
    b"org/libsdl/app2012/SDLAudioManager",
    b"org.libsdl.app2012.SDLAudioManager",
    b"org_libsdl_app2012",
    b"Java_org_libsdl_app2012_",
)
found = [token.decode("ascii") for token in legacy if token in payload]
if found:
    raise SystemExit("ERROR: libGZDM.so contains stale SDL JNI class lookup(s): " + ", ".join(found))
required = (
    b"com/oagin/gzdoom/sdl2012/SDLActivity",
    b"Java_com_oagin_gzdoom_sdl2012_",
)
missing = [token.decode("ascii") for token in required if token not in payload]
if missing:
    raise SystemExit(
        "ERROR: libGZDM.so is missing relocated SDL JNI class/symbol token(s): "
        + ", ".join(missing)
        + ". The NDK build may have compiled the unpatched upstream source tree."
    )
print("OK: libGZDM.so JNI SDLActivity class and native method symbols use the OAgin namespace.")
PYSDLNAMESPACE

for file in "${ALL_LIBS[@]}"; do
  header="$("$READELF" -h "$file")"
  grep -q 'Class:.*ELF64' <<<"$header" || { echo "ERROR: $(basename "$file") is not ELF64." >&2; exit 4; }
  grep -q 'Data:.*little endian' <<<"$header" || { echo "ERROR: $(basename "$file") is not little-endian ELF." >&2; exit 4; }
  grep -q 'Machine:.*AArch64' <<<"$header" || { echo "ERROR: $(basename "$file") is not AArch64." >&2; exit 5; }
  echo "OK: $(basename "$file") (ELF64/little-endian/AArch64)"
done

python3 - "$READELF" "$LIBDIR" <<'PYDEPS'
import pathlib, re, subprocess, sys
readelf, libdir = sys.argv[1], pathlib.Path(sys.argv[2])
available = {p.name for p in libdir.glob("*.so") if p.is_file()}
# Public Android NDK system libraries. Any other DT_NEEDED entry must be packaged beside the engine.
system = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so", "libOpenSLES.so",
    "libaaudio.so", "libvulkan.so", "libjnigraphics.so", "libmediandk.so",
    "libnativewindow.so", "libsync.so", "libcamera2ndk.so", "libatomic.so",
    "libbinder_ndk.so", "libneuralnetworks.so", "libamidi.so"
}
missing = []
for library in sorted(available):
    path = libdir / library
    output = subprocess.check_output([readelf, "-d", str(path)], text=True, stderr=subprocess.STDOUT)
    needed = re.findall(r"Shared library: \[(.*?)\]", output)
    for dependency in needed:
        if dependency not in available and dependency not in system:
            missing.append(f"{library} -> {dependency}")
if missing:
    print("ERROR: unresolved native DT_NEEDED dependencies:", file=sys.stderr)
    for entry in missing:
        print("  " + entry, file=sys.stderr)
    raise SystemExit(7)
print("OK: all native DT_NEEDED dependencies are packaged or public Android system libraries.")
PYDEPS

for asset in uzdoom.pk3 uzdoom_game_support.pk3 lights.pk3 brightmaps.pk3 game_widescreen_gfx.pk3 gzdoom.sf2 oagin-gzdoom-runtime.json; do
  [[ -s "$ASSETDIR/$asset" ]] || { echo "ERROR: missing engine asset or provenance manifest: $asset" >&2; exit 6; }
done

aligned=true
for file in "${ALL_LIBS[@]}"; do
  alignments="$("$READELF" -lW "$file" | awk '$1 == "LOAD" { print $NF }')"
  if [[ -z "$alignments" ]]; then aligned=false; break; fi
  while IFS= read -r align; do
    # ELF p_align must be at least 0x4000 for 16 KB page-size devices.
    value=$((align))
    if (( value < 0x4000 )); then aligned=false; fi
  done <<<"$alignments"
done
if ! python3 - "$READELF" "${ALL_LIBS[@]}" <<'PYRELRO'
import subprocess, sys
readelf, *libraries = sys.argv[1:]
failures = []
for library in libraries:
    text = subprocess.check_output([readelf, "-lW", library], text=True, stderr=subprocess.STDOUT)
    loads = []
    relros = []
    for line in text.splitlines():
        fields = line.split()
        if not fields:
            continue
        try:
            if fields[0] == "LOAD" and len(fields) >= 7:
                loads.append((int(fields[2], 16), int(fields[5], 16)))
            elif fields[0] == "GNU_RELRO" and len(fields) >= 7:
                relros.append((int(fields[2], 16), int(fields[5], 16)))
        except ValueError:
            failures.append(f"{library}: could not parse program-header line: {line.strip()}")
    for start, size in relros:
        end = start + size
        safe_end = (end % 0x4000) == 0
        relro_is_end_of_load = any(load_start <= start and load_start + load_size == end
                                   for load_start, load_size in loads)
        if not safe_end and not relro_is_end_of_load:
            failures.append(f"{library}: GNU_RELRO end 0x{end:x} is not 16 KB aligned and writable LOAD data follows it")
if failures:
    print("ERROR: native GNU_RELRO segments are not safely aligned:", file=sys.stderr)
    for failure in failures:
        print("  " + failure, file=sys.stderr)
    raise SystemExit(1)
print("OK: native GNU_RELRO segments satisfy the 16 KB page-boundary rule.")
PYRELRO
then
  aligned=false
fi
if [[ "$aligned" == "true" ]]; then
  echo "OK: all packaged native libraries have 16 KB-compatible PT_LOAD alignment."
else
  echo "ERROR: one or more ELF PT_LOAD segments are below 16 KB alignment; refusing to mark the native runtime verified." >&2
fi

python3 - "$MANIFEST" "$aligned" "${ALL_LIBS[@]}" <<'PY'
import hashlib, json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text())
verified = (sys.argv[2] == "true")
library_paths = [pathlib.Path(item) for item in sys.argv[3:]]
library_names = sorted(item.name for item in library_paths)
hashes = {
    item.name: hashlib.sha256(item.read_bytes()).hexdigest()
    for item in library_paths
} if verified else {}
expected = sorted(data.get("nativeLibrariesExpected", []))
if verified and sorted(hashes) != expected:
    raise SystemExit(
        "ERROR: GZDoom SHA-256 inventory does not cover every native library "
        f"(expected={expected}, actual={sorted(hashes)})."
    )
data["native16kAligned"] = verified
data["nativeBuildCompleted"] = verified
data["nativeBuildAbi"] = "arm64-v8a" if verified else ""
data["nativeLibrariesPackaged"] = library_names if verified else []
data["nativeLibrarySha256"] = hashes
p.write_text(json.dumps(data, indent=2) + "\n")
PY
if [[ "$aligned" != "true" ]]; then exit 8; fi

echo "GZDoom runtime structure verified. Run scripts/verify_apk_16k.sh after the Gradle APK build; API-29 and gameplay tests are still required."
